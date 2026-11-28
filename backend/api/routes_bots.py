"""
API routes - Bots
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from typing import Dict, Any

from services import bot_service
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/bots", tags=["Bots"])

_require_apikey = make_apikey_dependency(roles=('admin', 'bot_admin'))
# 智能问答页（/qa）面向所有登录用户，仅验证 key 有效、不限制角色
_require_apikey_any = make_apikey_dependency(roles=None)


@router.get("/")
async def list_bots(request: Request, agent_id: str = None, agent_name: str = None,
                    keyword: str = '', user: dict = Depends(_require_apikey)):
    bots = bot_service.list_bots(agent_id=agent_id, agent_name=agent_name, keyword=keyword)
    return {"code": 0, "data": bots}


@router.get("/published")
async def list_bots_published(request: Request):
    """返回已发布的机器人列表。

    悬浮球/演示页在登录态失效或跨环境复用旧 key 时也需要加载机器人；
    该接口只暴露非敏感的机器人元数据，因此不要求 API Key。
    """
    bots = bot_service.list_bots(only_published=True)
    return {"code": 0, "data": bots}


@router.get("/{bot_id}")
async def get_bot(bot_id: int, request: Request, user: dict = Depends(_require_apikey)):
    b = bot_service.get_bot(bot_id)
    if not b:
        raise HTTPException(404, "机器人不存在")
    return {"code": 0, "data": b}


@router.post("/")
async def create_bot(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    if not body.get('name'):
        raise HTTPException(400, "机器人名称不能为空")
    if not body.get('agent_id'):
        raise HTTPException(400, "必须选择智能体")
    b = bot_service.create_bot(body)
    return {"code": 0, "data": b, "message": "机器人创建成功"}


@router.put("/{bot_id}")
async def update_bot(bot_id: int, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    b = bot_service.update_bot(bot_id, body)
    if not b:
        raise HTTPException(404, "机器人不存在")
    return {"code": 0, "data": b, "message": "机器人更新成功"}


@router.delete("/{bot_id}")
async def delete_bot(bot_id: int, request: Request, user: dict = Depends(_require_apikey)):
    bot_service.delete_bot(bot_id)
    return {"code": 0, "message": "机器人已删除"}


@router.post("/{bot_id}/publish")
async def publish_bot(bot_id: int, request: Request, user: dict = Depends(_require_apikey)):
    b = bot_service.set_published(bot_id, 1)
    if not b:
        raise HTTPException(404, "机器人不存在")
    return {"code": 0, "data": b, "message": "机器人已发布"}


@router.post("/{bot_id}/unpublish")
async def unpublish_bot(bot_id: int, request: Request, user: dict = Depends(_require_apikey)):
    b = bot_service.set_published(bot_id, 0)
    if not b:
        raise HTTPException(404, "机器人不存在")
    return {"code": 0, "data": b, "message": "机器人已下架"}
