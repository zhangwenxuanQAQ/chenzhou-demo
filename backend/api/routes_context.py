"""平台上下文同步 API：快照读取 + 结构化同步指令落库。"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from services import context_sync_service
from services.auth import make_apikey_dependency

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/context", tags=["ContextSync"])
_require_apikey = make_apikey_dependency()


@router.get("/snapshot")
async def get_snapshot(request: Request,
                       record_id: int = None, report_id: int = None, flow_id: int = None,
                       user: dict = Depends(_require_apikey)):
    snapshot = context_sync_service.build_snapshot(
        user, record_id=record_id, report_id=report_id, flow_id=flow_id)
    return {"code": 0, "data": snapshot}


@router.post("/sync")
async def sync_context(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    record_id = body.get('record_id')
    report_id = body.get('report_id')
    flow_id = body.get('flow_id')
    directives = body.get('directives')

    snapshot = context_sync_service.build_snapshot(
        user, record_id=record_id, report_id=report_id, flow_id=flow_id,
        client_state=body.get('client_state'))
    fields = (snapshot.get('current') or {}).get('fields') or []

    if isinstance(directives, str):
        parsed = context_sync_service.parse_sync_directives(directives)
    elif isinstance(directives, dict):
        raw = dict(directives)
        parsed = {
            'answer': '',
            'profile_updates': raw.get('enterprise_profile') or {},
            'current_updates': raw.get('current_filling') or {},
            'field_fills': raw.get('field_fills') or [],
            'report_id': raw.get('report_id') or report_id,
            'directives': ['MANUAL'],
        }
    else:
        raise HTTPException(400, "directives 不能为空")

    applied = context_sync_service.apply_sync_directives(
        user, parsed, record_id=record_id, report_id=report_id,
        flow_id=flow_id, fields=fields)
    latest = context_sync_service.build_snapshot(
        user, record_id=record_id, report_id=report_id, flow_id=flow_id)
    return {"code": 0, "data": {"applied": applied, "snapshot": latest}}
