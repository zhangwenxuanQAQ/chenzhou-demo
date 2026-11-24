"""
API routes - LLM Models
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from typing import Dict, Any

from services import model_service

router = APIRouter(prefix="/api/models", tags=["LLM Models"])


def _require_apikey(request: Request):
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    from services.auth import get_user_by_api_key
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(403, "API Key无效")
    if user['role'] not in ('admin', 'model_admin'):
        raise HTTPException(403, "无权限操作模型管理")
    return user


@router.get("/")
async def list_models(request: Request, user: dict = Depends(_require_apikey)):
    models = model_service.list_models()
    return {"code": 0, "data": models}


@router.get("/{model_id}")
async def get_model(model_id: int, request: Request, user: dict = Depends(_require_apikey)):
    m = model_service.get_model(model_id)
    if not m:
        raise HTTPException(404, "模型不存在")
    return {"code": 0, "data": m}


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
