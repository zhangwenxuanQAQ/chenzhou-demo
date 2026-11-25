"""
郴州市经营主体AI年报服务平台
FastAPI Main Application
"""
import sys
import os
from pathlib import Path

# Add backend directory to path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import database
from seed_data import seed_data
from services.auth import ensure_default_admin
from api import (
    routes_auth,
    routes_models,
    routes_agents,
    routes_bots,
    routes_forms,
    routes_filling,
    routes_qa,
    routes_supervision,
    routes_reports,
    routes_knowledge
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
seed_data()
logger.info("Database initialized and demo data seeded.")

# Create FastAPI app
app = FastAPI(
    title="郴州市经营主体AI年报服务平台",
    description="基于AI大模型的年报智能填报、智能问答、分级分类监管、报告自动生成平台",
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


# Register routers
app.include_router(routes_auth.router)
app.include_router(routes_models.router)
app.include_router(routes_agents.router)
app.include_router(routes_bots.router)
app.include_router(routes_forms.router)
app.include_router(routes_filling.router)
app.include_router(routes_qa.router)
app.include_router(routes_supervision.router)
app.include_router(routes_reports.router)
app.include_router(routes_knowledge.router)

# 挂载前端静态资源 (Docker 部署时启用：./frontend-dist)
_frontend_dist = Path(backend_dir) / "frontend-dist"
if _frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_frontend_dist), html=True), name="frontend")
    logger.info(f"Serving frontend from {_frontend_dist}")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting backend server on http://0.0.0.0:8301")
    uvicorn.run(app, host="0.0.0.0", port=8301, log_level="info")
