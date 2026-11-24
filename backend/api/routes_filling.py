"""
API routes - Smart Filling (智能填报)
"""
import json
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from typing import Optional

from services import form_service
from services import filing_service
from services import chat_service
from services.auth import get_user_by_api_key

router = APIRouter(prefix="/api/filling", tags=["Filling"])


def _get_user(request: Request) -> dict:
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(403, "API Key无效")
    return user


@router.post("/select-form/{template_id}")
async def select_form(template_id: int, request: Request, user: dict = Depends(_get_user)):
    """Select a form template to start filling. Returns or creates a draft record."""
    record = form_service.get_filling_record(user['id'], template_id)
    return {"code": 0, "data": record, "message": f"已选择表单，填报进度 {record.get('progress', 0)}%"}


@router.get("/record/{record_id}")
async def get_record(record_id: int, request: Request, user: dict = Depends(_get_user)):
    """Get form record data."""
    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    return {"code": 0, "data": record}


@router.put("/record/{record_id}")
async def save_record(record_id: int, request: Request, user: dict = Depends(_get_user)):
    """Save form record data (progress)."""
    body = await request.json()
    data = body.get('data', {})
    record = form_service.save_record_data(record_id, data)
    return {"code": 0, "data": record, "message": "填报进度已保存"}


@router.post("/record/{record_id}/submit")
async def submit_record(record_id: int, request: Request, user: dict = Depends(_get_user)):
    """Submit the completed form."""
    record = form_service.submit_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    return {"code": 0, "data": record, "message": "年报填报已提交成功"}


@router.post("/record/{record_id}/ai-fill")
async def ai_fill(record_id: int, request: Request, user: dict = Depends(_get_user)):
    """Trigger AI auto-fill for the form record."""
    record = filing_service.auto_fill_form(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    return {"code": 0, "data": record, "message": f"AI智能预填完成，当前进度 {record.get('progress', 0)}%"}


# ==================== Filling Chat (边问边填) ====================

@router.get("/record/{record_id}/fields")
async def get_record_fields(record_id: int, request: Request, user: dict = Depends(_get_user)):
    """Get form fields for a record (for chat context)."""
    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    template_id = record['template_id']
    version = form_service.get_version_by_template(template_id)
    return {"code": 0, "data": {"fields": version['fields'] if version else [], "record": record}}


@router.post("/chat")
async def filling_chat(request: Request, user: dict = Depends(_get_user)):
    """
    Chat with AI assistant for filling.
    Body: {session_id, question, file_id?, record_id?}
    Returns: {answer, field_fills, suggestions}
    """
    body = await request.json()
    session_id = body.get('session_id')
    question = body.get('question', '')
    record_id = body.get('record_id')
    file_id = body.get('file_id', '')
    bot_id = body.get('bot_id', 1)

    if not session_id:
        raise HTTPException(400, "session_id不能为空")

    # Get form context
    form_context = []
    if record_id:
        record = form_service.get_record(record_id)
        if record:
            version = form_service.get_version_by_template(record['template_id'])
            if version:
                form_context = version.get('fields', [])

    # Add user message
    chat_service.add_message(session_id, 'user', question, file_id)

    # If file provided, trigger image analysis
    if file_id:
        result = filing_service.parse_image_explanation(file_id, form_context)
    else:
        result = filing_service.simulate_ai_response(question, form_context, user['id'], bot_id)

    # Add bot message
    answer_text = result['answer']
    metadata = {
        "field_fills": result.get('field_fills', []),
        "suggestions": result.get('suggestions', [])
    }
    chat_service.add_message(session_id, 'assistant', answer_text, '', metadata)

    return {"code": 0, "data": result}


@router.post("/chat/apply-fill/{record_id}")
async def apply_field_fills(record_id: int, request: Request, user: dict = Depends(_get_user)):
    """Apply field fills from AI response to the form record."""
    body = await request.json()
    field_fills = body.get('field_fills', [])
    if not field_fills:
        raise HTTPException(400, "没有可填入的字段")
    
    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    
    existing_data = record.get('data', {})
    if isinstance(existing_data, str):
        existing_data = json.loads(existing_data or '{}')
    
    for fill in field_fills:
        code = fill.get('code', '')
        value = fill.get('value', '')
        if code and value:
            existing_data[code] = value
    
    record = form_service.save_record_data(record_id, existing_data)
    return {"code": 0, "data": record, "message": f"已将 {len(field_fills)} 个字段填入表单"}


# ==================== Upload File for Filling Chat ====================

@router.post("/upload")
async def upload_file(request: Request, file: UploadFile = File(...), user: dict = Depends(_get_user)):
    """Upload a file for image analysis in filling chat."""
    import os
    import uuid
    import database
    
    # Save file to data directory
    data_dir = database.DATA_DIR
    os.makedirs(data_dir, exist_ok=True)
    ext = os.path.splitext(file.filename or 'file.txt')[1]
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(data_dir, filename)
    content = await file.read()
    with open(filepath, 'wb') as f:
        f.write(content)
    
    rel_path = os.path.relpath(filepath, database.PROJECT_ROOT)
    return {"code": 0, "data": {"file_id": rel_path, "filename": file.filename}, "message": "文件上传成功"}
