"""
API routes - Supervision (分级分类监管)
"""
from fastapi import APIRouter, Depends, HTTPException, Request

from services import supervision_service
from services.auth import get_user_by_api_key

router = APIRouter(prefix="/api/supervision", tags=["Supervision"])


def _get_user(request: Request) -> dict:
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(403, "API Key无效")
    return user


def _is_admin(user: dict):
    return user['role'] in ('admin', 'supervisor')


@router.get("/tasks")
async def list_tasks(request: Request, level: str = None, status: str = None, 
                     entity_type: str = None, user: dict = Depends(_get_user)):
    tasks = supervision_service.list_tasks(level, status, entity_type)
    return {"code": 0, "data": tasks}


@router.get("/stats")
async def get_stats(request: Request, user: dict = Depends(_get_user)):
    stats = supervision_service.get_statistics()
    return {"code": 0, "data": stats}


@router.get("/tasks/{task_id}")
async def get_task(task_id: int, request: Request, user: dict = Depends(_get_user)):
    task = supervision_service.get_task(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    return {"code": 0, "data": task}


@router.post("/tasks")
async def create_task(request: Request, user: dict = Depends(_get_user)):
    if not _is_admin(user):
        raise HTTPException(403, "无权限创建监管任务")
    body = await request.json()
    if not body.get('name'):
        raise HTTPException(400, "任务名称不能为空")
    task = supervision_service.create_task(body)
    return {"code": 0, "data": task, "message": "监管任务创建成功"}


@router.put("/tasks/{task_id}")
async def update_task(task_id: int, request: Request, user: dict = Depends(_get_user)):
    if not _is_admin(user):
        raise HTTPException(403, "无权限修改监管任务")
    body = await request.json()
    task = supervision_service.update_task(task_id, body)
    if not task:
        raise HTTPException(404, "任务不存在")
    return {"code": 0, "data": task, "message": "任务已更新"}


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: int, request: Request, user: dict = Depends(_get_user)):
    if not _is_admin(user):
        raise HTTPException(403, "无权限删除监管任务")
    supervision_service.delete_task(task_id)
    return {"code": 0, "message": "任务已删除"}


@router.post("/tasks/{task_id}/assign")
async def assign_task(task_id: int, request: Request, user: dict = Depends(_get_user)):
    if not _is_admin(user):
        raise HTTPException(403, "无权限分配任务")
    body = await request.json()
    assignee = body.get('assignee', '')
    if not assignee:
        raise HTTPException(400, "请输入处理人")
    task = supervision_service.assign_task(task_id, assignee)
    if not task:
        raise HTTPException(404, "任务不存在")
    return {"code": 0, "data": task, "message": f"任务已分配给 {assignee}"}


@router.put("/tasks/{task_id}/status")
async def update_task_status(task_id: int, request: Request, user: dict = Depends(_get_user)):
    if not _is_admin(user):
        raise HTTPException(403, "无权限修改任务状态")
    body = await request.json()
    status = body.get('status', '')
    valid_statuses = ['discovered', 'assigned', 'processing', 'completed', 'overdue', 'closed']
    if status not in valid_statuses:
        raise HTTPException(400, f"无效状态，有效值：{' / '.join(valid_statuses)}")
    task = supervision_service.update_task_status(task_id, status)
    if not task:
        raise HTTPException(404, "任务不存在")
    status_labels = {'discovered': '已发现', 'assigned': '已分配', 'processing': '处理中', 
                     'completed': '已完成', 'overdue': '已超时', 'closed': '已关闭'}
    return {"code": 0, "data": task, "message": f"任务状态已更新为「{status_labels.get(status, status)}」"}


# ==================== 监管对象分级 ====================

@router.get("/classification")
async def get_classification(request: Request, user: dict = Depends(_get_user)):
    """Get entity classification by level."""
    # Mock classification data
    classification = {
        "levels": [
            {"level": "high", "label": "高风险", "count": 476, "description": "信用记录差、多次经营异常", "color": "#ff4d4f"},
            {"level": "medium", "label": "中风险", "count": 2191, "description": "存在轻微经营异常", "color": "#fa8c16"},
            {"level": "low", "label": "低风险", "count": 24526, "description": "偶有轻微失信", "color": "#faad14"},
            {"level": "good", "label": "信用良好", "count": 14312, "description": "无异常记录", "color": "#52c41a"}
        ],
        "total": 41305,
        "last_updated": "2025-06-30 23:59:59"
    }
    return {"code": 0, "data": classification}
