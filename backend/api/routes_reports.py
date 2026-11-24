"""
API routes - Reports (报告自动生成)
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from typing import Optional

from services import report_service
from services.auth import get_user_by_api_key

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _get_user(request: Request) -> dict:
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(403, "API Key无效")
    return user


@router.get("/")
async def list_reports(request: Request, category: str = None, user: dict = Depends(_get_user)):
    user_id = user['id']
    reports = report_service.list_reports(user_id, category)
    return {"code": 0, "data": reports}


@router.get("/{report_id}")
async def get_report(report_id: int, request: Request, user: dict = Depends(_get_user)):
    report = report_service.get_report(report_id)
    if not report:
        raise HTTPException(404, "报告不存在")
    if report['user_id'] != user['id'] and user['role'] != 'admin':
        raise HTTPException(403, "无权限查看该报告")
    return {"code": 0, "data": report}


@router.post("/generate")
async def generate_report(request: Request, user: dict = Depends(_get_user)):
    """Generate a new report."""
    body = await request.json()
    report_type = body.get('report_type', 'enterprise_summary')
    extra = body.get('extra', {})
    
    valid_types = ['enterprise_summary', 'supervision_report', 'region_analysis', 'risk_report']
    if report_type not in valid_types:
        raise HTTPException(400, f"报告类型无效，有效值：{' / '.join(valid_types)}")
    
    report = report_service.generate_report(user['id'], report_type, extra)
    return {"code": 0, "data": report, "message": "报告已生成"}


@router.delete("/{report_id}")
async def delete_report(report_id: int, request: Request, user: dict = Depends(_get_user)):
    report = report_service.get_report(report_id)
    if not report:
        raise HTTPException(404, "报告不存在")
    if report['user_id'] != user['id'] and user['role'] != 'admin':
        raise HTTPException(403, "无权限删除该报告")
    report_service.delete_report(report_id)
    return {"code": 0, "message": "报告已删除"}
