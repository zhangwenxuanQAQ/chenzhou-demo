"""
LLM Model service - CRUD for model configurations
"""
import json
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock, init_db


def list_models() -> list:
    """List all LLM models."""
    init_db()
    conn = get_connection()
    rows = conn.execute("SELECT * FROM llm_models ORDER BY id").fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d['params'] = json.loads(d.get('params_json', '{}') or '{}')
        except Exception:
            d['params'] = {}
        result.append(d)
    return result


def get_model(model_id: int) -> Optional[dict]:
    """Get a single model by ID."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM llm_models WHERE id = ?", (model_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d['params'] = json.loads(d.get('params_json', '{}') or '{}')
    except Exception:
        d['params'] = {}
    return d


def create_model(data: dict) -> dict:
    """Create a new model config."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    params_json = json.dumps(data.get('params', {}), ensure_ascii=False)
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO llm_models (name, version, model_type, provider, model_id, base_url, api_key, params_json, description, is_active, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
                (data['name'], data.get('version', ''), data.get('model_type', 'text'),
                 data.get('provider', ''), data.get('model_id', ''),
                 data.get('base_url', ''),
                 data.get('api_key', ''), params_json,
                 data.get('description', ''), now, now)
            )
            model_id = cur.lastrowid
    return get_model(model_id)


def update_model(model_id: int, data: dict) -> Optional[dict]:
    """Update an existing model."""
    conn = get_connection()
    allowed = ['name', 'version', 'model_type', 'provider', 'model_id', 'base_url', 'api_key', 'description', 'is_active']
    if 'params' in data and isinstance(data['params'], dict):
        data['params_json'] = json.dumps(data['params'], ensure_ascii=False)
        del data['params']
    updates = {k: v for k, v in data.items() if k in allowed + ['params_json']}
    if not updates:
        return get_model(model_id)
    updates['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [model_id]
    with write_lock():
        with conn:
            conn.execute(f"UPDATE llm_models SET {clause} WHERE id = ?", values)
    return get_model(model_id)


def delete_model(model_id: int) -> bool:
    """Delete a model."""
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute("DELETE FROM llm_models WHERE id = ?", (model_id,))
    return True
