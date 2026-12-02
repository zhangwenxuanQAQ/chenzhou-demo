"""
API routes - Smart Filling (智能填报：表单选择 / 进度 / 流式对话)
"""
import json
import os
import re
import uuid
import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from fastapi.responses import StreamingResponse

import database
from llm_model.factory import LLMFactory
from services import form_service
from services import user_service
from services import filing_service
from services import chat_service
from services import model_service
from services import filing_flow_service
from services import bot_service
from services import agent_service
from services import context_sync_service
from services import local_chat_fallback
from services.auth import make_apikey_dependency

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/filling", tags=["Filling"])

_require_apikey = make_apikey_dependency()


def _assert_record_owner(record: dict, user: dict):
    """历史填报数据用户隔离：非管理员只能读写本人名下的填报记录。

    报告列表 / 历史填报列表 / 智能填报流程已在 SQL 层按 user_id 过滤，
    但 /record/{id}、/chat/stream 等单条接口此前仅按主键查询，
    知道他人 record_id 即可越权读取或改写，这里统一补齐归属校验。
    """
    role = (user.get('role') or '').strip().lower()
    if role == 'admin':
        return
    try:
        owner = int(record.get('user_id'))
    except (TypeError, ValueError):
        owner = -1
    if owner != int(user.get('id') or 0):
        raise HTTPException(404, "填报记录不存在或无权限")


def _sse(payload: dict) -> str:
    """构造一条 SSE 数据帧。"""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


_JSON_ESC = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', '"': '"', '\\': '\\', '/': '/'}
_ANSWER_KEY = re.compile(r'"answer"\s*:\s*"')


def _answer_prefix(raw: str) -> str:
    """从模型 JSON 流里抽出 answer 字段目前已到位的文本（已反转义）。

    填报助手要求模型返回 {"answer": ..., "field_fills": ...}，直接把原始 chunk
    透给前端会让气泡里出现大段 JSON。这里只取 answer 的文本前缀，边生成边推。
    模型若直接输出纯文本，则原样返回，保证两种输出都能正常显示。
    """
    if not raw:
        return ''
    head = raw.lstrip()
    if not head.startswith('{'):
        return raw if not head.startswith('"') else ''
    m = _ANSWER_KEY.search(raw)
    if not m:
        return ''
    buf = raw[m.end():]
    out, i, n = [], 0, len(buf)
    while i < n:
        ch = buf[i]
        if ch == '\\':
            if i + 1 >= n:
                break  # 转义序列还没收全，等下一帧
            nxt = buf[i + 1]
            if nxt == 'u':
                if i + 6 > n:
                    break
                try:
                    out.append(chr(int(buf[i + 2:i + 6], 16)))
                except ValueError:
                    pass
                i += 6
                continue
            out.append(_JSON_ESC.get(nxt, nxt))
            i += 2
            continue
        if ch == '"':
            break  # answer 已结束
        out.append(ch)
        i += 1
    return ''.join(out)


def _resolve_filling_agent(body: dict, session: dict = None):
    """确定智能填报使用的 Hermes profile。

    优先级：请求 bot_id → 会话绑定机器人 → 已发布机器人 → default。
    """
    bot = None
    bot_id = body.get('bot_id') or (session or {}).get('bot_id')
    if bot_id:
        bot = bot_service.get_bot(int(bot_id))
    if not bot:
        published = bot_service.list_bots(only_published=True)
        bot = next((b for b in published if b.get('agent_name')), None)
    if bot and bot.get('agent_name'):
        return bot['agent_name'], bot
    hermes = agent_service.get_service()
    if hermes.agent_exists(agent_service.DEFAULT_AGENT_NAME):
        return agent_service.DEFAULT_AGENT_NAME, None
    raise HTTPException(400, "未找到可用的 Hermes 智能体，请先配置机器人或默认智能体")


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


def _default_text_model_override() -> dict:
    """每次对话实时读取「模型库中默认的文本模型」并转成 Hermes 运行时凭据。

    这样在模型库里修改模型（改名 / 换 base_url / 换 key / 换默认）后，
    下一次对话立即生效，不再依赖 hermes_data/config.yaml 的静态快照；
    同时避免 config.yaml 被改坏后一直走本地兜底答复。
    """
    try:
        row = model_service.get_default_text_model()
    except Exception as e:
        logger.warning('读取默认文本模型失败，回退智能体配置: %s', e)
        return {}
    if not row:
        return {}
    cfg = model_service._build_model_config(row)
    model = str(cfg.get('name') or '').strip()
    api_key = str(cfg.get('api_key') or '').strip()
    url = str(cfg.get('endpoint') or '').strip()
    if not (model and api_key and url):
        logger.warning('默认文本模型 %s 配置不完整，回退智能体配置', row.get('id'))
        return {}
    # 脱敏占位符不能作为真实密钥传入（防止模型库里被写成 sk-xxx***）
    if '***' in api_key:
        logger.warning('默认文本模型 %s 的 api_key 为脱敏占位符，回退智能体配置', row.get('id'))
        return {}
    return {
        'model': model,
        'api_key': api_key,
        'url': url,
        'id': row.get('id'),
        'display_name': row.get('display_name') or row.get('name') or model,
    }


def _sync_report_flow(record_id: int, data: dict,
                      progress: int = None, status: str = None):
    """门户端年度报告：保存历史填报数据时，同步其对应的「智能填报」流程。

    报告（annual_reports）通过 flow_id 关联 filling_flows；这样在管理端
    智能填报列表里也能看到门户端报告的表单数据、进度与状态。
    """
    try:
        conn = database.get_connection()
        rows = conn.execute(
            "SELECT flow_id FROM annual_reports WHERE record_id=?", (record_id,)
        ).fetchall()
        targets = [r['flow_id'] for r in rows if r['flow_id']]
        if not targets:
            return
        sets = ["data_json = ?", "updated_at = ?"]
        vals = [json.dumps(data or {}, ensure_ascii=False),
                datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
        if progress is not None:
            sets.append("progress = ?")
            vals.append(int(progress))
        if status:
            sets.append("status = ?")
            vals.append(status)
        with database.write_lock():
            with conn:
                for fid in targets:
                    conn.execute(
                        f"UPDATE filling_flows SET {', '.join(sets)} WHERE id=?",
                        (*vals, fid),
                    )
    except Exception as e:  # noqa: BLE001
        logger.warning("同步智能填报流程失败 record=%s: %s", record_id, e)


def _save_filling_data(record_id: int, data: dict,
                       progress: int = None, status: str = None):
    """保存填报数据（历史填报 form_records + 智能填报 filling_flows 同步）。

    进度统一由前端计算后传入，后端不再重复计算；未传入时保持库中已有进度。
    """
    if status is None and progress is not None and progress >= 100:
        status = 'pending'
    rec = form_service.save_record_data(record_id, data, progress, status)
    _sync_report_flow(record_id, data, progress, status)
    return rec


def _filter_fills(field_fills: list, fields: list) -> list:
    """按表单字段白名单过滤 field_fills，仅保留 code 属于当前表单且 value 非空的项。

    前端展示与回填应以此过滤后的列表为准，避免出现不在表单内的编码（如
    模型从历史填报数据中误取的其它模板 code）。
    """
    valid_codes = {f.get('code') for f in (fields or []) if f.get('code')}
    out = []
    seen = set()
    for f in field_fills or []:
        if not isinstance(f, dict):
            continue
        code = (f.get('code') or '').strip()
        value = f.get('value')
        if not code or code not in valid_codes:
            continue
        if value is None or value == '':
            continue
        if code in seen:
            continue
        seen.add(code)
        item = {
            'code': code,
            'value': value,
            'field_name': f.get('field_name') or '',
        }
        for key in ('source_label', 'source'):
            if f.get(key):
                item[key] = f[key]
        out.append(item)
    return out


def _apply_fills(record: dict, field_fills: list, fields: list) -> dict:
    """把对话提取的字段值合并进记录数据并保存（进度由前端计算后回写）。"""
    data = filing_service.get_existing_data(record)
    for f in _filter_fills(field_fills, fields):
        data[f['code']] = f['value']
    return _save_filling_data(record['id'], data)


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
    _assert_record_owner(record, user)
    return {"code": 0, "data": record}


@router.put("/record/{record_id}")
async def save_record(record_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """保存填报数据；进度由前端计算后传入。"""
    body = await request.json()
    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    _assert_record_owner(record, user)
    data = body.get('data') or {}
    progress = body.get('progress')
    status = body.get('status')
    rec = _save_filling_data(record_id, data,
                             progress if isinstance(progress, int) else None,
                             status or None)
    return {"code": 0, "data": rec, "message": f"填报进度已保存，当前进度 {rec.get('progress', 0)}%"}


@router.get("/record/{record_id}/fields")
async def get_record_fields(record_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """获取记录的表单字段、版本与渲染 html（前端 iframe srcDoc 用）。"""
    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    _assert_record_owner(record, user)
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
    智能填报流式对话（SSE，基于 Hermes Agent）。
    Body: {record_id, question, session_id?, file_id?, flow_id?, bot_id?, context?}
    帧：
      data: {"type":"session","session_id":N}
      data: {"type":"delta","content":"增量文本","record_id":N}
      data: {"type":"context_sync","applied":{…},"snapshot":{…}}
      data: {"type":"done","answer":"完整回答","field_fills":[…],"progress":N,"record_id":N}
      data: {"type":"error","error":"错误信息"}
      data: [DONE]
    """
    body = await request.json()
    record_id = body.get('record_id')
    question = (body.get('question') or '').strip()
    file_id = body.get('file_id') or ''
    session_id = body.get('session_id')
    flow_id = body.get('flow_id') or None
    client_state = body.get('context') or body.get('client_state') or None

    if not question:
        raise HTTPException(400, "question 不能为空")

    record = form_service.get_record(record_id)
    if not record:
        raise HTTPException(404, "填报记录不存在")
    _assert_record_owner(record, user)

    fields, _v, steps, current_idx = filing_service.build_form_context(record)
    data = filing_service.get_existing_data(record)
    current_step = steps[current_idx].get('name', '') if 0 <= current_idx < len(steps) else ''

    # 流程关联
    flow = None
    if flow_id:
        flow = filing_flow_service.get_flow(int(flow_id))
        # 用户隔离：传入他人的 flow_id 不能借用其聊天会话与填报数据
        if flow and (user.get('role') or '').strip().lower() != 'admin' \
                and flow.get('created_by') != _user_id_of(user):
            raise HTTPException(403, "无权使用该填报流程")
        if flow and flow.get('chat_session_id'):
            session = chat_service.get_session(flow['chat_session_id'])
        else:
            session = None
    else:
        session = None

    # 会话：沿用 session_id，否则惰性创建
    if not session:
        if flow and flow.get('chat_session_id'):
            session = chat_service.get_session(flow['chat_session_id'])
        if not session:
            sessions = chat_service.list_sessions(user['id'])
            session = next((s for s in sessions if s.get('form_record_id') == record['id']), None)
        if not session:
            try:
                # 若流程关联 chat_session 优先用
                if flow_id:
                    sid = filing_flow_service.create_flow_chat_session(
                        int(flow_id), user['id'], flow.get('name') if flow else '智能填报')
                    session = chat_service.get_session(sid) if sid else None
                if not session:
                    session = chat_service.create_session(user['id'], 1, '填报助手对话', form_record_id=record['id'])
            except Exception as e:
                logger.warning("创建填报会话失败: %s", e)
                session = None

    # 文件解析
    file_name, file_text = filing_service.file_to_text(file_id) if file_id else ('', '')
    agent_name, bot = _resolve_filling_agent(body, session)
    hermes = agent_service.get_service()
    bindings = ((session or {}).get('metadata') or {}).get('bindings') or {}
    hermes_session_id = bindings.get('hermes_session_id') or ''

    snapshot = context_sync_service.build_snapshot(
        user, record_id=record['id'], flow_id=flow_id, client_state=client_state)
    # 未发布版本的模板也要能聊天回填：用快照字段作为当前有效字段集
    snapshot_fields = (snapshot.get('current') or {}).get('fields') or []
    if snapshot_fields:
        fields = snapshot_fields
    current_step_fields = [
        f for f in fields
        if (f.get('field_type') or f.get('type') or '') != 'step'
    ]
    try:
        tools_payload = filing_service.build_fill_tools_payload(user, record.get('template_id') or 0)
    except Exception as e:
        logger.warning("组装工具数据失败: %s", e)
        tools_payload = {'user_profile': {}, 'history': []}
    form_prompt = filing_service.build_filling_user_prompt(
        question, [], file_name, file_text,
        current_step_fields, data,
        step_name=current_step, steps=steps, current_idx=current_idx,
        tools_payload=tools_payload,
    )
    system_prompt = form_prompt + "\n\n" + context_sync_service.build_system_prompt(snapshot, mode='filling')

    user_message = question or '请识别上传文件并推荐当前报告的填报值'
    if file_text:
        user_message = (f"用户上传文件《{file_name}》内容：\n{file_text}\n\n"
                        f"用户问题：{user_message}")

    # 每次对话都实时取模型库中的默认文本模型，确保模型库改动立即生效
    model_override = _default_text_model_override()
    if model_override:
        logger.info('智能填报使用模型库默认文本模型: %s (%s)',
                    model_override['display_name'], model_override['model'])

    def gen():
        nonlocal hermes_session_id
        yield _sse({"type": "session", "session_id": session['id'] if session else 0,
                    "agent_name": agent_name, "hermes_session_id": hermes_session_id})

        if session:
            try:
                chat_service.add_message(session['id'], 'user', question, file_id=file_id)
            except Exception as e:
                logger.warning("记录用户消息失败: %s", e)

        raw_parts = []
        pushed_len = 0  # 已经推给前端的 answer 字符数（用于增量下发）
        fallback_used = not hermes.model_reachable(agent_name, model_override=model_override or None)
        try:
            if not fallback_used:
                if not hermes_session_id:
                    conv = hermes.create_conversation(
                        agent_name,
                        title=(session or {}).get('title') or '填报助手对话',
                        user_id=str(user['id']),
                        role=user.get('role', ''),
                        user_name=(user.get('display_name') or user.get('username') or ''),
                        form_record_id=record['id'],
                        hermes_source='app',
                    )
                    hermes_session_id = conv['session_id']
                    if session:
                        chat_service.save_session_bindings(
                            session['id'], {**bindings, 'hermes_session_id': hermes_session_id})
                    yield _sse({"type": "session", "session_id": session['id'] if session else 0,
                                "hermes_session_id": hermes_session_id})

                try:
                    for kind, payload in hermes.chat_stream_gen(
                            agent_name, hermes_session_id, user_message,
                            user_id=str(user['id']),
                            user_role=user.get('role', ''),
                            user_name=(user.get('display_name') or user.get('username') or ''),
                            system_message=system_prompt,
                            model_override=model_override or None):
                        if kind == 'thinking':
                            yield _sse({"type": "reasoning", "content": payload})
                        elif kind == 'text':
                            raw_parts.append(payload or '')
                            view = _answer_prefix(''.join(raw_parts))
                            if len(view) > pushed_len:
                                yield _sse({"type": "delta", "content": view[pushed_len:],
                                            "record_id": record['id']})
                                pushed_len = len(view)
                        elif kind in ('tool_start', 'tool_result', 'clarify'):
                            yield _sse({"type": kind, **payload})
                except Exception as e:
                    logger.warning('Hermes 填报失败，切换本地规则引擎: %s', e)
                    fallback_used = True
                    raw_parts = []
                    pushed_len = 0
            else:
                raw_parts = []

            if fallback_used:
                yield _sse({"type": "tool_result", "tool_call_id": "local-fallback",
                            "name": "本地填报规则引擎", "status": "done",
                            "result": "已基于当前表单快照（字段值 / 必填项 / 校验规则）生成确定性答复"})
                answer_text = local_chat_fallback.filling_answer(snapshot, user_message)
                raw_parts = [answer_text]
                if len(answer_text) > pushed_len:
                    yield _sse({"type": "delta", "content": answer_text[pushed_len:],
                                "record_id": record['id']})
                    pushed_len = len(answer_text)

            raw = ''.join(raw_parts).strip()
            parsed_sync = context_sync_service.parse_sync_directives(raw)
            parsed = filing_service.parse_filling_response(parsed_sync['answer'])
            # 兜底：模型没给出可读答复时，至少在气泡里留下明确结论，避免前端空白
            if not (parsed.get('answer') or '').strip():
                parsed['answer'] = (_answer_prefix(raw).strip() or raw.strip()
                                    or '已根据当前表单快照给出处理建议，可继续追问具体字段。')
            combines = list(parsed.get('field_fills') or [])
            combines.extend(parsed_sync.get('field_fills') or [])
            # 模型漏写来源时，按接口建议表补齐，保证推荐值可追溯
            try:
                from api.routes_integration import build_suggestions
                sug_by_code = {s.get('code'): s for s in build_suggestions(user) if s.get('code')}
                for _f in combines:
                    if isinstance(_f, dict) and not (_f.get('source_label') or _f.get('source')):
                        _s = sug_by_code.get(_f.get('code'))
                        if _s:
                            _f['source_label'] = _s.get('source_label') or _s.get('source')
            except Exception:
                pass
            parsed_sync['field_fills'] = combines
            applied = context_sync_service.apply_sync_directives(
                user, parsed_sync, record_id=record['id'],
                flow_id=int(flow_id) if flow_id else None, fields=fields)
            valid_field_fills = _filter_fills(combines, fields)
            final_record = form_service.get_record(record['id']) or record
            if session:
                chat_service.add_message(session['id'], 'assistant', parsed['answer'], '', {
                    'agent_name': agent_name,
                    'hermes_session_id': hermes_session_id,
                    'field_fills': valid_field_fills,
                    'field_options': parsed.get('field_options', []),
                    'next_step': parsed.get('next_step', ''),
                    'follow_up_options': parsed.get('follow_up_options', []),
                    'progress': (final_record or {}).get('progress', 0),
                    'flow_id': int(flow_id) if flow_id else None,
                    'context_sync': applied,
                    'fallback': fallback_used,
                })
            if any(applied.values()):
                yield _sse({
                    "type": "context_sync",
                    "applied": applied,
                    "snapshot": context_sync_service.build_snapshot(
                        user, record_id=record['id'], flow_id=flow_id),
                })
        except Exception as e:
            logger.exception("Hermes 智能填报失败: %s", e)
            yield _sse({"type": "error", "error": str(e) or type(e).__name__})
            return

        yield _sse({
            "type": "done",
            "answer": parsed['answer'],
            "follow_up_options": parsed.get('follow_up_options', []),
            "field_fills": valid_field_fills,
            "field_options": parsed.get('field_options', []),
            "next_step": parsed.get('next_step', ''),
            "progress": (final_record or {}).get('progress', 0),
            "record_id": record['id'],
            "agent_name": agent_name,
            "hermes_session_id": hermes_session_id,
            "context_sync": applied,
            "fallback": fallback_used,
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


# ────────────────────────────────────────────────
# 填报流程 (Filling Flow)
# ────────────────────────────────────────────────

def _user_id_of(user: dict) -> int:
    try:
        return int(user['id'])
    except Exception:
        return int(user.get('user_id') or user.get('uid') or 0) or 0


def _is_admin(user: dict) -> bool:
    u = user_service.get_user(_user_id_of(user))
    return (u or {}).get('role', '') == 'admin'


@router.get("/flows")
async def list_flows(request: Request,
                     name: str = '',
                     status: str = '',
                     user: dict = Depends(_require_apikey)):
    """填报流程列表（带 表单名/版本号/进度/填写状态/创建人）

    管理端 admin 可查看所有用户的填报流程；普通用户只看自己的。
    """
    from services import user_service
    flows = filing_flow_service.list_flows(
        _user_id_of(user),
        name=(name or '').strip() or None,
        status=(status or '').strip() or None,
        include_all=_is_admin(user),
    )
    for f in flows:
        try:
            u = user_service.get_user(f['created_by'])
            f['created_by_name'] = (u or {}).get('display_name') or (u or {}).get('username') or str(f['created_by'])
        except Exception:
            f['created_by_name'] = str(f['created_by'])
        # 进度以前端计算并保存的流程进度为准（只查不建，避免产生空的历史填报记录）
        try:
            rec = form_service.peek_filling_record(f['created_by'], int(f['form_id']))
            if rec:
                f['form_record_id'] = rec['id']
        except Exception:
            pass
    return {"code": 0, "data": flows}


@router.post("/flows")
async def create_flow(request: Request, user: dict = Depends(_require_apikey)):
    """创建填报流程 {name, description, form_id, form_version, form_version_id, form_name, model_id?}"""
    body = await request.json()
    name = (body.get('name') or '').strip()
    form_id = body.get('form_id')
    if not name or not form_id:
        raise HTTPException(400, "name 和 form_id 不能为空")
    uid = _user_id_of(user)
    # 取表单信息快照
    tpl = form_service.get_template(int(form_id))
    version = (body.get('form_version') or '').strip()
    version_id = body.get('form_version_id')
    if not tpl:
        raise HTTPException(404, f"表单 {form_id} 不存在")
    # 用 version_id 反查 versions 表
    if version_id:
        try:
            v = form_service.get_version(int(version_id))
            if v:
                version = v.get('version') or version
                form_name = v.get('form_name') or v.get('template_name') or tpl.get('name') or ''
            else:
                form_name = tpl.get('name', '')
        except Exception:
            form_name = tpl.get('name', '')
    else:
        form_name = tpl.get('name', '')
    flow = filing_flow_service.create_flow({
        'name': name,
        'description': body.get('description', ''),
        'form_id': int(form_id),
        'form_version': version,
        'form_version_id': version_id,
        'form_name': (body.get('form_name') or '').strip() or form_name,
        'model_id': body.get('model_id'),
        'user_id': uid,
    })
    # 关联 form_record
    try:
        rec = form_service.get_filling_record(uid, int(form_id))
        flow.update({'form_record_id': rec.get('id'),
                     'data': filing_service.get_existing_data(rec) or {}})
    except Exception:
        pass
    return {"code": 0, "data": flow}


@router.delete("/flows")
async def delete_flows(request: Request, user: dict = Depends(_require_apikey)):
    d = await request.json()
    ids = d.get('ids') or []
    if not isinstance(ids, list) or not ids:
        raise HTTPException(400, "ids 不能为空")
    deleted = filing_flow_service.delete_flows([int(i) for i in ids], _user_id_of(user))
    return {"code": 0, "data": {"deleted": deleted}}


@router.get("/flows/{flow_id}")
async def get_flow(flow_id: int, request: Request, user: dict = Depends(_require_apikey)):
    flow = filing_flow_service.get_flow(flow_id)
    if not flow:
        raise HTTPException(404, "填报流程不存在")
    if flow.get('created_by') != _user_id_of(user):
        raise HTTPException(403, "无权访问")
    try:
        rec = form_service.peek_filling_record(_user_id_of(user), int(flow['form_id']))
        if rec:
            flow['form_record_id'] = rec.get('id')
            flow['form_record'] = rec
    except Exception:
        pass
    return {"code": 0, "data": flow}


@router.put("/flows/{flow_id}/save")
async def save_flow(flow_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """保存：聊天对话 + 表单进度 + 表单数据
    请求体: {data: {code:value}, progress?, status?, model_id?,
            messages?: [{role, content, metadata}]}
    """
    body = await request.json()
    flow = filing_flow_service.get_flow(flow_id)
    if not flow:
        raise HTTPException(404, "填报流程不存在")
    if flow.get('created_by') != _user_id_of(user):
        raise HTTPException(403, "无权保存")
    uid = _user_id_of(user)
    data = body.get('data') or flow.get('data') or {}
    status = (body.get('status') or flow.get('status') or 'draft').strip()
    model_id = body.get('model_id', flow.get('model_id'))
    progress = body.get('progress')
    # 1) 同步 form_record（进度由前端计算后传入，未传时沿用流程中已有进度）
    rec = form_service.get_filling_record(uid, int(flow['form_id']))
    if progress is None:
        progress = flow.get('progress') or 0
    progress = int(progress)
    # progress==100 但状态未显式提交时，自动落到待提交
    record_status = (status or 'filling')
    if record_status != 'submitted' and progress >= 100:
        record_status = 'pending'
    form_service.save_record_data(rec['id'], data, progress, record_status)
    # 2) 保存流程
    filing_flow_service.update_flow_data(flow_id, {
        'data': data,
        'progress': int(progress),
        'status': status,
        'model_id': model_id,
    })
    # 3) 保存会话消息
    sid = filing_flow_service.create_flow_chat_session(
        flow_id, uid, flow.get('name') or '智能填报对话')
    msgs = body.get('messages') or []
    saved = 0
    for m in msgs:
        try:
            filing_flow_service.save_chat_message(
                flow_id,
                (m.get('role') or 'user').strip()[:16],
                m.get('content') or '',
                m.get('metadata'),
            )
            saved += 1
        except Exception:
            pass
    return {"code": 0, "data": {"flow_id": flow_id, "progress": int(progress),
                                 "saved_messages": saved},
            "message": "已保存"}


@router.get("/flows/{flow_id}/messages")
async def flow_messages(flow_id: int, request: Request, user: dict = Depends(_require_apikey)):
    flow = filing_flow_service.get_flow(flow_id)
    if not flow:
        raise HTTPException(404, "填报流程不存在")
    if flow.get('created_by') != _user_id_of(user):
        raise HTTPException(403, "无权访问")
    msgs = filing_flow_service.get_chat_messages(flow_id)
    out = []
    for m in msgs:
        meta = m.get('metadata') or {}
        out.append({
            'role': m['role'],
            'content': m['content'],
            'filled': meta.get('filled'),
            'progress': meta.get('progress'),
            'fieldOptions': meta.get('field_options'),
            'nextStep': meta.get('next_step'),
            'nextAction': meta.get('next_action'),
        })
    return {"code": 0, "data": out}
