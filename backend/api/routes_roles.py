"""
API routes - Roles / Role-Menus
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from typing import List, Optional

from services.auth import make_apikey_dependency
from services import role_service

# 角色管理仅 super admin 可改；me-menus / menu-tree 所有登录用户可读
require_admin = make_apikey_dependency(roles=('admin',))

router = APIRouter(tags=["roles"])


class RoleCreate(BaseModel):
    name: str
    description: Optional[str] = ''
    menu_keys: Optional[List[str]] = None


class RoleUpdate(BaseModel):
    description: Optional[str] = None
    menu_keys: Optional[List[str]] = None


@router.get("/api/roles/menus")
async def list_menus(user=Depends(require_admin)):
    """Menu tree for the role-management page (all keys)."""
    return {"code": 0, "data": role_service.list_menu_tree()}


@router.get("/api/roles")
async def list_roles(user=Depends(require_admin)):
    return {"code": 0, "data": role_service.list_roles()}


@router.post("/api/roles")
async def create_role(body: RoleCreate, user=Depends(require_admin)):
    try:
        role = role_service.create_role(body.name, body.description or '',
                                        body.menu_keys or [])
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"code": 0, "data": role, "message": "角色创建成功"}


@router.put("/api/roles/{name}")
async def update_role(name: str, body: RoleUpdate, user=Depends(require_admin)):
    try:
        role = role_service.update_role(name, body.description, body.menu_keys)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"code": 0, "data": role, "message": "角色更新成功"}


@router.delete("/api/roles/{name}")
async def delete_role(name: str, user=Depends(require_admin)):
    try:
        role_service.delete_role(name)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"code": 0, "message": "角色已删除"}


@router.get("/api/roles/me-menus")
async def me_menus(user=Depends(require_admin)):
    """Current user's visible menu keys."""
    keys = role_service.get_user_menu_keys(user.get('role'))
    return {"code": 0, "data": keys}


@router.get("/api/menu-tree")
async def menu_tree(request: Request):
    """Filtered menu tree for the sidebar — all authenticated users."""
    from services.auth import require_apikey
    user = require_apikey(request)
    keys = role_service.get_user_menu_keys(user.get('role'))
    visible = set(keys)
    tree = [
        {
            **group,
            'children': [c for c in group['children'] if c['key'] in visible],
        }
        for group in role_service.list_menu_tree()
    ]
    tree = [g for g in tree if g['children']]
    return {"code": 0, "data": tree}
