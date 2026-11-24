"""
Chat service - sessions and messages for QA / Filling
"""
import json
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock, init_db


def _row_to_session(r) -> dict:
    d = dict(r)
    try:
        d['metadata'] = json.loads(d.get('metadata_json', '{}') or '{}')
    except Exception:
        d['metadata'] = {}
    # 兼容前端 bindings 字段
    d['bindings'] = d['metadata'].get('bindings', {}) if isinstance(d['metadata'], dict) else {}
    return d


def list_sessions(user_id: int, bot_id: int = None) -> list:
    """List chat sessions for a user, optionally filtered by bot."""
    init_db()
    conn = get_connection()
    if bot_id:
        rows = conn.execute(
            "SELECT cs.*, b.name as bot_name FROM chat_sessions cs JOIN bots b ON cs.bot_id = b.id WHERE cs.user_id = ? AND cs.bot_id = ? ORDER BY cs.last_message_at DESC",
            (user_id, bot_id)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT cs.*, b.name as bot_name FROM chat_sessions cs JOIN bots b ON cs.bot_id = b.id WHERE cs.user_id = ? ORDER BY cs.last_message_at DESC",
            (user_id,)
        ).fetchall()
    return [_row_to_session(r) for r in rows]


def get_session(session_id: int) -> Optional[dict]:
    """Get a single chat session."""
    conn = get_connection()
    row = conn.execute(
        "SELECT cs.*, b.name as bot_name FROM chat_sessions cs JOIN bots b ON cs.bot_id = b.id WHERE cs.id = ?",
        (session_id,)
    ).fetchone()
    return _row_to_session(row) if row else None


def create_session(user_id: int, bot_id: int, title: str = '新对话', form_record_id: int = None) -> dict:
    """Create a new chat session."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO chat_sessions (user_id, bot_id, title, form_record_id, created_at, last_message_at) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, bot_id, title, form_record_id, now, now)
            )
            session_id = cur.lastrowid
    return get_session(session_id)


def save_session_bindings(session_id: int, bindings: dict):
    """将 bind 信息写入 chat_sessions.metadata_json['bindings']"""
    session = get_session(session_id)
    if not session:
        return
    meta = dict(session.get('metadata') or {})
    meta['bindings'] = bindings
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute(
                "UPDATE chat_sessions SET metadata_json = ? WHERE id = ?",
                (json.dumps(meta, ensure_ascii=False), session_id)
            )


def delete_session(session_id: int) -> bool:
    """Delete a chat session."""
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
    return True


def get_messages(session_id: int) -> list:
    """Get all messages in a session."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM chat_messages WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d['metadata'] = json.loads(d.get('metadata_json', '{}') or '{}')
        except Exception:
            d['metadata'] = {}
        result.append(d)
    return result


def add_message(session_id: int, role: str, content: str, file_id: str = '', metadata: dict = None) -> dict:
    """Add a message to a session."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    metadata_json = json.dumps(metadata or {}, ensure_ascii=False)
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO chat_messages (session_id, role, content, file_id, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (session_id, role, content, file_id, metadata_json, now)
            )
            msg_id = cur.lastrowid
            conn.execute("UPDATE chat_sessions SET last_message_at = ? WHERE id = ?", (now, session_id))
    return {
        'id': msg_id, 'session_id': session_id, 'role': role,
        'content': content, 'file_id': file_id,
        'metadata': metadata or {}, 'created_at': now
    }
