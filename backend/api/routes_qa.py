"""
API routes - Smart QA (智能问答)
"""
import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File

from services import chat_service
from services import filing_service
from services import agent_service
from services.auth import get_user_by_api_key

logger = logging.getLogger('cwai-platform.qa')

router = APIRouter(prefix="/api/qa", tags=["QA"])


def _get_user(request: Request) -> dict:
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(403, "API Key无效")
    return user


@router.get("/sessions")
async def list_sessions(request: Request, bot_id: int = None, user: dict = Depends(_get_user)):
    sessions = chat_service.list_sessions(user['id'], bot_id)
    return {"code": 0, "data": sessions}


@router.get("/sessions/{session_id}")
async def get_session(session_id: int, request: Request, user: dict = Depends(_get_user)):
    session = chat_service.get_session(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")
    return {"code": 0, "data": session}


@router.post("/sessions")
async def create_session(request: Request, user: dict = Depends(_get_user)):
    body = await request.json()
    bot_id = body.get('bot_id')
    title = body.get('title', '新对话')
    if not bot_id:
        raise HTTPException(400, "bot_id不能为空")
    session = chat_service.create_session(user['id'], bot_id, title)
    return {"code": 0, "data": session, "message": "会话创建成功"}


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: int, request: Request, user: dict = Depends(_get_user)):
    session = chat_service.get_session(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")
    chat_service.delete_session(session_id)
    return {"code": 0, "message": "会话已删除"}


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: int, request: Request, user: dict = Depends(_get_user)):
    session = chat_service.get_session(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")
    messages = chat_service.get_messages(session_id)
    return {"code": 0, "data": messages}


@router.post("/chat")
async def qa_chat(request: Request, user: dict = Depends(_get_user)):
    """
    QA chat (smart QA with multimodal support).
    Body: {session_id, question, file_id?}
    """
    body = await request.json()
    session_id = body.get('session_id')
    question = body.get('question', '')
    file_id = body.get('file_id', '')

    if not session_id:
        raise HTTPException(400, "session_id不能为空")

    session = chat_service.get_session(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")

    bot = None
    try:
        from services import bot_service
        bot = bot_service.get_bot(session['bot_id'])
    except Exception:
        bot = None
    agent_name = (bot or {}).get('agent_name') or ''
    bindings = (session.get('metadata') or {}).get('bindings') or {}
    hermes_session_id = bindings.get('hermes_session_id') or ''

    if not agent_name or not agent_service or not hasattr(agent_service, 'get_service'):
        # 兵底：智能体未关联或 hermes 模块不可用时回退到原 mock 回答
        answer = _mock_answer(question, file_id)
        metadata = {}
        if '人工' in question or '转人工' in question:
            answer = "好的，正在为你转接人工客服...\n\n当前人工客服在线，预计1分30秒后为你接入。你也可以先描述你的问题，人工客服会优先处理。"
            metadata['service_type'] = 'human'
        chat_service.add_message(session_id, 'user', question, file_id)
        chat_service.add_message(session_id, 'assistant', answer, '', metadata)
        return {"code": 0, "data": {"answer": answer, "service_type": metadata.get('service_type', 'ai')}}

    # 先写用户消息
    chat_service.add_message(session_id, 'user', question, file_id)

    try:
        hermes = agent_service.get_service()
        # 首次提问时创建 hermes 会话
        if not hermes_session_id:
            conv = hermes.create_conversation(agent_name)
            hermes_session_id = conv['session_id']
            chat_service.save_session_bindings(session_id, {'hermes_session_id': hermes_session_id})
        file_id_for_hermes = file_id or ''
        answer, metadata = hermes.chat_single_turn(
            agent_name, hermes_session_id, question,
            file_id=file_id_for_hermes,
            user_id=str(user['id']),
            save_console=False,
            persist_history=True, save_source='open_http',
            hermes_source='app',
            user_role=user.get('role') or '',
            user_name=user.get('display_name') or user.get('username') or '',
        )
        metadata['agent_name'] = agent_name
    except Exception as e:
        logger.error("hermes 智能体对话失败 agent=%s: %s", agent_name, e)
        answer = f"智能体调用失败：{e}"
        metadata = {'agent_name': agent_name}

    # 人工客服关键词 → 走人工服务（前置）
    if '人工' in question or '转人工' in question:
        answer = "好的，正在为你转接人工客服...\n\n当前人工客服在线，预计1分30秒后为你接入。你也可以先描述你的问题，人工客服会优先处理。"
        metadata['service_type'] = 'human'

    chat_service.add_message(session_id, 'assistant', answer, '', metadata)
    return {"code": 0, "data": {
        "answer": answer,
        "service_type": metadata.get('service_type', 'ai'),
        "session_id": hermes_session_id,
    }}


def _mock_answer(question: str, file_id: str) -> str:
    if file_id:
        return filing_service.parse_image_explanation(file_id, [])
    if any(kw in question for kw in ['年报', '填报', '公示']):
        return "根据《企业信息公示暂行条例》和《年度报告公示暂行办法》：\n\n**1. 年报期限**：每年1月1日至6月30日\n\n**2. 填报内容**：企业基本信息、资产状况、社保信息、知识产权、对外担保等\n\n**3. 注意事项**：\n- 填报内容须真实、准确、完整\n- 已注销企业不需填报\n- 发现年报信息有误可于当年6月30日前更正\n\n如需了解具体某个字段的填写方法，请在对话框中输入字段名称。"
    if any(kw in question for kw in ['信用', '异常', '修复']):
        return "关于信用修复：\n\n**列入经营异常名录的情形**：\n- 未按时年报\n- 公示信息弄虚作假\n- 注册地址失联\n\n**修复流程**：\n1. 企业完成年度报告并向市场监管部门申请移出\n2. 市场监管部门在20个工作日内完成核查\n3. 符合条件的移出经营异常名录\n\n是否有具体的信用修复问题需要帮助？"
    return (f"已收到你的问题：\"{question}\"\n\n根据年报填报指南，我建议你从以下几个方面了解：\n\n"
            "1. **基础信息**：企业名称、统一社会信用代码、法定代表人等\n"
            "2. **财务信息**：营业收入、净利润、资产总额等\n"
            "3. **社保信息**：参保人数等\n"
            "4. **公示信息**：相关行政许可、知识产权出质等\n\n"
            "如果你想了解某个具体字段的填写方法，请输入字段名称（如\"注册资本怎么填？\"、\"法人在哪里填？\"）。\n\n"
            "如需人工服务，请发送\"人工\"或\"转人工\"。")


@router.post("/upload")
async def upload_file(request: Request, file: UploadFile = File(...), user: dict = Depends(_get_user)):
    """Upload file for multimodal QA."""
    import os
    import uuid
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
