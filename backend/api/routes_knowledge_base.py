"""
API routes - 知识库（目录树 + 文件）

与旧的 ``/api/kb``（扁平 kb_documents 文档）相互独立：
这里是「智能体与模型 / 知识库」模块使用的层级目录 + 文件接口，
所有写操作都会自动把目录与文件同步到 default 智能体的知识查询技能。
"""
import json
from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from services import knowledge_base as kb
from services.auth import make_apikey_dependency

router = APIRouter(prefix='/api/knowledge', tags=['Knowledge Base Tree'])
_require_apikey = make_apikey_dependency()


def _guard(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except kb.KnowledgeBaseError as exc:
        raise HTTPException(400, str(exc))


class DirCreate(BaseModel):
    parent_id: int = 0
    name: str


class DirRename(BaseModel):
    name: str


class DirMove(BaseModel):
    parent_id: int
    before_id: Optional[int] = None


class TextFileCreate(BaseModel):
    dir_id: int = 0
    name: str
    content: str = ''


class FileUpdate(BaseModel):
    name: Optional[str] = None
    content: Optional[str] = None


# ── 目录树 / 文件列表 / 统计 ────────────────────────────────────────────

@router.get('/tree')
async def tree(user: dict = Depends(_require_apikey)):
    """目录树（含各目录文件数量）+ 全局统计 + 技能同步状态。"""
    return {'code': 0, 'data': _guard(kb.list_tree)}


@router.get('/files')
async def files(dir_id: int = 0, recursive: bool = False, keyword: str = '',
                user: dict = Depends(_require_apikey)):
    """某目录下的文件列表；recursive=true 时包含所有子目录。"""
    return {'code': 0, 'data': _guard(kb.list_files, dir_id, recursive, keyword)}


@router.get('/files/{file_id}/content')
async def file_content(file_id: int, user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': _guard(kb.get_file_content, file_id)}


@router.get('/files/{file_id}/download')
async def download_file(file_id: int, user: dict = Depends(_require_apikey)):
    """下载知识库文件原文（保留上传时的文件名）。"""
    info = _guard(kb.get_file_download, file_id)
    filename = str(info['name']).replace('\r', ' ').replace('\n', ' ')
    disposition = f"attachment; filename*=UTF-8''{quote(filename, safe='')}"
    return FileResponse(
        path=str(info['path']),
        media_type='application/octet-stream',
        headers={'Content-Disposition': disposition},
    )


# ── 目录操作 ───────────────────────────────────────────────────────────

@router.post('/dirs')
async def create_dir(body: DirCreate, user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': _guard(kb.create_dir, body.parent_id, body.name),
            'message': '目录已创建并同步到技能'}


@router.put('/dirs/{dir_id}/rename')
async def rename_dir(dir_id: int, body: DirRename, user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': _guard(kb.rename_dir, dir_id, body.name),
            'message': '目录已重命名并同步到技能'}


@router.put('/dirs/{dir_id}/move')
async def move_dir(dir_id: int, body: DirMove, user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': _guard(kb.move_dir, dir_id, body.parent_id, body.before_id),
            'message': '目录已移动并同步到技能'}


@router.delete('/dirs/{dir_id}')
async def delete_dir(dir_id: int, user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': _guard(kb.delete_dir, dir_id),
            'message': '目录及其子目录、文件已删除并同步到技能'}


@router.post('/dirs/upload')
async def upload_directory(
    parent_id: int = Form(0),
    paths: str = Form(''),
    files: List[UploadFile] = File(...),
    user: dict = Depends(_require_apikey),
):
    """上传整个目录：浏览器 webkitdirectory 给出相对路径，按路径还原层级。"""
    try:
        rel_paths = json.loads(paths) if paths else []
    except Exception:
        rel_paths = []
    if not isinstance(rel_paths, list):
        rel_paths = []
    items = []
    for idx, up in enumerate(files or []):
        data = await up.read()
        rel = rel_paths[idx] if idx < len(rel_paths) else ''
        items.append({
            'path': str(rel or ''),
            'name': up.filename or (str(rel).split('/')[-1] if rel else 'unnamed'),
            'data': data,
        })
    return {'code': 0, 'data': _guard(kb.upload_directory, parent_id, items),
            'message': '目录已上传并同步到技能'}


# ── 文件操作 ───────────────────────────────────────────────────────────

@router.post('/files/upload')
async def upload_files(
    dir_id: int = Form(0),
    files: List[UploadFile] = File(...),
    user: dict = Depends(_require_apikey),
):
    """上传本地文件（可多选）到当前目录。"""
    items = []
    for up in files or []:
        items.append({'name': up.filename or 'unnamed', 'data': await up.read()})
    return {'code': 0, 'data': _guard(kb.upload_files, dir_id, items),
            'message': f'已上传 {len(items)} 个文件并同步到技能'}


@router.post('/files/text')
async def create_text_file(body: TextFileCreate, user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': {'id': _guard(kb.create_text_file, body.dir_id,
                                             body.name, body.content)},
            'message': '文本文件已创建并同步到技能'}


@router.put('/files/{file_id}')
async def update_file(file_id: int, body: FileUpdate, user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': _guard(kb.update_file, file_id, body.name, body.content),
            'message': '文件已更新并同步到技能'}


@router.delete('/files/{file_id}')
async def delete_file(file_id: int, user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': _guard(kb.delete_file, file_id),
            'message': '文件已删除并同步到技能'}


# ── 技能同步 ───────────────────────────────────────────────────────────

@router.get('/skill')
async def skill_status(user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': kb.sync_status()}


@router.post('/sync')
async def force_sync(user: dict = Depends(_require_apikey)):
    return {'code': 0, 'data': _guard(kb.sync_skill),
            'message': '知识库目录与文件已同步到 default 智能体技能'}
