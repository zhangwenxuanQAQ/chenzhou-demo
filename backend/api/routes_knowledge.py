"""
API routes - Knowledge Base (知识库管理)
"""
import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form

from services import knowledge
from services.auth import get_user_by_api_key
import database

router = APIRouter(prefix="/api/kb", tags=["Knowledge Base"])


def _get_user(request: Request) -> dict:
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(403, "API Key无效")
    return user


@router.get("/")
async def list_documents(request: Request, category: str = None, user: dict = Depends(_get_user)):
    docs = knowledge.list_documents(category)
    return {"code": 0, "data": docs}


@router.get("/search")
async def search_documents(request: Request, q: str, user: dict = Depends(_get_user)):
    docs = knowledge.search_documents(q)
    return {"code": 0, "data": docs}


@router.get("/{doc_id}")
async def get_document(doc_id: int, request: Request, user: dict = Depends(_get_user)):
    doc = knowledge.get_document(doc_id)
    if not doc:
        raise HTTPException(404, "文档不存在")
    return {"code": 0, "data": doc}


@router.post("/")
async def add_document(request: Request, user: dict = Depends(_get_user)):
    body = await request.json()
    if not body.get('name'):
        raise HTTPException(400, "文档名称不能为空")
    doc = knowledge.add_document(body)
    return {"code": 0, "data": doc, "message": "知识库文档添加成功"}


@router.post("/upload")
async def upload_document(request: Request,
                          file: UploadFile = File(...),
                          category: str = Form('年报知识'),
                          user: dict = Depends(_get_user)):
    """Upload a file to knowledge base."""
    data_dir = database.DATA_DIR
    kb_dir = os.path.join(data_dir, 'kb')
    os.makedirs(kb_dir, exist_ok=True)
    
    ext = os.path.splitext(file.filename or 'file')[1]
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(kb_dir, filename)
    content = await file.read()
    with open(filepath, 'wb') as f:
        f.write(content)
    
    rel_path = os.path.relpath(filepath, database.PROJECT_ROOT)
    content_preview = content[:200].decode('utf-8', errors='ignore') if content else ''
    
    doc = knowledge.add_document({
        'name': file.filename or '未知文件',
        'file_path': rel_path,
        'file_type': ext.lstrip('.'),
        'category': category,
        'content_preview': content_preview
    })
    return {"code": 0, "data": doc, "message": "文件已上传到知识库"}


@router.delete("/{doc_id}")
async def delete_document(doc_id: int, request: Request, user: dict = Depends(_get_user)):
    doc = knowledge.get_document(doc_id)
    if not doc:
        raise HTTPException(404, "文档不存在")
    knowledge.delete_document(doc_id)
    return {"code": 0, "message": "知识库文档已删除"}
