"""
Bot service - chatbot bindings (agent = hermes profile)
"""
import json
import sqlite3
from typing import Optional, List

from database import get_connection, write_lock


def _row_to_bot(r) -> dict:
    d = dict(r)
    # agent 信息: 显示名取自 hermes profile 的 name (agent_name)，同时在 SQL 中 JOIN 以兼容历史数据
    d.pop('display_name', None)
    return d


def list_bots(agent_id: Optional[int] = None, agent_name: Optional[str] = None, keyword: str = '') -> List[dict]:
    safes = {}
    sql = "SELECT b.*, a.name as agent_name FROM bots b LEFT JOIN agents a ON b.agent_id = a.id WHERE 1=1"
    if agent_id is not None:
        sql += " AND b.agent_id = ?"
        safes['aid'] = agent_id
    elif agent_name:
        sql += " AND b.agent_id IN (SELECT id FROM agents WHERE name = ? OR agent_name = ?)"
        safes['an'] = agent_name
    if keyword:
        sql += " AND (b.name LIKE ? OR b.description LIKE ?)"
        safes['kw'] = f"%{keyword}%"
    sql += " ORDER BY b.id"
    conn = get_connection()
    params = []
    for k in ('aid', 'an', 'kw'):
        if k in safes:
            if k == 'an':
                params.extend([safes[k], safes[k]])
            elif k == 'kw':
                params.extend([safes[k], safes[k]])
            else:
                params.append(safes[k])
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    for d in rows:
        d.pop('display_name', None)
    return rows


def get_bot(bot_id: int) -> Optional[dict]:
    conn = get_connection()
    r = conn.execute("SELECT b.*, a.name as agent_name FROM bots b LEFT JOIN agents a ON b.agent_id = a.id WHERE b.id = ?", (bot_id,)).fetchone()
    if not r:
        return None
    return dict(r)


def create_bot(data: dict) -> dict:
    conn = get_connection()
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO bots (agent_id, name, description, welcome_message, agent_config_json, status, avatar, keywords_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'active', ?, ?, datetime('now','localtime'), datetime('now','localtime'))",
                (data['agent_id'], data['name'], data.get('description', ''),
                 data.get('welcome_message', ''),
                 json.dumps(data.get('agent_config', {}), ensure_ascii=False),
                 data.get('avatar', ''),
                 json.dumps(data.get('keywords', []), ensure_ascii=False),
                ),
            )
            bid = cur.lastrowid
    return get_bot(bid)


def update_bot(bot_id: int, data: dict) -> dict:
    conn = get_connection()
    updates = {}
    for k in ['agent_id', 'name', 'description', 'welcome_message', 'status', 'avatar']:
        if k in data:
            updates[k] = data[k]
    if 'agent_config' in data:
        updates['agent_config_json'] = json.dumps(data.get('agent_config', {}), ensure_ascii=False)
    if 'keywords' in data:
        updates['keywords_json'] = json.dumps(data.get('keywords', []), ensure_ascii=False)
    updates['updated_at'] = "datetime('now','localtime')"
    if not updates:
        return get_bot(bot_id)
    if 'updated_at' in updates:
        clause = ", ".join(f"{k} = {v}" if v == "datetime('now','localtime')" else f"{k} = ?" for k, v in updates.items())
        params = [v for k, v in updates.items() if v != "datetime('now','localtime')"]
        params.append(bot_id)
    else:
        clause = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [bot_id]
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
