"""
郴州市经营主体AI年报服务平台
FastAPI Main Application
"""
import sys
import os
import json
from pathlib import Path

# Add backend directory to path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi import FastAPI, Request, HTTPException, Response, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

import database
from seed_data import seed_data
from services.auth import ensure_default_admin
from services import hermes_bootstrap
from services import feature_seed
from api import (
    routes_auth,
    routes_models,
    routes_agents,
    routes_bots,
    routes_forms,
    routes_filling,
    routes_qa,
    routes_context,
    routes_supervision,
    routes_reports,
    routes_integration,
    routes_extensions,
    routes_knowledge,
    routes_knowledge_base,
    routes_roles,
    routes_annual_reports,
    routes_dashboard,
    routes_system,
    routes_group
)

# Setup logging
import logging
import config
_log_level = (config.log_level() or 'INFO').upper()
# 兼容：如果 logging.basicConfig 已设置 root handler（uvicorn 启动等），增量添加 FileHandler
_root = logging.getLogger()
if not any(isinstance(h, logging.FileHandler) and getattr(h, 'baseFilename', None) and h.baseFilename.endswith('backend.log') for h in getattr(_root, 'handlers', [])):
    _log_dir = os.path.join(backend_dir, "logs")
    os.makedirs(_log_dir, exist_ok=True)
    _log_file = os.path.join(_log_dir, "backend.log")
    _fh = logging.FileHandler(_log_file, encoding='utf-8')
    _fh.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s'))
    _fh.setLevel(_log_level)
    _root.addHandler(_fh)
_root.setLevel(_log_level)
logger = logging.getLogger('cwai-platform')

# Initialize database and seed data
logger.info("Initializing database...")
database.init_db()
ensure_default_admin()
try:
    seed_data()
except Exception as e:
    logger.exception(f"seed_data failed: {e}")
try:
    feature_seed.seed_feature_data()
except Exception as e:
    logger.exception(f"feature_seed failed: {e}")
# 兜底补偿：bots/form_templates/form_template_versions 没有 is_published 列则跳过，bots 已存在则补偿 is_published=1
for _t, _col in (('bots', 'is_published'), ('form_templates', 'is_published'), ('form_template_versions', 'is_published')):
    try:
        _c = database.get_connection()
        _cols = {r[1] for r in _c.execute(f"PRAGMA table_info({_t})").fetchall()}
        if _col in _cols:
            with _c:
                _c.execute(f"UPDATE {_t} SET {_col} = 1")
            logger.info(f"is_published fallback ok: {_t}")
    except Exception as e:
        logger.warning(f"is_published fallback for {_t} failed: {e}")
logger.info("Database initialized and demo data seeded.")

# Hermes Home：幂等创建默认 profile / 机器人 profile / 平台同步技能
try:
    _hermes_home = hermes_bootstrap.bootstrap_hermes_home()
    logger.info("Hermes home bootstrapped: %s", _hermes_home)
except Exception as e:
    logger.warning("Hermes home bootstrap failed: %s", e)

# 知识库：确保 default 智能体的「知识库知识查询」技能存在，并全量同步目录/文件
try:
    from services import knowledge_base
    _kb_sync = knowledge_base.ensure_skill()
    logger.info("Knowledge base skill synced: %s", _kb_sync)
except Exception as e:
    logger.warning("Knowledge base skill init failed: %s", e)


# Create FastAPI app
app = FastAPI(
    title="郴州市经营主体AI年报服务平台",
    description="基于AI大模型的年报智能填报、智能问答平台",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 尾斜杠兼容中间件：
# 前端 / 客户端常以 `/api/agents`（无尾斜杠）形式访问 list 接口，
# FastAPI 0.141 include_router 子路由只注册了带尾斜杠的 path，
# 而新版 FastAPI 不再有默认 307 跳转。这里手动 307 到带斜杠的路径。
# 仅白名单参与，避免误伤 /api/health 等其他 2 段路径。
_SLASH_COMPAT_PATHS = {
    '/api/agents', '/api/bots', '/api/models', '/api/forms',
    '/api/supervision', '/api/reports', '/api/filling',
    '/api/knowledge', '/api/qa', '/api/annual-reports',
}

from starlette.responses import RedirectResponse as _RedirectResponse


@app.middleware("http")
async def compat_trailing_slash(request: Request, call_next):
    path = request.url.path
    if path in _SLASH_COMPAT_PATHS and request.method.upper() in ('GET', 'POST', 'PUT', 'PATCH', 'DELETE'):
        return _RedirectResponse(
            url=path + '/' + (('?' + request.url.query) if request.url.query else ''),
            status_code=307,
        )
    return await call_next(request)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return Response(
        content=__import__('json').dumps({"code": 500, "message": f"服务器内部错误: {str(exc)}"}, ensure_ascii=False),
        status_code=500 if not hasattr(exc, 'status_code') else exc.status_code,
        media_type='application/json'
    )


# Health check
@app.get("/api/health")
async def health_check():
    return {"code": 0, "data": {"status": "ok"}, "message": "服务运行正常"}


# ==================== 当前用户（我的信息 / 修改密码 / 历史填报） ====================

def _require_current_user(request: Request):
    from services.auth import require_apikey
    return require_apikey(request)


@app.get("/api/users/me")
async def me_api(request: Request, user: dict = Depends(_require_current_user)):
    from services.user_service import get_user
    from services import role_service
    safe = get_user(user['id'])
    if not safe:
        return JSONResponse({"code": 404, "message": "用户不存在"}, status_code=404)
    safe['menu_keys'] = role_service.get_user_menu_keys(safe.get('role'))
    return {"code": 0, "data": safe}


@app.patch("/api/users/me")
async def me_update_api(request: Request, user: dict = Depends(_require_current_user)):
    body = await request.json()
    # 不允许改 username
    body.pop('username', None)
    from services.user_service import update_user
    updated = update_user(user['id'], body or {})
    return {"code": 0, "data": updated}


@app.post("/api/users/me/password")
async def me_change_password_api(request: Request, user: dict = Depends(_require_current_user)):
    body = await request.json()
    old_pwd = (body.get('old_password') or '').strip()
    new_pwd = (body.get('new_password') or '').strip()
    if not old_pwd or not new_pwd:
        return JSONResponse({"code": 400, "message": "请输入原密码和新密码"}, status_code=400)
    if len(new_pwd) < 6:
        return JSONResponse({"code": 400, "message": "新密码至少 6 位"}, status_code=400)
    from services.user_service import update_password
    ok = update_password(user['id'], old_pwd, new_pwd, user.get('api_key') or request.headers.get('X-API-Key'))
    if not ok:
        return JSONResponse({"code": 400, "message": "原密码错误"}, status_code=400)
    return {"code": 0, "data": None, "message": "密码修改成功，请重新登录"}


@app.get("/api/users/me/records")
async def me_records_api(request: Request, user: dict = Depends(_require_current_user)):
    """当前用户的历史填报记录（用于历史填报展示 + 智能填报基础信息回填）"""
    is_admin = (user.get('role') or '').strip().lower() == 'admin'
    conn = database.get_connection()
    sql = (
        "SELECT fr.id, fr.user_id, fr.template_id, ft.name AS template_name, "
        "fr.data_json, fr.status, fr.progress, fr.created_at, fr.updated_at, "
        "u.display_name AS user_display_name, u.username AS user_username "
        "FROM form_records fr "
        "LEFT JOIN form_templates ft ON ft.id = fr.template_id "
        "LEFT JOIN users u ON u.id = fr.user_id "
    )
    args: list = []
    if not is_admin:
        sql += " WHERE fr.user_id = ?"
        args.append(user['id'])
    sql += " ORDER BY fr.updated_at DESC"
    rows = conn.execute(sql, args).fetchall()
    data = []
    for r in rows:
        d = dict(r)
        try:
            d['data'] = json.loads(d.pop('data_json') or '{}')
        except Exception:
            d['data'] = {}
        d['is_owner'] = (d.get('user_id') == user['id'])
        data.append(d)
    return {"code": 0, "data": data}


@app.delete("/api/users/me/records/{record_id}")
async def me_delete_record_api(request: Request, record_id: int,
                               user: dict = Depends(_require_current_user)):
    """删除当前用户的一条历史填报记录"""
    is_admin = (user.get('role') or '').strip().lower() == 'admin'
    conn = database.get_connection()
    if is_admin:
        row = conn.execute(
            "SELECT id FROM form_records WHERE id = ?", (record_id,)
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT id FROM form_records WHERE id = ? AND user_id = ?",
            (record_id, user['id'])
        ).fetchone()
    if not row:
        return JSONResponse({"code": 404, "message": "记录不存在或无权限"}, status_code=404)
    with conn:
        conn.execute("DELETE FROM form_records WHERE id = ?", (record_id,))
    return {"code": 0, "message": "记录已删除"}


@app.delete("/api/users/me/records")
async def me_batch_delete_records_api(request: Request,
                                      user: dict = Depends(_require_current_user)):
    """批量删除当前用户的历史填报记录。body: { ids: [int] } """
    try:
        body = await request.json()
    except Exception:
        body = {}
    ids = body.get('ids') or []
    ids = [int(x) for x in ids if str(x).strip().isdigit()]
    if not ids:
        return JSONResponse({"code": 400, "message": "请选择要删除的记录"}, status_code=400)
    is_admin = (user.get('role') or '').strip().lower() == 'admin'
    conn = database.get_connection()
    placeholders = ','.join('?' * len(ids))
    args: list = list(ids)
    where = f"fr.id IN ({placeholders})"
    if not is_admin:
        where += " AND fr.user_id = ?"
        args.append(user['id'])
    info = conn.execute(f"SELECT COUNT(*) AS c FROM form_records fr WHERE {where}", args).fetchone()
    if not info or info['c'] == 0:
        return JSONResponse({"code": 404, "message": "没有可删除的记录"}, status_code=404)
    with conn:
        if is_admin:
            cur = conn.execute(
                f"DELETE FROM form_records WHERE id IN ({placeholders})", ids
            )
        else:
            cur = conn.execute(
                f"DELETE FROM form_records WHERE id IN ({placeholders}) AND user_id = ?",
                (*ids, user['id'])
            )
        deleted = (cur.rowcount if cur else 0) or info['c']
    return {"code": 0, "deleted": deleted, "message": f"已删除 {deleted} 条记录"}


# Register routers
app.include_router(routes_auth.router)
app.include_router(routes_models.router)
app.include_router(routes_agents.router)
app.include_router(routes_bots.router)
app.include_router(routes_forms.router)
app.include_router(routes_filling.router)
app.include_router(routes_qa.router)
app.include_router(routes_context.router)
app.include_router(routes_supervision.router)
app.include_router(routes_reports.router)
app.include_router(routes_integration.router)
app.include_router(routes_extensions.router)
app.include_router(routes_knowledge.router)
app.include_router(routes_knowledge_base.router)
app.include_router(routes_roles.router)
app.include_router(routes_annual_reports.router)
app.include_router(routes_dashboard.router)
app.include_router(routes_system.router)
app.include_router(routes_group.router)

# 挂载前端静态资源
# 优先 ./frontend-dist (Docker 构建产物), 回退 ../frontend/dist (本地开发)
_frontend_dist = Path(backend_dir) / "frontend-dist"
if not _frontend_dist.is_dir():
    _frontend_dist = Path(backend_dir).parent / "frontend" / "dist"
if _frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_frontend_dist), html=True), name="frontend")
    logger.info(f"Serving frontend from {_frontend_dist}")
else:
    logger.warning("No frontend build found (frontend-dist or ../frontend/dist). Skip SPA mount.")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting backend server on http://0.0.0.0:8301")
    uvicorn.run(app, host="0.0.0.0", port=8301, log_level="info")
