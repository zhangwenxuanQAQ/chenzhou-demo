"""
智能填报 - 填报流程 Service
填报流程 = 一次完整的填报约定：基于某个表单某版本、绑定一份表单填写数据 + 一个对话会话
"""
import json
import sqlite3
from datetime import datetime
from typing import List, Optional, Dict, Any
from database import get_connection, write_lock


def _row_to_dict(row) -> dict:
    if row is None:
        return None
    d = dict(row)
    data = {}
    if d.get('data_json'):
        try:
            data = json.loads(d['data_json'] or '{}')
        except Exception:
            data = {}
    d['data'] = data
    d = {k: v for k, v in d.items() if k != 'data_json'}
    return d


def list_flows(user_id: int,
               name: Optional[str] = None,
               status: Optional[str] = None,
               include_all: bool = False) -> List[dict]:
    """填报流程列表。

    include_all=True 时返回全部用户的流程（管理端 admin 查看），
    否则只返回 user_id 名下的流程。
    """
    conn = get_connection()
    sql = "SELECT * FROM filling_flows"
    args: list = []
    if not include_all:
        sql += " WHERE created_by = ?"
        args.append(user_id)
    if name:
        sql += " AND (name LIKE ? OR form_name LIKE ?)"
        args += [f'%{name}%', f'%{name}%']
    if status:
        if status == 'untouched':
            sql += " AND (progress IS NULL OR progress < 1)"
        elif status == 'filling':
            sql += " AND progress >= 1 AND progress < 100"
        elif status == 'pending':
            sql += " AND progress >= 100 AND status != 'submitted'"
        elif status == 'submitted':
            sql += " AND (status = 'submitted' OR (progress >= 100 AND status = 'submitted'))"
        else:
            sql += " AND status = ?"
            args.append(status)
    sql += " ORDER BY updated_at DESC, id DESC"
    rows = conn.execute(sql, args).fetchall()
    out = []
    for r in rows:
        d = _row_to_dict(r)
        out.append(d)
    return out


def get_flow(flow_id: int) -> Optional[dict]:
    conn = get_connection()
    row = conn.execute("SELECT * FROM filling_flows WHERE id = ?", (flow_id,)).fetchone()
    return _row_to_dict(row)


def create_flow(data: dict) -> dict:
    """
    创建新填报流程
    data: {name, description, form_id(Integer), form_version(str),
           form_name, form_version_id(Integer), model_id, user_id}
    """
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO filling_flows (name, description, form_id, form_version, form_name, "
                "form_version_id, status, progress, data_json, model_id, created_by, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, 'draft', 0, '{}', ?, ?, ?, ?)",
                (data['name'],
                 data.get('description', ''),
                 data['form_id'],
                 data.get('form_version', ''),
                 data.get('form_name', ''),
                 data.get('form_version_id'),
                 data.get('model_id'),
                 data['user_id'],
                 now, now)
            )
            flow_id = cur.lastrowid
    return get_flow(flow_id)


def update_flow_data(flow_id: int, data: dict) -> Optional[dict]:
    """更新进度 + data + status + model_id（save_record 调用）"""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    allowed = {
        'progress': int(data.get('progress', 0) or 0),
        'data_json': json.dumps(data.get('data') or {}, ensure_ascii=False),
        'status': data.get('status', 'draft'),
        'model_id': data.get('model_id'),
    }
    has_none = False
    if data.get('model_id') is None and 'model_id' in data:
        has_none = True
    updates, values = [], []
    for k, v in allowed.items():
        if v is None and not has_none:
            continue
        updates.append(f"{k} = ?")
        values.append(v)
    if not updates:
        return get_flow(flow_id)
    updates.append("updated_at = ?")
    values.append(now)
    values.append(flow_id)
    with write_lock():
        with conn:
            conn.execute(f"UPDATE filling_flows SET {', '.join(updates)} WHERE id = ?", values)
    return get_flow(flow_id)


def delete_flows(flow_ids: List[int], user_id: int) -> int:
    """批量删除（限本人），同时删除关联的 form_records 及聊天数据。"""
    if not flow_ids:
        return 0
    conn = get_connection()
    qmarks = ','.join('?' * len(flow_ids))
    with write_lock():
        with conn:
            # 查出要删的 flow 关联的 template_id
            rows = conn.execute(
                f"SELECT form_id FROM filling_flows WHERE created_by = ? AND id IN ({qmarks})",
                [user_id, *flow_ids]
            ).fetchall()
            template_ids = list({r['form_id'] for r in rows if r['form_id']})
            # 删除 filling_flows
            cur = conn.execute(
                f"DELETE FROM filling_flows WHERE created_by = ? AND id IN ({qmarks})",
                [user_id, *flow_ids]
            )
            deleted = cur.rowcount or 0
            # 删除关联的 form_records（限本人+对应模板）及其聊天数据
            if template_ids:
                tid_marks = ','.join('?' * len(template_ids))
                # 先找出 record id，再删除引用它们的 chat 数据
                rec_ids = [r[0] for r in conn.execute(
                    f"SELECT id FROM form_records WHERE user_id = ? AND template_id IN ({tid_marks})",
                    [user_id, *template_ids]
                ).fetchall()]
                if rec_ids:
                    r_ids = ','.join('?' * len(rec_ids))
                    conn.execute(
                        f"DELETE FROM chat_messages WHERE session_id IN "
                        f"(SELECT id FROM chat_sessions WHERE form_record_id IN ({r_ids}))",
                        rec_ids
                    )
                    conn.execute(
                        f"DELETE FROM chat_sessions WHERE form_record_id IN ({r_ids})",
                        rec_ids
                    )
                conn.execute(
                    f"DELETE FROM form_records WHERE user_id = ? AND template_id IN ({tid_marks})",
                    [user_id, *template_ids]
                )
            return deleted


def save_chat_message(flow_id: int, role: str, content: str,
                      metadata: Optional[dict] = None) -> int:
    """把一条对话写入 chat_messages，并关联 chat_session_id（chat_sessions 由路由层创建）"""
    conn = get_connection()
    flow = get_flow(flow_id)
    if not flow or not flow.get('chat_session_id'):
        return 0
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    metadata_json = json.dumps(metadata or {}, ensure_ascii=False)
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO chat_messages (session_id, role, content, metadata_json, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (flow['chat_session_id'], role, content or '', metadata_json, now)
            )
            return cur.lastrowid


def get_chat_messages(flow_id: int) -> List[dict]:
    """读取该流程的历史对话"""
    flow = get_flow(flow_id)
    if not flow or not flow.get('chat_session_id'):
        return []
    conn = get_connection()
    rows = conn.execute(
        "SELECT role, content, metadata_json, created_at FROM chat_messages "
        "WHERE session_id = ? ORDER BY id ASC",
        (flow['chat_session_id'],)
    ).fetchall()
    out = []
    for r in rows:
        try:
            meta = json.loads(r['metadata_json'] or '{}')
        except Exception:
            meta = {}
        out.append({
            'role': r['role'],
            'content': r['content'],
            'metadata': meta,
            'created_at': r['created_at'],
        })
    return out


def create_flow_chat_session(flow_id: int, user_id: int, title: str) -> int:
    """流程尚未关联 chat_session 时建立"""
    conn = get_connection()
    flow = dict(conn.execute("SELECT * FROM filling_flows WHERE id = ?", (flow_id,)).fetchone() or {})
    if not flow:
        return 0
    if flow.get('chat_session_id'):
        return int(flow['chat_session_id'])
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO chat_sessions (user_id, bot_id, title, form_record_id, created_at) "
                "VALUES (?, NULL, ?, NULL, ?)",
                (user_id, title, now)
            )
            sid = cur.lastrowid
            conn.execute("UPDATE filling_flows SET chat_session_id = ? WHERE id = ?",
                         (sid, flow_id))
    return sid
