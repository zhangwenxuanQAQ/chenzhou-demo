"""
API routes - Smart QA (智能问答)
"""
import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from fastapi.responses import FileResponse, StreamingResponse

from services import chat_service
from services import filing_service
from services import agent_service
from services import context_sync_service
from services import local_chat_fallback
from services.auth import make_apikey_dependency

logger = logging.getLogger('cwai-platform.qa')

router = APIRouter(prefix="/api/qa", tags=["QA"])

_require_apikey = make_apikey_dependency()

# 演示人工客服：名称由服务端统一下发并写入消息元数据，前端不再各自硬编码
HUMAN_SERVICE = {'name': '李晓红', 'staff_id': '9527'}


def _file_metadata(file_id: str) -> dict:
    """用户消息落库时保存文件标识与原始文件名，历史记录不依赖 sidecar 也能展示。"""
    if not file_id:
        return {}
    info = filing_service.describe_uploaded_file(file_id)
    return {
        'file_id': file_id,
        'file_name': info['display_name'],
        'file_size': info['size'],
        'file_exists': info['exists'],
    }


def _attach_file_info(messages: list) -> list:
    """给历史消息补齐附件展示信息（文件名 / 大小 / 是否仍可下载）。"""
    for m in messages:
        fid = m.get('file_id') or ''
        meta = m.get('metadata') or {}
        if not fid:
            m['file'] = None
            continue
        info = filing_service.describe_uploaded_file(fid)
        m['file'] = {
            'file_id': fid,
            'name': meta.get('file_name') or info['display_name'],
            'size': meta.get('file_size') or info['size'],
            'exists': info['exists'],
            'note': '' if info['exists'] else info['note'],
        }
    return messages


def _owned_session_id(session_id, user) -> int:
    """校验会话归属，避免跨用户读写人工消息。"""
    try:
        sid = int(session_id)
    except (TypeError, ValueError):
        raise HTTPException(404, "会话不存在")
    session = chat_service.get_session_light(sid)
    if not session or session.get('user_id') != user['id']:
        raise HTTPException(404, "会话不存在")
    return sid


def _compose_qa_message(question: str, file_id: str) -> tuple:
    """把「用户文字问题 + 上传文件」拆成落库文本与发给模型的完整上下文。

    返回 ``(display_question, model_question, file_info)``：
    - display_question 只含用户原始问题（不含文件正文），用于落库与前端展示；
    - model_question 含服务端提取的文件正文，供 Hermes 与本地兜底使用；
    - 纯文件或文件无法解析时也保证 model_question 非空，避免「消息内容不能为空」。
    """
    q = str(question or '').strip()
    info = filing_service.resolve_uploaded_file(file_id) if file_id else None
    name = (info or {}).get('display_name') or '上传文件'

    if q:
        display_question = q
    elif info:
        display_question = f'请识别上传文件《{name}》并回答'
    else:
        display_question = ''

    if not info:
        return display_question, q, None

    if info.get('text'):
        model_question = (
            f"【用户上传的文件】《{name}》\n"
            "以下是服务端从该文件提取的正文，请据此回答用户问题：\n"
            "----- 文件正文开始 -----\n"
            f"{info['text']}\n"
            "----- 文件正文结束 -----\n\n"
            f"【用户问题】{q or '请阅读上述文件内容，概括要点，并结合年报填报业务给出回答。'}"
        )
    else:
        model_question = (
            f"【用户上传的文件】《{name}》\n"
            f"【文件解析状态】{info.get('note') or '未提取到正文'}\n\n"
            f"【用户问题】{q or '请说明该文件暂时无法解析的原因，并告知用户可改传 PDF / Word / Excel / TXT 等可解析格式。'}"
        )
    return display_question, model_question, info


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
    messages = _attach_file_info(chat_service.get_messages(session_id))
    return {"code": 0, "data": messages}


@router.post("/human/event")
async def human_event(request: Request, user: dict = Depends(_require_apikey)):
    """转人工 / 结束人工：仅校验会话归属并下发客服信息。

    转接提示不属于聊天记录，不写入会话消息；人工状态由前端按当前会话维护，
    切换会话即退出人工模式，切回时不会自动恢复。
    """
    body = await request.json()
    _owned_session_id(body.get('session_id'), user)
    event = body.get('event')
    if event not in ('transfer', 'end'):
        raise HTTPException(400, "event 只能是 transfer 或 end")
    return {"code": 0, "data": {"service": HUMAN_SERVICE}}


@router.post("/human/chat")
async def human_chat(request: Request, user: dict = Depends(_require_apikey)):
    """人工模式问答落库：用户问题 + 人工回复写入当前会话。

    人工回复文案由前端演示客服生成后提交，服务端统一写入 service_type 与客服名称；
    编辑重答时传 replace_from_message_id，服务端截断该消息及其后记录再写入。
    """
    body = await request.json()
    sid = _owned_session_id(body.get('session_id'), user)
    question = str(body.get('question') or '').strip()
    answer = str(body.get('answer') or '').strip()
    file_id = str(body.get('file_id') or '')
    if not question and not file_id:
        raise HTTPException(400, "question不能为空")
    if not answer:
        raise HTTPException(400, "answer不能为空")
    replace_from = body.get('replace_from_message_id')
    if replace_from:
        try:
            chat_service.delete_messages_since(sid, int(replace_from))
        except (TypeError, ValueError):
            pass
    user_meta = {'service_type': 'human'}
    user_meta.update(_file_metadata(file_id))
    user_msg = chat_service.add_message(sid, 'user', question, file_id, user_meta)
    assistant_msg = chat_service.add_message(sid, 'assistant', answer, '', {
        'service_type': 'human',
        'service_name': HUMAN_SERVICE['name'],
        'staff_id': HUMAN_SERVICE['staff_id'],
    })
    return {"code": 0, "data": {
        "user_message": user_msg,
        "assistant_message": assistant_msg,
        "service": HUMAN_SERVICE,
    }}


@router.post("/chat")
async def qa_chat(request: Request, user: dict = Depends(_require_apikey)):
    """
    QA chat (smart QA with multimodal support).
    Body: {session_id, question, file_id?}
    """
    body = await request.json()
    session_id = body.get('session_id')
    question = str(body.get('question') or '').strip()
    file_id = str(body.get('file_id') or '').strip()
    display_question, model_question, file_info = _compose_qa_message(question, file_id)

    if not session_id:
        raise HTTPException(400, "session_id不能为空")
    if not question and not file_id:
        raise HTTPException(400, "question 或 file_id 不能同时为空")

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
        answer = _mock_answer(display_question, file_info)
        metadata = {}
        if '人工' in display_question or '转人工' in display_question:
            answer = "好的，正在为你转接人工客服...\n\n当前人工客服在线，预计1分30秒后为你接入。你也可以先描述你的问题，人工客服会优先处理。"
            metadata['service_type'] = 'human'
            metadata['service_name'] = HUMAN_SERVICE['name']
            metadata['staff_id'] = HUMAN_SERVICE['staff_id']
        chat_service.add_message(session_id, 'user', display_question, file_id,
                                 _file_metadata(file_id))
        chat_service.add_message(session_id, 'assistant', answer, '', metadata)
        return {"code": 0, "data": {"answer": answer, "service_type": metadata.get('service_type', 'ai')}}

    # 先写用户消息（只落库原始问题与文件信息，文件正文不写入聊天记录）
    chat_service.add_message(session_id, 'user', display_question, file_id,
                             _file_metadata(file_id))

    # 当前登录用户信息 + 平台数据快照以 system message 注入
    snapshot = context_sync_service.build_snapshot(user)
    system_prompt = context_sync_service.build_system_prompt(snapshot, mode='qa')

    try:
        hermes = agent_service.get_service()
        # 首次提问时创建 hermes 会话
        if not hermes_session_id:
            conv = hermes.create_conversation(agent_name)
            hermes_session_id = conv['session_id']
            chat_service.save_session_bindings(session_id, {'hermes_session_id': hermes_session_id})
        file_id_for_hermes = file_id or ''
        answer, metadata = hermes.chat_single_turn(
            agent_name, hermes_session_id, model_question,
            file_id=file_id_for_hermes,
            user_id=str(user['id']),
            save_console=False,
            persist_history=True, save_source='open_http',
            hermes_source='app',
            user_role=user.get('role') or '',
            user_name=user.get('display_name') or user.get('username') or '',
            system_message=system_prompt,
        )
        metadata['agent_name'] = agent_name
    except Exception as e:
        logger.error("hermes 智能体对话失败 agent=%s: %s", agent_name, e)
        answer = f"智能体调用失败：{e}"
        metadata = {'agent_name': agent_name}

    # 人工客服关键词 → 走人工服务（前置）
    if '人工' in display_question or '转人工' in display_question:
        answer = "好的，正在为你转接人工客服...\n\n当前人工客服在线，预计1分30秒后为你接入。你也可以先描述你的问题，人工客服会优先处理。"
        metadata['service_type'] = 'human'
        metadata['service_name'] = HUMAN_SERVICE['name']
        metadata['staff_id'] = HUMAN_SERVICE['staff_id']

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
    将当前登录用户身份、全部年度报告、表单信息项以及用户上传文件正文
    作为上下文注入 hermes-agent；流式帧包括
    thinking / tool_start / tool_result / delta / done / error。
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
        raise HTTPException(400, "question 或 file_id 不能同时为空")

    # 用户问题 + 上传文件：拆成「落库展示文本」与「含文件正文的模型输入」，
    # 避免把整份文件正文写进聊天记录，也保证纯文件提问不会因空消息失败。
    display_question, model_question, file_info = _compose_qa_message(question, file_id)
    if not display_question:
        raise HTTPException(400, "question 不能为空")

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

    snapshot = context_sync_service.build_snapshot(
        user, report_id=focus_report_id, client_state=client_state)
    system_prompt = context_sync_service.build_system_prompt(snapshot, mode='qa')

    user_message = chat_service.add_message(session_id, 'user', display_question, file_id,
                                            _file_metadata(file_id))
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
                            agent_name, hermes_session_id, model_question,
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
                    # 用含文件正文的完整输入检索，保证上传材料也能命中知识库
                    kb_hit = knowledge_base.build_fallback_answer(model_question)
                except Exception as exc:  # noqa: BLE001
                    logger.warning('知识库兜底检索失败: %s', exc)
                if kb_hit:
                    yield _sse({
                        'type': 'tool_start', 'tool_call_id': 'kb-fallback',
                        'name': 'knowledge_base_search',
                        'arguments': {'question': display_question},
                    })
                    yield _sse({
                        'type': 'tool_result', 'tool_call_id': 'kb-fallback',
                        'name': 'knowledge_base_search', 'status': 'done',
                        'arguments': {'question': display_question},
                        'result': {'命中文件': kb_hit['files'], '来源': kb_hit['sources']},
                    })
                    answer = kb_hit['answer']
                else:
                    yield _sse({
                        'type': 'tool_result', 'tool_call_id': 'local-fallback',
                        'name': 'report_business_rules', 'status': 'done',
                        'result': '已基于平台快照（企业画像 / 历年填报 / 当前状态）生成确定性答复',
                    })
                    # 规则引擎只看用户原始问题，避免从文件正文里误提取同步指令
                    answer = local_chat_fallback.qa_answer(snapshot, display_question)

                # 纯文件上传（无文字问题）时，兜底也要把识别到的材料内容回给用户
                if file_info and file_info.get('parsed') and not question:
                    excerpt = file_info['text'][:800]
                    answer = (f"已读取你上传的《{file_info['display_name']}》，"
                              f"共识别正文 {len(file_info['text'])} 字，内容摘录：\n\n"
                              f"{excerpt}\n\n" + answer)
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


def _mock_answer(question: str, file_info: dict = None) -> str:
    """未关联智能体时的兜底回答：优先展示已解析的文件内容。"""
    info = file_info or {}
    if info.get('text'):
        excerpt = info['text'][:1200]
        return (f"已读取你上传的《{info.get('display_name') or '文件'}》，"
                f"识别正文 {len(info['text'])} 字，内容摘录：\n\n{excerpt}\n\n"
                f"针对你的问题「{question}」：当前会话未关联可用的 Hermes 智能体，"
                "暂时只能展示文件内容。如需基于材料做分析，请在后台为机器人关联智能体后重试。")
    if info.get('file_id'):
        return (f"你上传的《{info.get('display_name') or '文件'}》暂时无法解析："
                f"{info.get('note') or '未提取到文本'}。"
                "请改传 PDF / Word / Excel / TXT 等可解析格式后重试。")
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
    """上传智能问答材料文件。

    - 原始文件名写入 sidecar 元数据，后续解析时用于回显（磁盘上是 uuid 名）；
    - 限制 20MB，避免超大文件撑爆提示词；
    - 返回相对 PROJECT_ROOT 的 file_id，供 /chat 与 /chat/stream 引用。
    """
    import os
    import uuid
    import database
    from datetime import datetime

    data_dir = database.DATA_DIR
    os.makedirs(data_dir, exist_ok=True)
    ext = os.path.splitext(file.filename or 'file.txt')[1]
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(data_dir, filename)
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(400, "上传文件不能超过 20MB")
    with open(filepath, 'wb') as f:
        f.write(content)

    try:
        with open(filing_service.upload_meta_path(filepath), 'w', encoding='utf-8') as mf:
            json.dump({
                'filename': file.filename or '',
                'uploaded_by': user.get('id'),
                'uploaded_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }, mf, ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001
        logger.warning('写入上传文件元数据失败: %s', exc)

    rel_path = os.path.relpath(filepath, database.PROJECT_ROOT)
    return {"code": 0,
            "data": {"file_id": rel_path, "filename": file.filename,
                     "display_name": file.filename},
            "message": "文件上传成功"}


@router.get("/file")
async def download_qa_file(file_id: str, request: Request, user: dict = Depends(_require_apikey)):
    """下载聊天消息中保存的上传附件：仅允许数据目录内、且属于当前登录用户的文件。"""
    info = filing_service.describe_uploaded_file(file_id)
    if not info['exists'] or not info['path']:
        raise HTTPException(404, info.get('note') or '附件不存在')
    owner = info.get('uploaded_by')
    if owner not in (None, '', user['id'], str(user['id'])):
        raise HTTPException(404, '附件不存在')
    return FileResponse(info['path'], filename=info['display_name'])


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
    messages = _attach_file_info(chat_service.get_messages(session_id))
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
