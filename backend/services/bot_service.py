"""
Bot service - chatbot bindings (agent = hermes profile)
"""
from typing import Optional, List

from database import get_connection, write_lock

# 前端通过 agent_name 字段展示关联的智能体（bots.agent_id 实际存储 hermes profile name）
_ALLOWED_UPDATE_FIELDS = ['agent_id', 'name', 'description', 'greeting', 'welcome_message', 'is_published', 'config_json']


def _row_to_bot(r) -> Optional[dict]:
    """将数据库行转为前端需要的 dict，agent_id 即 agent profile name"""
    if r is None:
        return None
    d = dict(r)
    # 兼容旧数据：若 agent_id 是数字（旧外键 id），尝试查 agents 表还原 name，查不到则直接用数字
    aid = d.get('agent_id')
    if aid is not None and isinstance(aid, int):
        try:
            conn = get_connection()
            row = conn.execute("SELECT name FROM agents WHERE id = ?", (aid,)).fetchone()
            if row:
                d['agent_id'] = row['name']
        except Exception:
            pass
    d['agent_name'] = d.get('agent_id') or ''
    d.pop('display_name', None)
    return d


def list_bots(agent_id: Optional[str] = None, agent_name: Optional[str] = None,
              keyword: str = '', only_published: bool = False) -> List[dict]:
    sql = "SELECT * FROM bots WHERE 1=1"
    params = []
    if only_published:
        sql += " AND is_published = 1"
    if agent_id is not None and str(agent_id).strip():
        sql += " AND agent_id = ?"
        params.append(str(agent_id))
    elif agent_name:
        sql += " AND agent_id = ?"
        params.append(agent_name)
    if keyword:
        sql += " AND (name LIKE ? OR description LIKE ?)"
    params.extend([f"%{keyword}%", f"%{keyword}%"] if keyword else [])
    sql += " ORDER BY id"
    conn = get_connection()
    rows = [_row_to_bot(r) for r in conn.execute(sql, params).fetchall()]
    return [r for r in rows if r is not None]


def get_bot(bot_id: int) -> Optional[dict]:
    conn = get_connection()
    r = conn.execute("SELECT * FROM bots WHERE id = ?", (bot_id,)).fetchone()
    return _row_to_bot(r)


def create_bot(data: dict) -> dict:
    conn = get_connection()
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO bots (name, agent_id, description, greeting, welcome_message, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, datetime('now','localtime'), datetime('now','localtime'))",
                (data['name'], data.get('agent_id', ''), data.get('description', ''),
                 data.get('greeting', ''), data.get('welcome_message', '')),
            )
            bid = cur.lastrowid
    return get_bot(bid)


def update_bot(bot_id: int, data: dict) -> dict:
    updates = {}
    for k in _ALLOWED_UPDATE_FIELDS:
        if k in data:
            updates[k] = data[k]
    updates['updated_at'] = "datetime('now','localtime')"
    if list(updates.keys()) == ['updated_at']:
        return get_bot(bot_id)
    clause = ", ".join(f"{k} = {v}" if v == "datetime('now','localtime')" else f"{k} = ?" for k, v in updates.items())
    params = [v for k, v in updates.items() if v != "datetime('now','localtime')"]
    params.append(bot_id)
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute(f"UPDATE bots SET {clause} WHERE id = ?", params)
    return get_bot(bot_id)


def delete_bot(bot_id: int) -> bool:
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute("DELETE FROM bots WHERE id = ?", (bot_id,))
    return True


def set_published(bot_id: int, is_published: int) -> Optional[dict]:
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute(
                "UPDATE bots SET is_published = ?, updated_at = datetime('now','localtime') WHERE id = ?",
                (is_published, bot_id),
            )
    return get_bot(bot_id)
