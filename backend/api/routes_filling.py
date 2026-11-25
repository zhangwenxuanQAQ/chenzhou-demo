"""
API routes - Smart Filling (智能填报：表单选择 / 进度 / 流式对话)
"""
import json
import os
import uuid
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from fastapi.responses import StreamingResponse

from llm_model.factory import LLMFactory
from services import form_service
from services import filing_service
from services import chat_service
from services import model_service
from services.auth import make_apikey_dependency

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/filling", tags=["Filling"])

_require_apikey = make_apikey_dependency()


def _sse(payload: dict) -> str:
    """构造一条 SSE 数据帧。"""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _build_model(model_id: int):
    """按主键创建文本模型客户端；复用 model_service._build_model_config 统一字段映射。"""
    model = model_service.get_model(model_id)
    if not model:
        raise HTTPException(400, f"模型 {model_id} 不存在")
    config = model_service._build_model_config(model)
    # 自动填报偏好：温度低、输出足够长
    config.setdefault('temperature', 0.2)
    config.setdefault('max_tokens', 4000)
    return model, LLMFactory.create_model(
        (model.get('model_type') or 'text'),
        config,
    )


def _save_filling_data(record_id: int, fields: list, data: dict,
                       progress: int = None):
    """根据 fields + data 计算（或沿用传入）进度后保存填报数据。"""
    if progress is None:
        progress = filing_service.calc_progress(fields or [], data)
    return form_service.save_record_data(record_id, data, progress)


def _apply_fills(record: dict, field_fills: list, fields: list) -> dict:
    """把对话提取的字段值合并进记录数据并保存（含进度重算）。"""
    data = filing_service.get_existing_data(record)
    valid_codes = {f.get('code') for f in (fields or [])}
    for f in field_fills or []:
        code = (f.get('code') or '').strip()
        if code and code in valid_codes and f.get('value') not in (None, ''):
            data[code] = f['value']
    return _save_filling_data(record['id'], fields, data)


# ==================== 表单选择 / 记录 ====================

@router.post("/select-form/{template_id}")
async def select_form(template_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """Select a form template to start filling. Returns or creates a draft record."""
    record = form_service.get_filling_record(user['id'], template_id)
    return {"code": 0, "data": record, "message": f"已选择表单，填报进度 {record.get('progress', 0)}%"}


@router.get("/record/{record_id}")
async def get_record(record_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """Get form record data."""
    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    return {"code": 0, "data": record}


@router.put("/record/{record_id}")
async def save_record(record_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """保存填报数据；不传 progress 时按信息项填写数量自动计算。"""
    body = await request.json()
    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    fields, _v, _s, _c = filing_service.build_form_context(record)
    data = body.get('data') or {}
    progress = body.get('progress')
    rec = _save_filling_data(record_id, fields, data,
                             progress if isinstance(progress, int) else None)
    return {"code": 0, "data": rec, "message": f"填报进度已保存，当前进度 {rec.get('progress', 0)}%"}


@router.get("/record/{record_id}/fields")
async def get_record_fields(record_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """获取记录的表单字段、版本与渲染 html（前端 iframe srcDoc 用）。"""
    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    fields, version, _steps, _cidx = filing_service.build_form_context(record)
    layout = (version or {}).get('layout') or {}
    html = layout.get('html', '') if isinstance(layout, dict) else ''
    # 仅返回非 step 字段给前端使用（不要 step 占位行）
    real_fields = [f for f in fields if (f.get('field_type') or f.get('type') or '') != 'step']
    return {"code": 0, "data": {
        "fields": real_fields,
        "version": (version or {}).get('version', ''),
        "version_id": (version or {}).get('id'),
        "html": html,
        "linkage": (version or {}).get('linkage', []),
    }}


# ==================== 模型选择 ====================

@router.get("/models")
async def get_filling_models(request: Request, user: dict = Depends(_require_apikey)):
    """获取可用于填报聊天的文本模型（文本/对话类 is_active）。"""
    m = model_service.list_models()
    # 仅返回文本/对话模型
    text_models = [x for x in m if (x.get('model_type') or '').lower() in ('text', 'chat')]
    return {"code": 0, "data": text_models}


# ==================== 流式对话（边问边填） ====================

@router.post("/chat/stream")
async def filling_chat_stream(request: Request, user: dict = Depends(_require_apikey)):
    """
    智能填报流式对话（SSE，支持模型选择与表单联动）。
    Body: {record_id, question, model_id, session_id?, file_id?}
    帧：
      data: {"type":"session","session_id":N}
      data: {"type":"delta","content":"增量文本","record_id":N}
      data: {"type":"done","answer":"完整回答","field_fills":[…],"progress":N,"record_id":N}
      data: {"type":"error","error":"错误信息"}
      data: [DONE]
    """
    body = await request.json()
    record_id = body.get('record_id')
    question = (body.get('question') or '').strip()
    model_id = body.get('model_id')
    file_id = body.get('file_id') or ''
    session_id = body.get('session_id')

    if not question:
        raise HTTPException(400, "question不能为空")
    if not model_id:
        raise HTTPException(400, "model_id不能为空")

    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")

    fields, _v, steps, current_idx = filing_service.build_form_context(record)
    data = filing_service.get_existing_data(record)
    current_step = steps[current_idx].get('name', '') if 0 <= current_idx < len(steps) else ''

    # 会话：沿用 session_id，否则惰性创建（首个问题后再创建，失败不阻断对话）
    session = chat_service.get_session(session_id) if session_id else None
    if not session:
        sessions = chat_service.list_sessions(user['id'])
        session = next((s for s in sessions if s.get('form_record_id') == record['id']), None)
        if not session:
            try:
                session = chat_service.create_session(user['id'], 1, '填报助手对话', form_record_id=record['id'])
            except Exception as e:
                logger.warning("创建填报会话失败: %s", e)
                session = None

    # 文件解析
    file_name, file_text = filing_service.file_to_text(file_id) if file_id else ('', '')

    def gen():
        yield _sse({"type": "session", "session_id": session['id'] if session else 0})

        if session:
            try:
                chat_service.add_message(session['id'], 'user', question, file_id=file_id)
            except Exception as e:
                logger.warning("记录用户消息失败: %s", e)

        history = chat_service.get_messages(session['id'])[:-1] if session else []
        # 把字段列表过滤掉 step 占位行再传给 LLM，仅保留当前步骤信息项
        current_step_fields = [
            f for f in fields
            if (f.get('field_type') or f.get('type') or '') != 'step'
        ]
        prompt = filing_service.build_filling_user_prompt(
            question, history, file_name, file_text,
            current_step_fields, data,
            step_name=current_step, steps=steps, current_idx=current_idx)

        try:
            model, llm = _build_model(model_id)
        except HTTPException as e:
            yield _sse({"type": "error", "error": str(e.detail)})
            return

        raw_parts = []
        for chunk in llm.stream_generate_with_messages(
                [{"role": "user", "content": prompt}], max_tokens=4000):
            if chunk.get('error'):
                yield _sse({"type": "error", "error": chunk['error']})
                return
            if chunk.get('done'):
                break
            c = chunk.get('content', '')
            r = chunk.get('reasoning_content', '')
            if c:
                raw_parts.append(c)
                yield _sse({"type": "delta", "content": c, "record_id": record['id']})
            if r:
                yield _sse({"type": "reasoning", "content": r})

        raw = ''.join(raw_parts).strip()
        parsed = filing_service.parse_filling_response(raw)
        final_record = record
        try:
            _apply_fills(record, parsed['field_fills'], fields)
            final_record = form_service.get_record(record['id'])
            if session:
                chat_service.add_message(session['id'], 'assistant', parsed['answer'], '', {
                    'field_fills': parsed['field_fills'],
                    'field_options': parsed.get('field_options', []),
                    'next_step': parsed.get('next_step', ''),
                })
        except Exception as e:
            logger.warning("应用填报结果失败: %s", e)

        yield _sse({
            "type": "done",
            "answer": parsed['answer'],
            "next_action": parsed.get('next_action', ''),
            "field_fills": parsed['field_fills'],
            "field_options": parsed.get('field_options', []),
            "next_step": parsed.get('next_step', ''),
            "progress": (final_record or {}).get('progress', 0),
            "record_id": record['id'],
        })
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ==================== Upload File for Filling Chat ====================

@router.post("/upload")
async def upload_file(request: Request, file: UploadFile = File(...), user: dict = Depends(_require_apikey)):
    """Upload a file for filling chat analysis."""
    import database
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
