"""
User service - CRUD operations for users
"""
import sqlite3
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock, init_db
from services.auth import hash_password


def list_users() -> list:
    """List all users (without password hash)."""
    init_db()
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, username, display_name, role, api_key, phone, email, status, created_at, updated_at, last_login "
        "FROM users ORDER BY id"
    ).fetchall()
    return [dict(r) for r in rows]


def get_user(user_id: int) -> Optional[dict]:
    """Get a single user by ID."""
    conn = get_connection()
    row = conn.execute(
        "SELECT id, username, display_name, role, api_key, phone, email, status, created_at, updated_at, last_login "
        "FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    return dict(row) if row else None


def update_user(user_id: int, data: dict) -> dict:
    """Update a user's fields."""
    conn = get_connection()
    allowed = ['display_name', 'phone', 'email', 'role', 'status']
    updates = {}
    for k in allowed:
        if k in data:
            updates[k] = data[k]
    if not updates:
        return get_user(user_id)
    updates['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [user_id]
    with write_lock():
        with conn:
            conn.execute(f"UPDATE users SET {clause} WHERE id = ?", values)
    return get_user(user_id)


def update_password(user_id: int, old_password: str, new_password: str, api_key: str) -> bool:
    """Update a user's password (verify old first)."""
    from services.auth import verify_password
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ? AND api_key = ?", (user_id, api_key)).fetchone()
    if not row:
        return False
    if not verify_password(old_password, row['password_hash']):
        return False
    new_hash = hash_password(new_password)
    with write_lock():
        with conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (new_hash, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), user_id)
            )
    return True


def set_user_status(user_id: int, status: str) -> dict:
    """Enable/disable a user."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute("UPDATE users SET status = ?, updated_at = ? WHERE id = ?", (status, now, user_id))
    return get_user(user_id)


def regenerate_api_key(user_id: int) -> str:
    """Regenerate API key for a user."""
    import secrets
    conn = get_connection()
    new_key = secrets.token_urlsafe(32)
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute("UPDATE users SET api_key = ? WHERE id = ?", (new_key, user_id))
            conn.execute(
                "INSERT INTO api_keys (user_id, key_name, api_key, created_at) VALUES (?, 'regenerated', ?, ?)",
                (user_id, new_key, now)
            )
    return new_key
