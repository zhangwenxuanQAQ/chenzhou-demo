"""
API routes - LLM Models
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from typing import Dict, Any

from services import model_service
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/models", tags=["LLM Models"])

_require_apikey = make_apikey_dependency(roles=('admin', 'model_admin'))


# ────────────────────────────────────────────────
# CRUD
# ────────────────────────────────────────────────

@router.get("/")
async def list_models(request: Request, user: dict = Depends(_require_apikey)):
    models = model_service.list_models()
    return {"code": 0, "data": models}


@router.post("/test")
async def test_model_by_config(request: Request, user: dict = Depends(_require_apikey)):
    """对请求体中的模型配置做连接测试（不入库）。
    body: { name, provider, model_type, base_url, api_key, params?, support_image?, enable_deep_thinking? }
    """
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "请求体必须是 JSON")
    result = model_service.test_model_by_config(body or {})
    code = 0 if result.get('success') else 1
    return {"code": code, "data": result, "message": result.get('message', '')}


@router.post("/auto-generate")
async def auto_generate_model(request: Request, user: dict = Depends(_require_apikey)):
    """根据 provider + model_id 自动生成缺失字段（base_url / model_type / params 等）"""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "请求体必须是 JSON")
    result = _auto_generate_model(body or {})
    return {"code": 0, "data": result}


@router.post("/{model_id}/set-default")
async def set_default_model(model_id: int, request: Request, user: dict = Depends(_require_apikey)):
    m = model_service.set_default_model(model_id)
    if not m:
        raise HTTPException(404, "模型不存在")
    return {"code": 0, "data": m, "message": "已设为默认模型"}


@router.get("/{model_id}")
async def get_model(model_id: int, request: Request, user: dict = Depends(_require_apikey)):
    m = model_service.get_model(model_id)
    if not m:
        raise HTTPException(404, "模型不存在")
    return {"code": 0, "data": m}


@router.post("/{model_id}/test")
async def test_model_connection(model_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """对已保存的模型按主键测试连接，并把 connection_status / support_image 回写。"""
    result = model_service.test_model_by_id(model_id)
    code = 0 if result.get('success') else 1
    return {"code": code, "data": result, "message": result.get('message', '')}


@router.post("/")
async def create_model(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    if not body.get('name'):
        raise HTTPException(400, "模型名称不能为空")
    m = model_service.create_model(body)
    return {"code": 0, "data": m, "message": "模型创建成功"}


@router.put("/{model_id}")
async def update_model(model_id: int, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    m = model_service.update_model(model_id, body)
    if not m:
        raise HTTPException(404, "模型不存在")
    return {"code": 0, "data": m, "message": "模型更新成功"}


@router.delete("/{model_id}")
async def delete_model(model_id: int, request: Request, user: dict = Depends(_require_apikey)):
    model_service.delete_model(model_id)
    return {"code": 0, "message": "模型已删除"}


# ────────────────────────────────────────────────
# 助手
# ────────────────────────────────────────────────

def _auto_generate_model(body: dict) -> dict:
    """根据 model_id（可选 provider）推断缺失配置。"""
    provider = (body.get('provider') or '').lower()
    model_id = (body.get('model_id') or '').strip()
    base_url = body.get('base_url') or body.get('api_base') or ''
    model_type = (body.get('model_type') or 'text').strip()

    # 当 provider 为空时，按 model_id 关键字推断
    if not provider:
        mid = model_id.lower()
        if mid.startswith('qwen') or mid.startswith('baichuan'):
            provider = 'alibaba'
        elif mid.startswith('glm') or mid.startswith('chatglm'):
            provider = 'zhipu'
        elif mid.startswith('hunyuan'):
            provider = 'tencent'
        elif mid.startswith('deepseek') or 'deepseek' in mid:
            provider = 'deepseek'
        elif 'minimax' in mid or mid.startswith('abab'):
            provider = 'minimax'
        elif mid.startswith('gpt') or mid.startswith('o1') or mid.startswith('o3'):
            provider = 'openai'
        else:
            provider = 'local'
    if not model_id:
        model_id = ''

    # 默认 base_url 映射（OpenAI 兼容协议）
    default_bases = {
        'alibaba': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'openai': 'https://api.openai.com/v1',
        'tencent': 'https://api.hunyuan.cloud.tencent.com/v1',
        'zhipu': 'https://open.bigmodel.cn/api/paas/v4',
        'minimax': 'https://api.minimax.chat/v1',
        'deepseek': 'https://api.deepseek.com/v1',
        'local': '',
    }
    if not base_url and provider in default_bases:
        base_url = default_bases[provider]

    # 根据 model_id 关键字推断 type
    if model_type in ('auto', '', None):
        model_type = 'text'
        if 'vl' in model_id.lower() or 'vision' in model_id.lower():
            model_type = 'vision'
        elif 'embed' in model_id.lower() or 'bge' in model_id.lower():
            model_type = 'embedding'
        elif 'rerank' in model_id.lower():
            model_type = 'rerank'
        elif 'asr' in model_id.lower() or 'whisper' in model_id.lower():
            model_type = 'audio'

    # 默认 params
    params = body.get('params') or {}
    if isinstance(params, str):
        try:
            params = __import__('json').loads(params or '{}')
        except Exception:
            params = {}
    defaults_by_type = {
        'text': {'temperature': 0.7, 'max_tokens': 4096, 'top_p': 0.9, 'context_length': 32768},
        'vision': {'temperature': 0.7, 'max_tokens': 4096, 'top_p': 0.9, 'context_length': 32768},
        'audio': {'max_tokens': 4096},
        'embedding': {'dimension': 1024, 'context_length': 8192},
        'rerank': {'top_n': 5, 'context_length': 8192},
    }
    for k, v in defaults_by_type.get(model_type, {}).items():
        if k not in params or params[k] in (None, ''):
            params[k] = v

    # 自动开启深度思考
    enable_deep_thinking = bool(body.get('enable_deep_thinking'))
    if not enable_deep_thinking:
        if provider in ('deepseek', 'alibaba') and (
                'deepseek' in model_id.lower() or
                'qwen' in model_id.lower() or 'max' in model_id.lower()
        ):
            enable_deep_thinking = True

    return {
        'provider': provider,
        'model_id': model_id,
        'model_type': model_type,
        'name': body.get('name') or model_id,
        'display_name': body.get('display_name') or model_id,
        'base_url': base_url,
        'version': body.get('version') or auto_detect_version(provider, model_id),
        'description': body.get('description') or auto_detect_description(provider, model_id, model_type),
        'enable_deep_thinking': 1 if enable_deep_thinking else 0,
        'support_image': 1 if model_type in ('vision', 'multimodal') else 0,
        'params': params,
    }


def auto_detect_version(provider: str, model_id: str) -> str:
    """非常规提供商模型的版本猜测"""
    mid = (model_id or '').lower()
    if provider == 'alibaba':
        if mid.startswith('qwen3'):
            return 'qwen3'
        if mid.startswith('qwen2.5'):
            return 'qwen2.5'
        if mid.startswith('qwen2'):
            return 'qwen2'
        if 'max' in mid:
            return 'max'
        if 'plus' in mid:
            return 'plus'
    if provider == 'zhipu':
        if 'glm-4' in mid:
            return 'glm-4'
    if provider == 'tencent':
        if 'hunyuan' in mid:
            return 'hunyuan'
    return ''


def auto_detect_description(provider: str, model_id: str, model_type: str) -> str:
    templates = {
        'text': '基于 API 接入的文本大模型，适用于通用对话与智能问答场景。',
        'vision': '基于 API 接入的多模态视觉模型，支持图文理解与图像问答。',
        'audio': '基于 API 接入的语音/音频模型，支持语音识别与理解。',
        'embedding': '基于 API 接入的向量化模型，用于文本检索与语义相似度。',
        'rerank': '基于 API 接入的重排模型，用于检索结果的语义重排序。',
    }
    return templates.get(model_type, templates['text'])
