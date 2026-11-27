"""
Knowledge base service - document management for QA
"""
import os
from datetime import datetime
from typing import Optional
from pathlib import Path

from database import get_connection, write_lock, init_db


def list_documents(category: str = None) -> list:
    """List knowledge base documents."""
    init_db()
    conn = get_connection()
    if category:
        rows = conn.execute("SELECT * FROM kb_documents WHERE category = ? ORDER BY created_at DESC", (category,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM kb_documents ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def get_document(doc_id: int) -> Optional[dict]:
    """Get a single knowledge base document."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM kb_documents WHERE id = ?", (doc_id,)).fetchone()
    return dict(row) if row else None


def add_document(data: dict) -> dict:
    """Add a knowledge base document."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO kb_documents (name, file_path, file_type, category, content_preview, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (data['name'], data.get('file_path', ''), data.get('file_type', 'text'),
                 data.get('category', '年报知识'), data.get('content_preview', ''), now)
            )
            doc_id = cur.lastrowid
    return get_document(doc_id)


def delete_document(doc_id: int) -> bool:
    """Delete a knowledge base document."""
    conn = get_connection()
    row = conn.execute("SELECT file_path FROM kb_documents WHERE id = ?", (doc_id,)).fetchone()
    with write_lock():
        with conn:
            conn.execute("DELETE FROM kb_documents WHERE id = ?", (doc_id,))
    # Also delete file if exists
    if row and row['file_path']:
        fp = Path(database.PROJECT_ROOT) / row['file_path']
        if fp.exists():
            try:
                fp.unlink()
            except Exception:
                pass
    return True


def search_documents(query: str) -> list:
    """Search knowledge base documents by name."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM kb_documents WHERE name LIKE ? OR content_preview LIKE ? ORDER BY created_at DESC",
        (f'%{query}%', f'%{query}%')
    ).fetchall()
    return [dict(r) for r in rows]
