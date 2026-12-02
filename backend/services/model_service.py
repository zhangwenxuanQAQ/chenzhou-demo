"""
LLM Model service - CRUD for model configurations + test-connection logic
"""
import json
from datetime import datetime
from typing import Optional, Dict, Any

from database import get_connection, write_lock, init_db


# ────────────────────────────────────────────────
# 内部工具
# ────────────────────────────────────────────────

def _row_to_dict(row) -> dict:
    d = dict(row)
    # 字段语义:
    #   name           -> 模型标识符（如 'qwen-max'），直接传给 OpenAI 兼容 SDK
    #   display_name   -> 显示名（如 '通义千问-Max'），仅用于 UI
    #   model_id       -> 数据库主键，与 LLM 模型名无关
    # 之所以这样设计，是因为旧列名 name 已被历史代码（bots / agents / 账单）作为"模型名"使用。
    try:
        d['params'] = json.loads(d.get('params_json', '{}') or '{}')
    except Exception:
        d['params'] = {}
    for k in ('support_image', 'enable_deep_thinking', 'is_default'):
        d[k] = int(d.get(k) or 0)
    if d.get('connection_status') is None:
        d['connection_status'] = 0
    return d


def _build_model_config(model: dict) -> Dict[str, Any]:
    """把数据库行构造为 LLMFactory / ModelTestUtils 所需的 model_config。

    注意: 字段语义
      - config['name']   = 数据库 model_id 列（实际 SDK model 名，如 'qwen-max'）
      - config['endpoint'] = 数据库 base_url 列
      - config['provider'] = 数据库 provider 列
      - config['api_key']  = 数据库 api_key 列
    其余推理参数从 params_json 取出合并。
    """
    params = {}
    if model.get('params'):
        try:
            params = json.loads(model['params']) if isinstance(model['params'], str) else dict(model['params'])
        except Exception:
            params = {}
    config: Dict[str, Any] = {
        'name': model.get('model_id') or model.get('name', ''),
        'api_key': model.get('api_key', ''),
        'endpoint': model.get('base_url', ''),
        'provider': model.get('provider', ''),
        'support_image': bool(model.get('support_image')),
        'enable_deep_thinking': bool(model.get('enable_deep_thinking')),
        **params,
    }
    return config


def _build_test_config(data: dict) -> Dict[str, Any]:
    """构造测试用 model_config（来自请求体，而非数据库行）。"""
    params = {}
    if isinstance(data.get('params'), dict):
        params = data['params']
    elif isinstance(data.get('params'), str):
        try:
            params = json.loads(data.get('params') or '{}')
        except Exception:
            params = {}
    config: Dict[str, Any] = {
        'name': data.get('model_id') or data.get('name') or data.get('model_version') or '',
        'api_key': data.get('api_key', ''),
        'endpoint': data.get('base_url') or data.get('api_base') or '',
        'provider': data.get('provider', ''),
        'support_image': bool(data.get('support_image')),
        'enable_deep_thinking': bool(data.get('enable_deep_thinking')),
        **params,
    }
    return config


# ────────────────────────────────────────────────
# CRUD
# ────────────────────────────────────────────────

def list_models() -> list:
    """List all LLM models（列表接口不返回 api_key，避免泄漏）。"""
    init_db()
    conn = get_connection()
    rows = conn.execute("SELECT * FROM llm_models ORDER BY id").fetchall()
    result = []
    for r in rows:
        d = _row_to_dict(r)
        d.pop('api_key', None)
        result.append(d)
    return result


def get_model(model_id: int) -> Optional[dict]:
    """Get a single model by ID（含 api_key 完整字段，供 test 接口内部使用）。"""
    conn = get_connection()
    row = conn.execute("SELECT * FROM llm_models WHERE id = ?", (model_id,)).fetchone()
    if not row:
        return None
    return _row_to_dict(row)


def get_default_text_model() -> Optional[dict]:
    """返回模型库里「默认文本模型」的完整配置（含明文 api_key）。

    仅文本/对话模型参与；优先 is_default=1 且 is_active=1，其次按 id 兜底。
    供后端对话链路内部使用，绝不直接返回给前端。
    """
    init_db()
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM llm_models "
        "WHERE is_active = 1 AND LOWER(COALESCE(model_type, '')) IN ('text', 'chat') "
        "ORDER BY is_default DESC, id ASC LIMIT 1"
    ).fetchone()
    if not row:
        return None
    d = _row_to_dict(row)
    # 演示库里可能把展示名写进 name 列；以 model_id 列为 SDK 实际模型名
    d['sdk_model'] = d.get('model_id') or d.get('name') or ''
    return d


def _normalize_payload(data: dict) -> dict:
    """合并/继承 params 到统一字段集"""
    # 兼容旧前端: status -> is_active
    if data.get('status') is not None and data.get('is_active') is None:
        data['is_active'] = 1 if data.get('status') == 'active' else 0
    # 保证 params 为 dict
    params = data.get('params') or {}
    if isinstance(params, str):
        try:
            params = json.loads(params or '{}')
        except Exception:
            params = {}
    data['params'] = params
    return data


def create_model(data: dict) -> dict:
    """Create a new model config."""
    _normalize_payload(data)
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    params_json = json.dumps(data.get('params', {}), ensure_ascii=False)
    support_image = 1 if data.get('support_image') else 0
    enable_deep_thinking = 1 if data.get('enable_deep_thinking') else 0
    is_default = 1 if data.get('is_default') else 0
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO llm_models (name, display_name, version, model_type, provider, model_id, base_url, "
                "api_key, params_json, description, support_image, enable_deep_thinking, "
                "connection_status, is_default, is_active, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?)",
                (data['name'], data.get('display_name') or data.get('name', ''),
                 data.get('version', ''), data.get('model_type', 'text'),
                 data.get('provider', ''), data.get('model_id') or data.get('name', ''),
                 data.get('base_url') or data.get('api_base', ''),
                 data.get('api_key', ''), params_json,
                 data.get('description', ''), support_image, enable_deep_thinking,
                 is_default,
                 data.get('is_active', 1), now, now)
            )
            model_id = cur.lastrowid
    return get_model(model_id)


def update_model(model_id: int, data: dict) -> Optional[dict]:
    """Update an existing model."""
    _normalize_payload(data)
    # 仅当显式传递 status / is_active 时才更新
    if data.get('status') is not None and data.get('is_active') is None:
        data['is_active'] = 1 if data.get('status') == 'active' else 0
    allowed = [
        'name', 'display_name', 'version', 'model_type', 'provider', 'model_id',
        'base_url', 'api_key', 'description', 'support_image', 'enable_deep_thinking',
        'is_default', 'is_active',
    ]
    updates: Dict[str, Any] = {}
    for k in allowed:
        if data.get(k) is not None:
            updates[k] = data[k]
    # 时间字段（不可更新）
    updates = {k: v for k, v in updates.items() if k != 'updated_at'}

    # params
    params = data.get('params')
    if isinstance(params, dict):
        updates['params_json'] = json.dumps(params, ensure_ascii=False)
    elif isinstance(params, str):
        try:
            updates['params_json'] = json.dumps(json.loads(params or '{}'), ensure_ascii=False)
        except Exception:
            pass

    # 兼容前端: api_base -> base_url
    if 'api_base' not in updates and 'base_url' not in updates:
        api_base = data.get('api_base')
        if isinstance(api_base, str):
            updates['base_url'] = api_base

    if 'support_image' in updates:
        updates['support_image'] = 1 if updates['support_image'] else 0
    if 'enable_deep_thinking' in updates:
        updates['enable_deep_thinking'] = 1 if updates['enable_deep_thinking'] else 0
    if 'is_default' in updates:
        updates['is_default'] = 1 if updates['is_default'] else 0

    if not updates:
        return get_model(model_id)
    updates['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [model_id]
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute(f"UPDATE llm_models SET {clause} WHERE id = ?", values)
    return get_model(model_id)


def delete_model(model_id: int) -> bool:
    """Delete a model。若被 agents / bots 引用，先将引用置空（避免 FK 约束失败）。"""
    conn = get_connection()
    with write_lock():
        with conn:
            # 清掉指向该模型的引用
            conn.execute("UPDATE agents SET model_id = NULL WHERE model_id = ?", (model_id,))
            conn.execute("UPDATE bots SET model_id = NULL WHERE model_id = ?", (model_id,))
            conn.execute("DELETE FROM llm_models WHERE id = ?", (model_id,))
    return True


def set_default_model(model_id: int) -> Optional[dict]:
    """设置某模型为默认（事务内先全部置 0 再置 1）。"""
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute("UPDATE llm_models SET is_default = 0")
            conn.execute(
                "UPDATE llm_models SET is_default = 1, updated_at = ? WHERE id = ?",
                (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), model_id)
            )
    return get_model(model_id)


# ────────────────────────────────────────────────
# Test-Coverage：测试连接
# ────────────────────────────────────────────────

def test_model_by_id(model_id: int) -> Dict[str, Any]:
    """对已保存的模型按主键测试连接，并把结果回写。
    返回:
        {'success': bool, 'message': str, 'support_image': bool}
    """
    from llm_model import ModelTestUtils
    model = get_model(model_id)
    if not model:
        return {'success': False, 'message': '模型不存在', 'support_image': False}
    config = _build_model_config(model)
    if not config.get('api_key'):
        return {'success': False, 'message': 'API Key 未配置', 'support_image': False}
    if not config.get('endpoint'):
        return {'success': False, 'message': 'API 地址 (Base URL) 未配置', 'support_image': False}
    result = ModelTestUtils.test_model(model.get('model_type') or 'text', config)
    # 回写
    conn = get_connection()
    connection_status = 1 if result.get('success') else 0
    support_image = 1 if result.get('support_image') else 0
    with write_lock():
        with conn:
            conn.execute(
                "UPDATE llm_models SET connection_status = ?, support_image = ?, updated_at = ? WHERE id = ?",
                (connection_status, support_image,
                 datetime.now().strftime('%Y-%m-%d %H:%M:%S'), model_id)
            )
    return result


def test_model_by_config(data: dict) -> Dict[str, Any]:
    """对请求体给出的模型配置做连接测试（不入库）。"""
    from llm_model import ModelTestUtils
    config = _build_test_config(data)
    if not config.get('api_key'):
        return {'success': False, 'message': 'API Key 未填写', 'support_image': False}
    if not config.get('endpoint'):
        return {'success': False, 'message': 'API 地址 (Base URL) 未填写', 'support_image': False}
    if not config.get('name'):
        return {'success': False, 'message': '模型名称未填写', 'support_image': False}
    model_type = data.get('model_type') or 'text'
    return ModelTestUtils.test_model(model_type, config)
