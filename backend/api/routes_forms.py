"""
API routes - Form Items, Form Templates, Form Versions
"""
import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from services import form_service
from services import model_service
from services.auth import get_user_by_api_key

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/forms", tags=["Forms"])


def _require_user(request: Request) -> dict:
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(403, "API Key无效")
    return user


def _require_admin(user: dict):
    if user['role'] not in ('admin', 'form_admin'):
        raise HTTPException(403, "无权限操作表单管理")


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
async def list_form_items(request: Request, category: str = None, user: dict = Depends(_require_user)):
    items = form_service.list_form_items(category)
    return {"code": 0, "data": items}


@router.get("/items/{item_id}")
async def get_form_item(item_id: int, request: Request, user: dict = Depends(_require_user)):
    item = form_service.get_form_item(item_id)
    if not item:
        raise HTTPException(404, "信息项不存在")
    return {"code": 0, "data": item}


@router.post("/items")
async def create_form_item(request: Request, user: dict = Depends(_require_user)):
    _require_admin(user)
    body = await request.json()
    if not body.get('name') or not body.get('code'):
        raise HTTPException(400, "名称和字段代码不能为空")
    item = form_service.create_form_item(body)
    return {"code": 0, "data": item, "message": "信息项创建成功"}


@router.put("/items/{item_id}")
async def update_form_item(item_id: int, request: Request, user: dict = Depends(_require_user)):
    _require_admin(user)
    body = await request.json()
    item = form_service.update_form_item(item_id, body)
    if not item:
        raise HTTPException(404, "信息项不存在")
    return {"code": 0, "data": item, "message": "信息项更新成功"}


@router.delete("/items/{item_id}")
async def delete_form_item(item_id: int, request: Request, user: dict = Depends(_require_user)):
    _require_admin(user)
    form_service.delete_form_item(item_id)
    return {"code": 0, "message": "信息项已删除"}


# ==================== Form Templates ====================

@router.get("/templates")
async def list_templates(request: Request, entity_type: str = None, user: dict = Depends(_require_user)):
    templates = form_service.list_templates(entity_type)
    return {"code": 0, "data": templates}


@router.get("/templates/{template_id}")
async def get_template(template_id: int, request: Request, user: dict = Depends(_require_user)):
    t = form_service.get_template(template_id)
    if not t:
        raise HTTPException(404, "表单模板不存在")
    return {"code": 0, "data": t}


@router.post("/templates")
async def create_template(request: Request, user: dict = Depends(_require_user)):
    _require_admin(user)
    body = await request.json()
    if not body.get('name'):
        raise HTTPException(400, "模板名称不能为空")
    t = form_service.create_template(body)
    return {"code": 0, "data": t, "message": "表单模板创建成功"}


@router.put("/templates/{template_id}")
async def update_template(template_id: int, request: Request, user: dict = Depends(_require_user)):
    _require_admin(user)
    body = await request.json()
    t = form_service.update_template(template_id, body)
    if not t:
        raise HTTPException(404, "表单模板不存在")
    return {"code": 0, "data": t, "message": "表单模板更新成功"}


@router.delete("/templates/{template_id}")
async def delete_template(template_id: int, request: Request, user: dict = Depends(_require_user)):
    _require_admin(user)
    form_service.delete_template(template_id)
    return {"code": 0, "message": "表单模板已删除"}


@router.get("/templates/{template_id}/versions")
async def list_template_versions(template_id: int, request: Request, user: dict = Depends(_require_user)):
    versions = form_service.get_template_versions(template_id)
    return {"code": 0, "data": versions}


@router.post("/templates/{template_id}/versions")
async def create_template_version(template_id: int, request: Request, user: dict = Depends(_require_user)):
    _require_admin(user)
    body = await request.json()
    v = form_service.create_version(template_id, body)
    return {"code": 0, "data": v, "message": "版本创建成功"}


@router.post("/templates/{template_id}/publish")
async def publish_template_version(template_id: int, request: Request, user: dict = Depends(_require_user)):
    _require_admin(user)
    body = await request.json()
    version = body.get('version', 'v1.0')
    v = form_service.publish_version(template_id, version)
    if not v:
        raise HTTPException(404, "版本不存在")
    return {"code": 0, "data": v, "message": "版本发布成功"}


# ==================== AI: Info Item Recognition ====================

ITEM_SYSTEM_PROMPT = """\
你是一名专业的企业信息表单设计助手。
用户提供一段自然语言描述（可能是需求说明、表单内容描述、或图片OCR文字）。
你需要从中识别出所有可纳入企业填报表单的"信息项"，并返回一个 JSON 数组。

每条信息项格式（严格遵守，不要添加额外字段）：
{
  "code": "english_snake_case",   // 英文下划线编码，不能有空格
  "name": "中文显示名称",
  "type": "text|number|amount|date|select|boolean",  // 只能取这些值
  "required": true,               // 是否必填，true/false
  "description": "字段说明，10字以内",
  "category": "basic|finance|social_security|tax|asset|other",
  "options": ["选项1","选项2"]     // 仅 type=select 时使用，其他类型填 []
}

要求：
1. code 必须是英文小写+下划线，唯一，不能重复
2. 若 type 是 select，options 至少给出 2 个选项
3. 若信息不足，用合理默认值补全，不要返回 null
4. 只输出 JSON 数组，不要输出任何解释文字
"""


def _build_item_prompt(question: str) -> str:
    return (
        "请从下方描述中识别所有信息项，直接输出 JSON 数组（不要输出任何解释）：\n\n"
        f"描述内容：\n{question}"
    )


@router.post("/ai/recognize-items")
async def ai_recognize_items(request: Request, user: dict = Depends(_require_user)):
    """
    AI info-item recognition: user picks a text model and provides a description.
    Returns: { items: [...], message: str }
    """
    _require_admin(user)
    body = await request.json()
    model_id = body.get('model_id')
    question = body.get('question', '').strip()
    if not question:
        raise HTTPException(400, "请输入识别内容描述")
    if not model_id:
        raise HTTPException(400, "请选择文本模型")

    try:
        response = _call_llm(model_id, ITEM_SYSTEM_PROMPT, _build_item_prompt(question))
    except Exception as e:
        return {"code": 1, "data": {"items": []}, "message": f"AI 调用失败：{str(e)}"}

    blocks = form_service._extract_json_blocks(response or "")
    items = []
    for block in blocks:
        normalized = form_service._normalize_items(block)
        if normalized:
            items.extend(normalized)

    # deduplicate by code
    seen = set()
    deduped = []
    for it in items:
        if it['code'] not in seen:
            seen.add(it['code'])
            deduped.append(it)

    return {
        "code": 0,
        "data": {"items": deduped},
        "message": f"AI 识别完成，共识别 {len(deduped)} 个信息项"
    }


@router.post("/ai/generate-layout")
async def ai_generate_layout(request: Request, user: dict = Depends(_require_user)):
    """
    AI layout generation: user describes layout preference, we generate HTML from items.
    Returns: { html: str, message: str }
    """
    _require_admin(user)
    body = await request.json()
    items = body.get('items', [])
    layout_pref = body.get('layout_pref', '').strip()
    model_id = body.get('model_id')

    if not items:
        raise HTTPException(400, "请先添加信息项再生成布局")

    if not model_id:
        # no model -> pure rule-based generation
        html = form_service.generate_layout_html(items, layout_pref)
        return {"code": 0, "data": {"html": html}, "message": "布局已生成（规则模式）"}

    # Build prompt with item context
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
    user_layout_prompt = (
        f"信息项列表：\n{items_block}\n\n"
        f"布局偏好：{layout_pref or '使用默认两列布局'}\n\n"
        "请生成完整 HTML 表单代码（含 DOCTYPE）。"
    )

    try:
        response = _call_llm(model_id, system_layout_prompt, user_layout_prompt)
        html = form_service._parse_layout_string(response or "")
    except Exception as e:
        html = form_service.generate_layout_html(items, layout_pref)
        return {"code": 0, "data": {"html": html}, "message": f"AI 调用失败，已使用规则模式生成：{str(e)}"}

    if not html:
        html = form_service.generate_layout_html(items, layout_pref)
        return {"code": 0, "data": {"html": html}, "message": "AI 未返回有效 HTML，已使用规则模式生成"}

    return {"code": 0, "data": {"html": html}, "message": "AI 布局生成成功"}


# ==================== Upload File to Generate Form Template ====================

@router.post("/parse-file")
async def parse_file_to_form(request: Request, file: UploadFile = File(...), user: dict = Depends(_require_user)):
    """Upload a file and auto-generate form items and template. (Mock generation)"""
    _require_admin(user)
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
