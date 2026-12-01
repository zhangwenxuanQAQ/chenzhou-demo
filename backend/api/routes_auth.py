"""
API routes - Authentication, Users
"""
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Optional

from services import auth as auth_service
from services import user_service
import logging

router = APIRouter(tags=["auth & users"])


# ---- Auth ----

@router.post("/api/auth/login")
async def login(request: Request):
    """User login."""
    body = await request.json()
    username = body.get('username')
    password = body.get('password')
    if not username or not password:
        raise HTTPException(400, "用户名和密码不能为空")
    user = auth_service.login(username, password)
    if not user:
        raise HTTPException(401, "用户名或密码错误")
    return {"code": 0, "data": user, "message": "登录成功"}


@router.get("/api/auth/account-lookup")
async def account_lookup(credit_code: str = ''):
    """登录前按统一社会信用代码 / 注册号查询账户资料。

    供「联络员登录 / 经营者登录」在填写代码后自动带回其他登录信息。
    只返回登录表单所需的白名单字段，不下发 api_key / password_hash 等凭据；
    未查询到时返回 found=false，前端保持用户已输入内容不做改动。
    """
    account = user_service.lookup_account_by_credit_code(credit_code)
    return {"code": 0, "data": {"found": bool(account), "account": account or {}}}


@router.post("/api/auth/register")
async def register(request: Request):
    """User registration."""
    body = await request.json()
    username = body.get('username')
    password = body.get('password')
    display_name = body.get('display_name', '')
    phone = body.get('phone', '')
    email = body.get('email', '')
    user_type = body.get('user_type', 'enterprise')
    if not username or not password:
        raise HTTPException(400, "用户名和密码不能为空")
    if len(password) < 6:
        raise HTTPException(400, "密码长度不能少于6位")
    try:
        user = auth_service.register(username, password, display_name, phone, email,
                                     user_type=user_type)
        return {"code": 0, "data": user, "message": "注册成功"}
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---- Users ----

class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    status: Optional[str] = None


@router.get("/api/users")
async def list_users(request: Request):
    """List all users."""
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    from services.auth import get_user_by_api_key
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(401, "API Key无效或已过期")
    users = user_service.list_users()
    # Mask API keys for non-admin
    if user['role'] != 'admin':
        for u in users:
            u['api_key'] = u['api_key'][:8] + '...'
    return {"code": 0, "data": users}


@router.get("/api/users/me")
async def get_me(request: Request):
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = auth_service.get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(401, "API Key无效或已过期")
    if user.get('password_hash'):
        del user['password_hash']
    from services import role_service
    try:
        user['menu_keys'] = role_service.get_user_menu_keys(user.get('role'))
    except Exception:
        user['menu_keys'] = []
    return {"code": 0, "data": user}


@router.get("/api/users/{user_id}")
async def get_user(user_id: int, request: Request):
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = auth_service.get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(401, "API Key无效或已过期")
    target = user_service.get_user(user_id)
    if not target:
        raise HTTPException(404, "用户不存在")
    if user['role'] != 'admin' and user['id'] != user_id:
        raise HTTPException(403, "无权限查看该用户")
    return {"code": 0, "data": target}


@router.put("/api/users/{user_id}")
async def update_user(user_id: int, request: Request):
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = auth_service.get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(401, "API Key无效或已过期")
    if user['role'] != 'admin' and user['id'] != user_id:
        raise HTTPException(403, "无权限修改该用户")
    body = await request.json()
    updated = user_service.update_user(user_id, body)
    return {"code": 0, "data": updated}


@router.put("/api/users/{user_id}/password")
async def update_password(user_id: int, request: Request):
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    body = await request.json()
    old_password = body.get('old_password')
    new_password = body.get('new_password')
    if not old_password or not new_password:
        raise HTTPException(400, "请输入原密码和新密码")
    if len(new_password) < 6:
        raise HTTPException(400, "新密码长度不能少于6位")
    success = user_service.update_password(user_id, old_password, new_password, api_key)
    if not success:
        raise HTTPException(400, "原密码错误或无权限")
    return {"code": 0, "message": "密码修改成功"}


@router.post("/api/users/{user_id}/toggle-status")
async def toggle_user_status(user_id: int, request: Request):
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = auth_service.get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(401, "API Key无效或已过期")
    if user['role'] != 'admin':
        raise HTTPException(403, "仅管理员可操作")
    target = user_service.get_user(user_id)
    if not target:
        raise HTTPException(404, "用户不存在")
    new_status = 'disabled' if target['status'] == 'active' else 'active'
    updated = user_service.set_user_status(user_id, new_status)
    return {"code": 0, "data": updated}


@router.post("/api/users/{user_id}/regenerate-api-key")
async def regenerate_api_key(user_id: int, request: Request):
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = auth_service.get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(401, "API Key无效或已过期")
    if user['role'] != 'admin' and user['id'] != user_id:
        raise HTTPException(403, "无权限")
    new_key = user_service.regenerate_api_key(user_id)
    return {"code": 0, "data": {"api_key": new_key}, "message": "API Key已重新生成"}
