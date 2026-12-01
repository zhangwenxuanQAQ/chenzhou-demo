"""
API routes - Smart QA (智能问答)
"""
import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from fastapi.responses import StreamingResponse

from services import chat_service
from services import filing_service
from services import agent_service
from services import context_sync_service
from services import local_chat_fallback
from services.auth import make_apikey_dependency

logger = logging.getLogger('cwai-platform.qa')

router = APIRouter(prefix="/api/qa", tags=["QA"])

_require_apikey = make_apikey_dependency()


@router.get("/sessions")
async def list_sessions(request: Request, bot_id: int = None, user: dict = Depends(_require_apikey)):
    sessions = chat_service.list_sessions(user['id'], bot_id)
    return {"code": 0, "data": sessions}


@router.get("/sessions/{session_id}")
async def get_session(session_id: int, request: Request, user: dict = Depends(_require_apikey)):
    session = chat_service.get_session(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")
    return {"code": 0, "data": session}


@router.post("/sessions")
async def create_session(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    bot_id = body.get('bot_id')
    title = body.get('title', '新对话')
    if not bot_id:
        raise HTTPException(400, "bot_id不能为空")
    session = chat_service.create_session(user['id'], bot_id, title)
    return {"code": 0, "data": session, "message": "会话创建成功"}


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: int, request: Request, user: dict = Depends(_require_apikey)):
    session = chat_service.get_session(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")
    chat_service.delete_session(session_id)
    return {"code": 0, "message": "会话已删除"}


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: int, request: Request, user: dict = Depends(_require_apikey)):
    session = chat_service.get_session(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")
    messages = chat_service.get_messages(session_id)
    return {"code": 0, "data": messages}


@router.post("/chat")
async def qa_chat(request: Request, user: dict = Depends(_require_apikey)):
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

    session = chat_service.get_session_light(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")

    bot = None
    try:
        from services import bot_service
        if session.get('bot_id'):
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


@router.post("/chat/stream")
async def qa_chat_stream(request: Request, user: dict = Depends(_require_apikey)):
    """智能问答流式对话（Hermes Agent）。

    Body: {session_id, question, file_id?, report_id?}
    将当前用户全部年度报告与表单信息项作为 system message 注入 hermes-agent，
    流式帧包括 thinking / tool_start / tool_result / delta / done / error。
    """
    body = await request.json()
    session_id = body.get('session_id')
    question = str(body.get('question') or '').strip()
    file_id = str(body.get('file_id') or '').strip()
    focus_report_id = body.get('report_id') or None
    client_state = body.get('context') or body.get('client_state') or None

    if not session_id:
        raise HTTPException(400, "session_id不能为空")
    if not question and not file_id:
        raise HTTPException(400, "question不能为空")

    session = chat_service.get_session_light(session_id)
    if not session or session['user_id'] != user['id']:
        raise HTTPException(404, "会话不存在")

    from services import bot_service
    bot = bot_service.get_bot(session.get('bot_id')) if session.get('bot_id') else None
    agent_name = (bot or {}).get('agent_name') or ''
    if not agent_name or not hasattr(agent_service, 'get_service'):
        raise HTTPException(400, "当前会话未关联可用的 Hermes 机器人")

    bindings = (session.get('metadata') or {}).get('bindings') or {}
    hermes_session_id = bindings.get('hermes_session_id') or ''

    # 编辑问题 / 重新回答：先删除该条用户消息及其后的全部历史，避免旧问答残留
    replace_from_id = body.get('replace_from_message_id')
    if replace_from_id:
        try:
            chat_service.delete_messages_since(session_id, int(replace_from_id))
        except Exception as exc:  # noqa: BLE001
            logger.warning('截断会话历史失败 session=%s from=%s: %s',
                           session_id, replace_from_id, exc)
        # 历史已被截断，重置 Hermes 会话，避免模型看到已删除的旧问答
        hermes_session_id = ''
        chat_service.save_session_bindings(session_id, {**bindings, 'hermes_session_id': ''})

    # 用户上传文件：解析为文本并拼入问题，保证 hermes 能看到材料内容
    if file_id:
        file_name, file_text = filing_service.file_to_text(file_id)
        if file_text:
            question = (f"用户上传文件《{file_name}》内容：\n{file_text}\n\n"
                        f"用户问题：{question or '请识别文件中的信息并回答'}")

    snapshot = context_sync_service.build_snapshot(
        user, report_id=focus_report_id, client_state=client_state)
    system_prompt = context_sync_service.build_system_prompt(snapshot, mode='qa')

    user_message = chat_service.add_message(session_id, 'user', question, file_id)
    user_message_id = user_message.get('id')

    def _sse(payload: dict) -> str:
        return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

    def gen():
        nonlocal hermes_session_id
        answer_parts = []
        assistant_message_id = None
        try:
            yield _sse({
                'type': 'session',
                'session_id': session_id,
                'user_message_id': user_message_id,
                'hermes_session_id': hermes_session_id,
                'bot_id': session.get('bot_id'),
                'bot_name': (bot or {}).get('name', ''),
            })
            # 上下文加载与系统提示词注入属于内部步骤，不向前端推送展示
            hermes = agent_service.get_service()
            fallback_used = not hermes.model_reachable(agent_name)

            if not fallback_used:
                try:
                    if not hermes_session_id:
                        conv = hermes.create_conversation(
                            agent_name,
                            title=(session.get('title') or '智能问答'),
                            user_id=str(user['id']),
                            role=user.get('role', ''),
                            user_name=(user.get('display_name') or user.get('username') or ''),
                            hermes_source='app',
                        )
                        hermes_session_id = conv['session_id']
                        chat_service.save_session_bindings(
                            session_id, {**bindings, 'hermes_session_id': hermes_session_id})
                        yield _sse({'type': 'session', 'session_id': session_id,
                                    'hermes_session_id': hermes_session_id})

                    for kind, payload in hermes.chat_stream_gen(
                            agent_name, hermes_session_id, question,
                            user_id=str(user['id']),
                            user_role=user.get('role', ''),
                            user_name=(user.get('display_name') or user.get('username') or ''),
                            system_message=system_prompt):
                        if kind == 'thinking':
                            yield _sse({'type': 'thinking', 'content': payload})
                        elif kind == 'text':
                            answer_parts.append(payload or '')
                            yield _sse({'type': 'delta', 'content': payload or ''})
                        elif kind == 'tool_start':
                            yield _sse({'type': 'tool_start', **payload})
                        elif kind == 'tool_result':
                            yield _sse({'type': 'tool_result', **payload})
                        elif kind == 'clarify':
                            yield _sse({'type': 'clarify', **payload})
                except Exception as e:
                    logger.warning('Hermes 问答失败，切换本地规则引擎: %s', e)
                    fallback_used = True
                    answer_parts = []

            if fallback_used:
                # 模型不可达时：先尝试从知识库文件原文作答（保证「市监局接口有哪些」
                # 这类资料类问题仍能读到文件内容），未命中再退回平台规则引擎。
                kb_hit = None
                try:
                    from services import knowledge_base
                    kb_hit = knowledge_base.build_fallback_answer(question)
                except Exception as exc:  # noqa: BLE001
                    logger.warning('知识库兜底检索失败: %s', exc)
                if kb_hit:
                    yield _sse({
                        'type': 'tool_start', 'tool_call_id': 'kb-fallback',
                        'name': 'knowledge_base_search',
                        'arguments': {'question': question},
                    })
                    yield _sse({
                        'type': 'tool_result', 'tool_call_id': 'kb-fallback',
                        'name': 'knowledge_base_search', 'status': 'done',
                        'arguments': {'question': question},
                        'result': {'命中文件': kb_hit['files'], '来源': kb_hit['sources']},
                    })
                    answer = kb_hit['answer']
                else:
                    yield _sse({
                        'type': 'tool_result', 'tool_call_id': 'local-fallback',
                        'name': 'report_business_rules', 'status': 'done',
                        'result': '已基于平台快照（企业画像 / 历年填报 / 当前状态）生成确定性答复',
                    })
                    answer = local_chat_fallback.qa_answer(snapshot, question)
                answer_parts = [answer]
                yield _sse({'type': 'delta', 'content': answer})

            raw_answer = ''.join(answer_parts).strip()
            parsed = context_sync_service.parse_sync_directives(raw_answer)
            applied = context_sync_service.apply_sync_directives(
                user, parsed,
                record_id=(snapshot.get('current') or {}).get('record_id'),
                report_id=focus_report_id,
                fields=(snapshot.get('current') or {}).get('fields') or [],
            )
            answer = parsed['answer']
            metadata = {
                'agent_name': agent_name,
                'hermes_session_id': hermes_session_id,
                'report_id': int(focus_report_id) if focus_report_id else None,
                'context_sync': applied,
                'fallback': fallback_used,
            }
            assistant_message = chat_service.add_message(
                session_id, 'assistant', answer or '（本次未生成文本回答）', '', metadata)
            assistant_message_id = assistant_message.get('id')
            if any(applied.values()):
                yield _sse({
                    'type': 'context_sync',
                    'applied': applied,
                    'snapshot': context_sync_service.build_snapshot(
                        user, report_id=focus_report_id),
                })
            yield _sse({
                'type': 'done',
                'answer': answer,
                'session_id': session_id,
                'user_message_id': user_message_id,
                'assistant_message_id': assistant_message_id,
                'hermes_session_id': hermes_session_id,
                'report_id': metadata['report_id'],
                'context_sync': applied,
                'fallback': fallback_used,
            })
        except Exception as e:
            logger.error("hermes 流式问答失败 agent=%s: %s", agent_name, e)
            error = str(e) or type(e).__name__
            chat_service.add_message(session_id, 'assistant', f'问答失败：{error}', '',
                                     {'agent_name': agent_name, 'error': True})
            yield _sse({'type': 'error', 'error': error})
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        gen(), media_type='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'Connection': 'keep-alive',
                 'X-Accel-Buffering': 'no'},
    )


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
async def upload_file(request: Request, file: UploadFile = File(...), user: dict = Depends(_require_apikey)):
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


# ────────────────────────────────────────────────
# 流程会话（每个流程存储自己的会话列表）
# ────────────────────────────────────────────────

@router.get("/flow/sessions")
async def list_flow_sessions(request: Request, form_record_id: int = None,
                             user: dict = Depends(_require_apikey)):
    """按填报记录列出流程会话"""
    if not form_record_id:
        raise HTTPException(400, "form_record_id 不能为空")
    sessions = chat_service.list_sessions_by_flow(int(user['id']), form_record_id)
    return {"code": 0, "data": sessions}


@router.post("/flow/sessions")
async def create_flow_session(request: Request, user: dict = Depends(_require_apikey)):
    """创建流程会话 {form_record_id, title?}"""
    body = await request.json()
    form_record_id = body.get('form_record_id')
    if not form_record_id:
        raise HTTPException(400, "form_record_id 不能为空")
    title = body.get('title') or '新对话'
    # 用户隔离：表单记录必须属于当前登录用户，禁止为他人记录创建会话
    from services import form_service as _form_service
    rec = _form_service.get_record(int(form_record_id))
    if not rec or ((user.get('role') or '').strip().lower() != 'admin'
                   and int(rec.get('user_id') or 0) != int(user['id'])):
        raise HTTPException(404, "填报记录不存在或无权限")
    session = chat_service.create_session(
        int(user['id']), bot_id=None, title=title, form_record_id=int(form_record_id))
    return {"code": 0, "data": session, "message": "会话创建成功"}


@router.get("/flow/sessions/{session_id}/messages")
async def get_flow_session_messages(session_id: int, request: Request,
                                    user: dict = Depends(_require_apikey)):
    """获取流程会话消息"""
    session = chat_service.get_session_light(session_id)
    if not session or session['user_id'] != int(user['id']):
        raise HTTPException(404, "会话不存在")
    messages = chat_service.get_messages(session_id)
    return {"code": 0, "data": messages}


@router.delete("/flow/sessions/{session_id}")
async def delete_flow_session(session_id: int, request: Request,
                              user: dict = Depends(_require_apikey)):
    """删除流程会话"""
    session = chat_service.get_session_light(session_id)
    if not session or session['user_id'] != int(user['id']):
        raise HTTPException(404, "会话不存在")
    chat_service.delete_session(session_id)
    return {"code": 0, "message": "会话已删除"}
