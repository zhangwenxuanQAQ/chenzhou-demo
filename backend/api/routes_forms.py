"""
API routes - Form Items, Form Templates, Form Versions
"""
import json
import logging
import re
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from services import form_service
from services import model_service
from services.auth import make_apikey_dependency
from constants import ITEM_RECOGNIZE_SYSTEM_PROMPT

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/forms", tags=["Forms"])

_require_user = make_apikey_dependency()
_require_admin = make_apikey_dependency(roles=('admin', 'form_admin'))


def _call_llm(model_id: int, system_prompt: str, user_prompt: str) -> str:
    """
    Call an LLM via its stored OpenAI-compatible config.
    Returns the raw completion text.
    """
    import requests as _requests
    model = model_service.get_model(model_id)
    if not model:
        raise ValueError(f"模型 {model_id} 不存在")
    base_url = (model.get('base_url') or model.get('provider') or 'http://127.0.0.1:8080')
    # Normalize base_url: strip trailing /v1/ or /
    base_url = base_url.rstrip('/').rstrip('/')
    if base_url.endswith('/v1'):
        base_url = base_url
    else:
        base_url += '/v1'
    api_key  = model.get('api_key') or 'sk-placeholder'
    model_id_str = model.get('model_id') or model.get('name', 'gpt-4o')
    resp = _requests.post(
        f"{base_url}/chat/completions",
        headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
        json={
            "model": model_id_str,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 8000,
        },
        timeout=60,
    )
    if resp.status_code != 200:
        raise ValueError(f"LLM HTTP {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    return data['choices'][0]['message']['content']


# ==================== Form Items ====================

@router.get("/items")
async def list_form_items(request: Request, category: str = None, template_id: int = None,
                          keyword: str = None, user: dict = Depends(_require_user)):
    items = form_service.list_form_items(category, template_id, keyword)
    return {"code": 0, "data": items}


@router.get("/items/{item_id}")
async def get_form_item(item_id: int, request: Request, user: dict = Depends(_require_user)):
    item = form_service.get_form_item(item_id)
    if not item:
        raise HTTPException(404, "信息项不存在")
    return {"code": 0, "data": item}


@router.post("/items")
async def create_form_item(request: Request, user: dict = Depends(_require_admin)):
    body = await request.json()
    if not body.get('name') or not body.get('code'):
        raise HTTPException(400, "名称和字段代码不能为空")
    item = form_service.create_form_item(body)
    return {"code": 0, "data": item, "message": "信息项创建成功"}


@router.put("/items/{item_id}")
async def update_form_item(item_id: int, request: Request, user: dict = Depends(_require_admin)):
    body = await request.json()
    item = form_service.update_form_item(item_id, body)
    if not item:
        raise HTTPException(404, "信息项不存在")
    return {"code": 0, "data": item, "message": "信息项更新成功"}


@router.delete("/items/{item_id}")
async def delete_form_item(item_id: int, request: Request, user: dict = Depends(_require_admin)):
    form_service.delete_form_item(item_id)
    return {"code": 0, "message": "信息项已删除"}


@router.post("/items/batch")
async def create_form_items_batch(request: Request, user: dict = Depends(_require_admin)):
    """
    批量创建信息项。
    请求体:
      {"items": [
          {"code": "basic_info", "name": "基本信息", "field_type": "step"},
          {"code": "name", "name": "企业名称", "field_type": "step", "step_parent_code": "basic_info"},
      ]}
    也兼容直接传数组。返回: {code, data: [created], message}
    规则: 步骤条(step) 先创建，子项可通过 step_parent_code 关联到批量中刚建/已有的 step。
    """
    body = await request.json()
    items = body.get('items', []) if isinstance(body, dict) else body
    template_id = body.get('template_id') if isinstance(body, dict) else None
    if not isinstance(items, list):
        raise HTTPException(400, "请求体必须是 {'items': [...]} 或数组")

    # 已存在的步骤条 / 信息项 code → id 映射（用于关联已有 step / 判断重复）
    existing = form_service.list_form_items(None, template_id)
    code_to_id = {}
    for it in existing:
        if it.get('field_type') == 'step' and it.get('code'):
            code_to_id[it['code']] = it['id']
    existing_codes = {it.get('code') for it in existing if it.get('code')}

    # 1) 建父：步骤条先创建
    created_steps = {}  # code → created dict
    for it in items:
        if not isinstance(it, dict):
            continue
        if not it.get('code') or not it.get('name'):
            continue
        if it.get('field_type') == 'step':
            code = it['code']
            if code in code_to_id:
                created_steps[code] = {"id": code_to_id[code], "code": code}
            else:
                it = dict(it)
                it.pop('id', None)
                it.pop('_precreated_id', None)
                it['template_id'] = template_id
                created_steps[code] = form_service.create_form_item(it)
    # 2) 建子：普通信息项，按 step_parent_code 挂到对应 step 下
    created_children = []
    for it in items:
        if not isinstance(it, dict):
            continue
        if not it.get('code') or not it.get('name'):
            continue
        if it.get('field_type') == 'step':
            continue
        # 已存在的非步骤信息项视为重复，跳过
        if it.get('code') in existing_codes:
            continue
        it = dict(it)
        it.pop('id', None)
        it.pop('_precreated_id', None)
        it['template_id'] = template_id
        parent_code = it.pop('step_parent_code', None)
        node = created_steps.get(parent_code) if parent_code else None
        if node and node.get('id'):
            it['parent_id'] = node['id']
        created_children.append(form_service.create_form_item(it))
    created = list(created_steps.values()) + created_children
    seen_ids = set()
    deduped = []
    for x in created:
        iid = x.get('id')
        if iid and iid in seen_ids:
            continue
        if iid:
            seen_ids.add(iid)
        deduped.append(x)
    return {"code": 0, "data": deduped, "message": f"批量保存成功，共 {len(deduped)} 项"}


# ==================== Form Templates ====================

@router.get("/templates")
async def list_templates(request: Request, entity_type: str = None, keyword: str = None,
                         user: dict = Depends(_require_user)):
    templates = form_service.list_templates(entity_type, keyword)
    return {"code": 0, "data": templates}


@router.get("/templates/{template_id}")
async def get_template(template_id: int, request: Request, user: dict = Depends(_require_user)):
    t = form_service.get_template(template_id)
    if not t:
        raise HTTPException(404, "表单模板不存在")
    return {"code": 0, "data": t}


@router.post("/templates")
async def create_template(request: Request, user: dict = Depends(_require_admin)):
    body = await request.json()
    if not body.get('name'):
        raise HTTPException(400, "模板名称不能为空")
    t = form_service.create_template(body)
    return {"code": 0, "data": t, "message": "表单模板创建成功"}


@router.put("/templates/{template_id}")
async def update_template(template_id: int, request: Request, user: dict = Depends(_require_admin)):
    body = await request.json()
    t = form_service.update_template(template_id, body)
    if not t:
        raise HTTPException(404, "表单模板不存在")
    return {"code": 0, "data": t, "message": "表单模板更新成功"}


@router.delete("/templates/{template_id}")
async def delete_template(template_id: int, request: Request, user: dict = Depends(_require_admin)):
    form_service.delete_template(template_id)
    return {"code": 0, "message": "表单模板已删除"}


@router.get("/templates/{template_id}/versions")
async def list_template_versions(template_id: int, request: Request, user: dict = Depends(_require_user)):
    versions = form_service.get_template_versions(template_id)
    return {"code": 0, "data": versions}


@router.post("/templates/{template_id}/versions")
async def create_template_version(template_id: int, request: Request, user: dict = Depends(_require_admin)):
    body = await request.json()
    v = form_service.create_version(template_id, body)
    return {"code": 0, "data": v, "message": "版本创建成功"}


@router.post("/templates/{template_id}/publish")
async def publish_template_version(template_id: int, request: Request, user: dict = Depends(_require_admin)):
    body = await request.json()
    version = body.get('version', 'v1.0')
    v = form_service.publish_version(template_id, version)
    if not v:
        raise HTTPException(404, "版本不存在")
    return {"code": 0, "data": v, "message": "版本发布成功"}


# ==================== AI: Info Item Recognition ====================

# 信息项智能识别系统提示词，统一维护在 constants
ITEM_SYSTEM_PROMPT = ITEM_RECOGNIZE_SYSTEM_PROMPT


def _build_item_prompt(question: str, file_content: str = "", system_override: str = "") -> str:
    parts = []
    if system_override:
        parts.append(f"你是一个专业的企业信息表单设计助手。请严格遵循以下系统指令：\n{system_override}\n")
    parts.append("请从下方内容中识别所有信息项，直接输出 JSON 数组（不要输出任何解释）：\n")
    if question:
        parts.append(f"文字描述：\n{question}\n")
    if file_content:
        parts.append(f"附件内容：\n{file_content[:30000]}\n")
    return "\n".join(parts)


@router.post("/ai/recognize-items")
async def ai_recognize_items(request: Request, user: dict = Depends(_require_admin)):
    """
    AI info-item recognition: user picks a model/agent and provides a description (+ optional file content).
    Body:
      model_id: int (if agent_name not provided)
      agent_name: str (use agent instead of raw model)
      question: str
      file_content: str (optional, text content extracted from uploaded files)
      system_override: str (optional, extra system prompt)
    Returns: { items: [...], message: str }
    """
    body = await request.json()
    model_id   = body.get('model_id')
    agent_name = body.get('agent_name', '').strip()
    question   = body.get('question', '').strip()
    file_content = body.get('file_content', '').strip()
    system_override = body.get('system_override', '').strip()

    if not question and not file_content:
        raise HTTPException(400, "请输入识别内容描述或上传文件")
    if not agent_name and not model_id:
        raise HTTPException(400, "请选择模型或智能体")

    try:
        if agent_name:
            # Route through agent service
            from services import agent_service
            svc = agent_service.get_service()
            prompt = _build_item_prompt(question, file_content, system_override)
            text, metadata = svc.chat_single_turn(
                agent_name,
                session_id=None,
                message=prompt,
                file_id=None,
                user_id=str(user['id']),
                user_role=user.get('role', ''),
                user_name=(user.get('display_name') or user.get('username') or ''),
            )
            response = text
        else:
            response = _call_llm(model_id, ITEM_SYSTEM_PROMPT,
                                 _build_item_prompt(question, file_content, system_override))
    except Exception as e:
        return {"code": 1, "data": {"items": []}, "message": f"AI 调用失败：{str(e)}"}

    blocks = form_service._extract_json_blocks(response or "")
    items = []
    for block in blocks:
        normalized = form_service._normalize_items(block)
        if normalized:
            items.extend(normalized)

    seen = set()
    deduped = []
    for it in items:
        if it['code'] not in seen:
            seen.add(it['code'])
            deduped.append(it)

    return {
        "code": 0,
        "data": {"items": deduped, "raw_response": (response or "")[:3000]},
        "message": f"AI 识别完成，共识别 {len(deduped)} 个信息项"
    }


# ==================== AI: Streamed Info-Item Recognition (multipart + SSE) ====================

def _parse_files_to_text(files) -> str:
    """读取多个 UploadFile 并拼接为文本（单文件上限见 file_parsers.MAX_CHARS）。"""
    from file_parsers import read_file_text
    chunks = []
    for f in files:
        try:
            data = f.file.read()
            text = read_file_text(data, f.filename or '').strip()
            if text:
                chunks.append(text)
        except Exception as e:
            logger.warning("parse file=%s failed: %s", f.filename, e)
    if chunks:
        return '\n---\n'.join(chunks)[:60000]
    return ''


def _llm_stream(model_id: int, system_prompt: str, user_content: str):
    """按 token 流式调用文本模型，yield 增量文本片段；遇到错误 yield 特殊 ('__error__', msg)。"""
    import requests as _requests
    model = model_service.get_model(model_id)
    if not model:
        yield ('__error__', f"模型 {model_id} 不存在")
        return
    base_url = (model.get('base_url') or '').rstrip('/')
    if not base_url.endswith('/v1'):
        base_url += '/v1'
    api_key  = model.get('api_key') or 'sk-placeholder'
    model_id_str = model.get('model_id') or model.get('name', 'gpt-4o')
    try:
        resp = _requests.post(
            f"{base_url}/chat/completions",
            headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
            json={
                "model": model_id_str,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_content},
                ],
                "temperature": 0.2,
                "max_tokens": 8000,
                "stream": True,
            },
            stream=True, timeout=120,
        )
        if resp.status_code != 200:
            yield ('__error__', f"LLM HTTP {resp.status_code}: {resp.text[:400]}")
            return
        for raw in resp.iter_lines():
            if not raw:
                continue
            try:
                line = raw.decode('utf-8').lstrip().lstrip('﻿')
            except Exception:
                continue
            if not line.startswith('data:'):
                continue
            data = line[5:].strip()
            if not data:
                continue
            if data == '[DONE]':
                break
            try:
                payload = json.loads(data)
            except Exception:
                continue
            deltas = payload.get('choices') or []
            if not deltas:
                continue
            delta = deltas[0].get('delta') or {}
            c = delta.get('content')
            if c:
                yield ('text', c)
            r = delta.get('reasoning_content')
            if r:
                yield ('reasoning', r)
    except Exception as e:
        yield ('__error__', str(e) or e.__class__.__name__)


def _agent_stream_text(agent_name: str, message: str, user_id: str,
                       user_role: str, user_name: str):
    """流式调用智能体，yield 增量文本片段。异常以 ('__error__', msg) 形式 yield。"""
    from services import agent_service
    svc = agent_service.get_service()
    try:
        for kind, payload in svc.chat_stream_gen(
            name=agent_name,
            session_id=None,
            message=message,
            user_id=user_id,
            user_role=user_role,
            user_name=user_name,
        ):
            if kind == 'text':
                yield ('text', payload or '')
            elif kind == 'reasoning' or kind == 'thinking':
                yield ('reasoning', payload or '')
    except Exception as e:
        yield ('__error__', str(e) or e.__class__.__name__)


@router.post("/ai/recognize-items/stream")
async def ai_recognize_items_stream(
    request: Request,
    files: List[UploadFile] = File(default=[]),
    question: str = Form(default=''),
    model_id: int = Form(default=None),
    agent_name: str = Form(default=''),
    user: dict = Depends(_require_admin),
):
    """
    流式信息项智能识别（multipart 上传 + SSE 流式输出）。
    请求体:
    - files: 多文件（pdf/docx/doc/txt/csv/md 等）— 作为请求体文件流直接上传
    - question: 文字描述
    - model_id: 使用模型识别时填
    - agent_name: 使用智能体识别时填
    响应: SSE 流，帧结构如下：
      { content: "..."}            # 增量文本
      { reasoning: "..." }         # 推理增量（部分模型）
      { items: [ ... ] }           # 识别结果（流结束后附带）
      { items: [], error: "..." }  # 错误
      [DONE]
    """
    from fastapi.responses import StreamingResponse

    question = (question or '').strip()
    agent_name = (agent_name or '').strip()
    if not question and not files:
        raise HTTPException(400, "请输入识别内容描述或上传文件")
    if not agent_name and not model_id:
        raise HTTPException(400, "请选择模型或智能体")

    # 读取文件文本（服务器侧解析 PDF / DOCX 等）
    try:
        file_content = _parse_files_to_text(files)
    except Exception as e:
        raise HTTPException(400, f"文件解析失败：{e}")

    prompt = _build_item_prompt(question, file_content)

    headers = {
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
        'X-Accel-Buffering': 'no',
    }

    def _sse(obj) -> bytes:
        return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n".encode('utf-8')

    def gen():
        # 首个 chunk 先 yield 一次，便于前端立即建流
        yield _sse({"message": "开始 AI 识别…"})
        try:
            chunks = []
            if agent_name:
                for kind, c in _agent_stream_text(
                    agent_name, prompt,
                    user_id=str(user['id']),
                    user_role=user.get('role', ''),
                    user_name=user.get('display_name') or user.get('username') or '',
                ):
                    if c:
                        chunks.append(c)
                    if kind == 'text':
                        yield _sse({"content": c})
                    elif kind == 'reasoning':
                        yield _sse({"reasoning": c})
                    elif kind == '__error__':
                        yield _sse({"error": c, "items": []})
                        yield b"data: [DONE]\n\n"
                        return
            else:
                for kind, c in _llm_stream(model_id, ITEM_SYSTEM_PROMPT, prompt):
                    if c:
                        chunks.append(c)
                    if kind == 'text':
                        yield _sse({"content": c})
                    elif kind == 'reasoning':
                        yield _sse({"reasoning": c})
                    elif kind == '__error__':
                        yield _sse({"error": c, "items": []})
                        yield b"data: [DONE]\n\n"
                        return

            full = ''.join(chunks)
            blocks = form_service._extract_json_blocks(full)
            items = []
            for block in blocks:
                normalized = form_service._normalize_items(block)
                if normalized:
                    items.extend(normalized)
            seen = set(); deduped = []
            for it in items:
                if it['code'] not in seen:
                    seen.add(it['code'])
                    deduped.append(it)
            yield _sse({"items": deduped, "raw_response": full[:3000]})
            yield b"data: [DONE]\n\n"
        except Exception as e:
            try:
                yield _sse({"error": str(e) or e.__class__.__name__, "items": []})
                yield b"data: [DONE]\n\n"
            except Exception:
                pass

    return StreamingResponse(gen(), media_type='text/event-stream', headers=headers)


@router.post("/ai/generate-layout")
async def ai_generate_layout(request: Request, user: dict = Depends(_require_admin)):
    """
    AI layout generation: user describes layout preference, we generate HTML from items.
    Body:
      items: list
      layout_pref: str
      model_id: int (if agent_name not provided)
      agent_name: str
      file_content: str (optional)
    Returns: { html: str, message: str }
    """
    body = await request.json()
    items       = body.get('items', [])
    layout_pref = body.get('layout_pref', '').strip()
    model_id    = body.get('model_id')
    agent_name  = body.get('agent_name', '').strip()
    file_content = body.get('file_content', '').strip()
    linkage     = body.get('linkage', []) or []
    title       = (body.get('title') or '企业年度数据填报').strip()

    if not items:
        raise HTTPException(400, "请先添加信息项再生成布局")

    if not model_id and not agent_name:
        # 规则模式（默认根据信息项顺序的一项一行布局，连续 step 合并为步骤条，支持联动规则）
        html = form_service.generate_layout_from_items(items, title, linkage)
        return {"code": 0, "data": {"html": html}, "message": "布局已生成（根据信息项顺序）"}

    lines = ["可用信息项："]
    for it in items:
        lines.append(f"- code={it.get('code','?')}, name={it.get('name','?')}, type={it.get('field_type','text')}")
    items_block = "\n".join(lines)

    system_layout_prompt = (
        "你是一名前端表单布局工程师。根据提供的信息项列表，生成一个美观的 HTML 表单布局。\n"
        "规则：\n"
        "1. 每个信息项对应一个 <input>/<select>/<textarea> 控件，用 data-field=\"code\" 标识\n"
        "2. 整体居中，最大宽度 800px，白底卡片，圆角 12px，浅灰背景\n"
        "3. 按分类（basic=基本信息, finance=财务状况, social_security=社保信息, tax=税务信息, asset=资产信息, other=其他信息）分组显示，每组有小标题\n"
        "4. 使用内联 CSS，不引用外部样式库\n"
        "5. 必填字段 label 后加红色 *\n"
        "6. 底部有蓝色提交按钮\n"
        "7. 只输出完整 HTML 代码，不要解释\n"
    )
    file_block = f"\n附件补充信息：\n{file_content[:10000]}" if file_content else ""
    user_layout_prompt = (
        f"信息项列表：\n{items_block}\n\n"
        f"布局偏好：{layout_pref or '使用默认两列布局'}\n"
        f"{file_block}\n"
        "请生成完整 HTML 表单代码（含 DOCTYPE）。"
    )

    try:
        if agent_name:
            from services import agent_service
            svc = agent_service.get_service()
            text, metadata = svc.chat_single_turn(
                agent_name, session_id=None, message=user_layout_prompt,
                file_id=None, user_id=str(user['id']),
                user_role=user.get('role', ''),
                user_name=(user.get('display_name') or user.get('username') or ''),
            )
            response = text
        else:
            response = _call_llm(model_id, system_layout_prompt, user_layout_prompt)
        html = form_service._parse_layout_string(response or "")
    except Exception as e:
        html = form_service.generate_layout_from_items(items, title, linkage)
        return {"code": 0, "data": {"html": html}, "message": f"AI 调用失败，已使用规则模式生成：{str(e)}"}

    if not html:
        html = form_service.generate_layout_from_items(items, title, linkage)
        return {"code": 0, "data": {"html": html}, "message": "AI 未返回有效 HTML，已使用规则模式生成"}

    # AI 生成的 HTML 也注入联动规则脚本（不改动其布局）
    html = form_service.refresh_layout_rules(html, linkage)
    return {"code": 0, "data": {"html": html}, "message": "AI 布局生成成功"}


@router.post("/ai/refresh-rules")
async def ai_refresh_layout_rules(request: Request, user: dict = Depends(_require_admin)):
    """
    只替换表单 HTML 中的规则触发脚本，保持原有布局不变。
    Body: { html: str, linkage: list }
    Returns: { html: str }
    """
    body = await request.json()
    html = body.get('html') or ''
    linkage = body.get('linkage', []) or []
    if not html:
        raise HTTPException(400, "HTML 内容不能为空")
    try:
        new_html = form_service.refresh_layout_rules(html, linkage)
    except Exception as e:
        raise HTTPException(400, f"规则脚本更新失败：{e}")
    return {"code": 0, "data": {"html": new_html}, "message": "规则脚本已更新"}


# ==================== AI: Streamed Layout Editing ====================

LAYOUT_EDIT_SYSTEM_PROMPT = (
    "你是一名前端表单布局工程师。用户会提供当前表单的完整 HTML 和一条修改需求"
    "（背景色、字体、组件布局、分组、间距、样式等）。\n"
    "请只输出 JSON，格式：\n"
    "{\"note\":\"一句话说明做了哪些改动\",\"edits\":[[\"要被替换的原文片段\",\"替换后的新片段\"], ...]}\n"
    "要求：\n"
    "1. edits 中的原文片段必须完整、精确地出现在当前 HTML 中（可取含属性的整行）\n"
    "2. 绝对不要改动 <script id=\"...\"> 标签内的任何脚本，也不要新增 / 删除脚本\n"
    "3. 绝对不要改动或移除以下元素（它们是固定系统组件，不允许修改 / 删除 / 重排 / 包裹）：\n"
    "   - 表单提交按钮：<button ... data-step-next=\"...\" ...>（包括「提交填报」「下一步」），包括其 wrapper div\n"
    "   - 步骤标签：<div data-step-tabs> 整块，以及每个 <div data-step-tab=\"...\"> 子项\n"
    "   - 兜底提交按钮：<button ... data-submit=\"true\" ...>提交填报</button>\n"
    "   - 所有 data-field=\"...\"、data-field-row=\"...\" 上的 data-* 属性值\n"
    "   - 上下文里所有 .required-tip / 校验样式用途的不变\n"
    "4. 只可以修改：文字内容（标题/说明）、样式（CSS 数值 / 颜色 / 字号 / 间距 / 阴影 / 圆角 / 背景 / 字体 / 行高低等）\n"
    "5. 不要将任何组件替换为其它组件（文本框 ↔ 复选框等），不要删除任何字段\n"
    "6. 尽量小步多改，一次 3~8 处替换；无法改动的需求在 note 里说明（不要拆改系统组件）\n"
    "7. 只输出 JSON，不要任何解释或 markdown 代码块标记\n"
)


_PROTECTED_NODE_PATTERNS = [
    re.compile(r'data-step-next="[^"]*"'),
    re.compile(r'data-step-prev="[^"]*"'),
    re.compile(r'data-step-tab="[^"]*"'),
    re.compile(r'data-submit="(?:true|1)"'),
    re.compile(r'data-step-tabs[^>]*>'),
]


def _is_protected_snippet(snippet: str) -> bool:
    """若文本片段中出现了上任一受保护节点，则认为受保护，不可被替换。"""
    if not snippet:
        return False
    return any(p.search(snippet) for p in _PROTECTED_NODE_PATTERNS)


@router.post("/ai/edit-layout/stream")
async def ai_edit_layout_stream(request: Request, user: dict = Depends(_require_admin)):
    """
    流式编辑已有表单 HTML（样式/布局微调）：
      Body(JSON):
        html: str          当前完整 HTML
        instruction: str   用户提出的修改需求
        model_id: int      (model 与 agent 二选一)
        agent_name: str
      SSE:
        {content} / {reasoning}  流式增量
        {edits, note, applied, total, html}  最终替换结果
        [DONE]
    """
    from fastapi.responses import StreamingResponse
    body = await request.json()
    html = body.get('html') or ''
    instruction = (body.get('instruction') or '').strip()
    model_id = body.get('model_id')
    agent_name = (body.get('agent_name') or '').strip()

    if not html:
        raise HTTPException(400, "HTML 不能为空")
    if not instruction:
        raise HTTPException(400, "请输入修改需求")
    if not model_id and not agent_name:
        raise HTTPException(400, "请选择模型或智能体")

    user_prompt = (
        f"当前表单 HTML：\n```html\n{html}\n```\n\n"
        f"修改需求：{instruction}\n\n"
        "请按规则输出 JSON。"
    )

    headers = {'Cache-Control': 'no-cache', 'Connection': 'keep-alive', 'X-Accel-Buffering': 'no'}

    def _sse(obj) -> bytes:
        return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n".encode('utf-8')

    def gen():
        try:
            chunks = []
            if agent_name:
                for kind, c in _agent_stream_text(
                    agent_name, user_prompt,
                    user_id=str(user['id']),
                    user_role=user.get('role', ''),
                    user_name=user.get('display_name') or user.get('username') or '',
                ):
                    if c and kind in ('text', 'reasoning'):
                        chunks.append(c if kind == 'text' else '')
                    if kind == 'text':
                        yield _sse({"content": c})
                    elif kind == 'reasoning':
                        yield _sse({"reasoning": c})
                    elif kind == '__error__':
                        yield _sse({"error": c})
                        yield b"data: [DONE]\n\n"
                        return
            else:
                for kind, c in _llm_stream(model_id, LAYOUT_EDIT_SYSTEM_PROMPT, user_prompt):
                    if kind == 'text' and c:
                        chunks.append(c)
                        yield _sse({"content": c})
                    elif kind == 'reasoning' and c:
                        yield _sse({"reasoning": c})
                    elif kind == '__error__':
                        yield _sse({"error": c})
                        yield b"data: [DONE]\n\n"
                        return

            full = ''.join(chunks)
            # 兜底：剥掉 markdown 代码围栏 / ```json 前后缀
            cleaned = full.strip()
            if cleaned.startswith('```'):
                cleaned = re.sub(r'^```[a-zA-Z]*\s*', '', cleaned)
                if cleaned.endswith('```'):
                    cleaned = cleaned[:-3].rstrip()
            cleaned = cleaned.strip()

            edits, note = [], ''
            parsed = None
            try:
                obj = json.loads(cleaned)
                if isinstance(obj, dict):
                    edits, note = obj.get('edits') or [], obj.get('note') or ''
                    parsed = obj
            except Exception:
                pass
            if not parsed:
                # 正则兜底：抓 { "note":... } 结构
                m = re.search(r'\{[\s\S]*"edits"\s*:\s*\[[\s\S]*\]\s*\}', cleaned)
                if m:
                    try:
                        obj = json.loads(m.group(0))
                        if isinstance(obj, dict):
                            edits, note = obj.get('edits') or [], obj.get('note') or note
                            parsed = obj
                    except Exception:
                        pass
            if not parsed:
                blocks = form_service._extract_json_blocks(cleaned)
                for b in blocks:
                    try:
                        obj = json.loads(b)
                        if isinstance(obj, dict) and obj.get('edits'):
                            edits, note = obj.get('edits'), obj.get('note') or note
                            parsed = obj
                            break
                    except Exception:
                        continue
            # 规范化 edits：每项必须 [old, new] 或 {old,new} 或 {from,to}
            norm = []
            for e in (edits or []):
                if isinstance(e, (list, tuple)) and len(e) >= 2:
                    norm.append([str(e[0]), str(e[1])])
                elif isinstance(e, dict):
                    o = e.get('old') or e.get('from')
                    n = e.get('new') or e.get('to')
                    if o is not None and n is not None:
                        norm.append([str(o), str(n)])
            edits = norm

            if not edits:
                yield _sse({"message": "模型未返回可应用的编辑（原文起始片段），已打印响应以便调优提示词",
                             "error": "no edits", "raw": full[:800]})
                yield b"data: [DONE]\n\n"
                return

            # 服务端再防一道：跳过任何要改写受保护节点（提交按钮 / 步骤导航 / 提交兜底按钮）的替换对
            safe_edits, dropped = [], 0
            for o, n in edits:
                if _is_protected_snippet(o) or _is_protected_snippet(n):
                    dropped += 1
                    continue
                safe_edits.append([o, n])

            new_html, applied, total = form_service.apply_html_edits(html, safe_edits)
            drop_note = (f"（已跳过 {dropped} 处尝试修改提交按钮 / 步骤导航等的请求）") if dropped else ""
            yield _sse({"edits": safe_edits, "note": (note + drop_note).strip() or drop_note,
                        "applied": applied, "total": total + dropped,
                        "dropped": dropped, "html": new_html})
            yield b"data: [DONE]\n\n"
        except Exception as e:
            try:
                yield _sse({"error": str(e) or e.__class__.__name__})
                yield b"data: [DONE]\n\n"
            except Exception:
                pass

    return StreamingResponse(gen(), media_type='text/event-stream', headers=headers)


# ==================== Upload File to Generate Form Template ====================

@router.post("/parse-file")
async def parse_file_to_form(request: Request, file: UploadFile = File(...), user: dict = Depends(_require_admin)):
    """Upload a file and auto-generate form items and template. (Mock generation)"""
    # Read file
    content = await file.read()
    
    # Generate mock form template based on filename
    name = file.filename or "未知文件"
    import os
    ext = os.path.splitext(name)[1].lower()
    
    # Sample generated template
    generated_template = {
        "name": f"{name}_自动识别模板",
        "category": "年度报告",
        "entity_type": "自动生成",
        "description": f"由文件「{name}」自动识别生成",
        "fields": [
            {"code": "f1", "name": "字段1", "type": "input", "required": True, "col": 6},
            {"code": "f2", "name": "字段2", "type": "input", "required": True, "col": 6},
            {"code": "f3", "name": "字段3", "type": "textarea", "required": False, "col": 12},
        ],
        "layout": {"columns": 12, "spacing": 16},
        "linkage": []
    }
    
    # Create actual template
    t = form_service.create_template({
        "name": generated_template['name'],
        "category": generated_template['category'],
        "entity_type": generated_template['entity_type'],
        "description": generated_template['description']
    })
    version = form_service.create_version(t['id'], {
        "version": "v1.0",
        "fields": generated_template['fields'],
        "layout": generated_template['layout'],
        "linkage": generated_template['linkage']
    })
    
    return {
        "code": 0,
        "data": {
            "template": t,
            "version": version,
            "message": f"已成功从文件「{name}」识别并生成表单模板"
        },
        "message": "文件解析完成，表单模板已生成"
    }
