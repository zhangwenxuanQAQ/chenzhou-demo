"""
API routes - Bots
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from typing import Dict, Any

from services import bot_service

router = APIRouter(prefix="/api/bots", tags=["Bots"])


def _require_apikey_admin(request: Request):
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    from services.auth import get_user_by_api_key
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(403, "API Key无效")
    if user['role'] not in ('admin', 'bot_admin'):
        raise HTTPException(403, "无权限操作机器人管理")
    return user


@router.get("/")
async def list_bots(request: Request, agent_id: int = None, agent_name: str = None,
                    keyword: str = '', user: dict = Depends(_require_apikey_admin)):
    bots = bot_service.list_bots(agent_id=agent_id, agent_name=agent_name, keyword=keyword)
    return {"code": 0, "data": bots}


@router.get("/{bot_id}")
async def get_bot(bot_id: int, request: Request, user: dict = Depends(_require_apikey_admin)):
    b = bot_service.get_bot(bot_id)
    if not b:
        raise HTTPException(404, "机器人不存在")
    return {"code": 0, "data": b}


@router.post("/")
async def create_bot(request: Request, user: dict = Depends(_require_apikey_admin)):
    body = await request.json()
    if not body.get('name'):
        raise HTTPException(400, "机器人名称不能为空")
    if not body.get('agent_id'):
        raise HTTPException(400, "必须选择智能体")
    b = bot_service.create_bot(body)
    return {"code": 0, "data": b, "message": "机器人创建成功"}


@router.put("/{bot_id}")
async def update_bot(bot_id: int, request: Request, user: dict = Depends(_require_apikey_admin)):
    body = await request.json()
    b = bot_service.update_bot(bot_id, body)
    if not b:
        raise HTTPException(404, "机器人不存在")
    return {"code": 0, "data": b, "message": "机器人更新成功"}


@router.delete("/{bot_id}")
async def delete_bot(bot_id: int, request: Request, user: dict = Depends(_require_apikey_admin)):
    bot_service.delete_bot(bot_id)
    return {"code": 0, "message": "机器人已删除"}
