"""
Supervision service - 分级分类监管
"""
import json
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock, init_db


def list_tasks(level: str = None, status: str = None, entity_type: str = None) -> list:
    """List supervision tasks with optional filters."""
    init_db()
    conn = get_connection()
    query = "SELECT * FROM supervision_tasks WHERE 1=1"
    params = []
    if level:
        query += " AND level = ?"
        params.append(level)
    if status:
        query += " AND status = ?"
        params.append(status)
    if entity_type:
        query += " AND entity_type = ?"
        params.append(entity_type)
    query += " ORDER BY risk_score DESC, created_at DESC"
    rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_task(task_id: int) -> Optional[dict]:
    """Get a single supervision task."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM supervision_tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(row) if row else None


def create_task(data: dict) -> dict:
    """Create a new supervision task."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO supervision_tasks (name, entity_type, level, category, status, assignee, deadline, description, risk_score, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (data['name'], data.get('entity_type', '企业'), data.get('level', 'medium'),
                 data.get('category', '年度审核'), data.get('status', 'discovered'),
                 data.get('assignee', ''), data.get('deadline', ''),
                 data.get('description', ''), data.get('risk_score', 50.0), now, now)
            )
            task_id = cur.lastrowid
    return get_task(task_id)


def update_task(task_id: int, data: dict) -> Optional[dict]:
    """Update a supervision task."""
    conn = get_connection()
    allowed = ['name', 'entity_type', 'level', 'category', 'status', 'assignee', 'deadline', 'description', 'risk_score']
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return get_task(task_id)
    updates['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [task_id]
    with write_lock():
        with conn:
            conn.execute(f"UPDATE supervision_tasks SET {clause} WHERE id = ?", values)
    return get_task(task_id)


def delete_task(task_id: int) -> bool:
    """Delete a supervision task."""
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute("DELETE FROM supervision_tasks WHERE id = ?", (task_id,))
    return True


def get_statistics() -> dict:
    """Get supervision statistics."""
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) AS cnt FROM supervision_tasks").fetchone()['cnt']
    by_level = {}
    for row in conn.execute("SELECT level, COUNT(*) AS cnt FROM supervision_tasks GROUP BY level").fetchall():
        by_level[row['level']] = row['cnt']
    by_status = {}
    for row in conn.execute("SELECT status, COUNT(*) AS cnt FROM supervision_tasks GROUP BY status").fetchall():
        by_status[row['status']] = row['cnt']
    avg_risk = conn.execute("SELECT AVG(risk_score) AS avg FROM supervision_tasks").fetchone()['avg'] or 0
    return {
        'total': total,
        'by_level': by_level,
        'by_status': by_status,
        'avg_risk_score': round(avg_risk, 1)
    }


def assign_task(task_id: int, assignee: str) -> Optional[dict]:
    """Assign a task to an agent/department."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute(
                "UPDATE supervision_tasks SET assignee = ?, status = 'assigned', updated_at = ? WHERE id = ?",
                (assignee, now, task_id)
            )
    return get_task(task_id)


def update_task_status(task_id: int, status: str) -> Optional[dict]:
    """Update task status."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute("UPDATE supervision_tasks SET status = ?, updated_at = ? WHERE id = ?", (status, now, task_id))
    return get_task(task_id)
