"""
Form service - form items, templates, versions, records
"""
import json
import re
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock, init_db


# ==================== Form Items ====================

def list_form_items(category: str = None) -> list:
    """List all form items, optionally filtered by category."""
    init_db()
    conn = get_connection()
    if category:
        rows = conn.execute("SELECT * FROM form_items WHERE category = ? ORDER BY sort_order, id", (category,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM form_items ORDER BY sort_order, id").fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d['options'] = json.loads(d.get('options_json', '[]') or '[]')
        except Exception:
            d['options'] = []
        result.append(d)
    return result


def get_form_item(item_id: int) -> Optional[dict]:
    """Get a single form item."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM form_items WHERE id = ?", (item_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d['options'] = json.loads(d.get('options_json', '[]') or '[]')
    except Exception:
        d['options'] = []
    return d


def create_form_item(data: dict) -> dict:
    """Create a new form item."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    options_json = json.dumps(data.get('options', []), ensure_ascii=False)
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO form_items (name, code, field_type, required, placeholder, default_value, options_json, category, verification, description, parent_id, is_active, sort_order, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)",
                (data['name'], data['code'], data.get('field_type', 'text'),
                 1 if data.get('required') else 0, data.get('placeholder', ''),
                 data.get('default_value', ''),
                 options_json, data.get('category', '基础信息'),
                 data.get('verification', ''), data.get('description', ''),
                 data.get('parent_id'),
                 data.get('sort_order', 0), now, now)
            )
            item_id = cur.lastrowid
    return get_form_item(item_id)


def update_form_item(item_id: int, data: dict) -> Optional[dict]:
    """Update an existing form item."""
    conn = get_connection()
    allowed = ['name', 'code', 'field_type', 'required', 'placeholder', 'default_value', 'category', 'verification', 'description', 'parent_id', 'is_active', 'sort_order']
    if 'options' in data and isinstance(data['options'], list):
        data['options_json'] = json.dumps(data['options'], ensure_ascii=False)
        del data['options']
    if 'required' in data:
        data['required'] = 1 if data['required'] else 0
    updates = {k: v for k, v in data.items() if k in allowed + ['options_json']}
    if not updates:
        return get_form_item(item_id)
    updates['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [item_id]
    with write_lock():
        with conn:
            conn.execute(f"UPDATE form_items SET {clause} WHERE id = ?", values)
    return get_form_item(item_id)


def delete_form_item(item_id: int) -> bool:
    """Delete a form item."""
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute("DELETE FROM form_items WHERE id = ?", (item_id,))
    return True


# ==================== Form Templates ====================

def list_templates(entity_type: str = None) -> list:
    """List all form templates."""
    init_db()
    conn = get_connection()
    if entity_type:
        rows = conn.execute("SELECT * FROM form_templates WHERE entity_type = ? ORDER BY id", (entity_type,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM form_templates ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def get_template(template_id: int) -> Optional[dict]:
    """Get a single template with its current version."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM form_templates WHERE id = ?", (template_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    version = get_version_by_template(template_id)
    d['current_version'] = version if version else ''
    return d


def get_template_versions(template_id: int) -> list:
    """Get all versions of a template."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM form_template_versions WHERE template_id = ? ORDER BY id", (template_id,)).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d['fields'] = json.loads(d.get('fields_json', '[]') or '[]')
        except Exception:
            d['fields'] = []
        try:
            d['layout'] = json.loads(d.get('layout_json', '{}') or '{}')
        except Exception:
            d['layout'] = {}
        try:
            d['linkage'] = json.loads(d.get('linkage_json', '[]') or '[]')
        except Exception:
            d['linkage'] = []
        result.append(d)
    return result


def get_version_by_template(template_id: int):
    """Get the current (latest published) version of a template."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM form_template_versions WHERE template_id = ? ORDER BY is_published DESC, id DESC LIMIT 1",
        (template_id,)
    ).fetchone()
    if not row:
        return None
    v = dict(row)
    try:
        v['fields'] = json.loads(v.get('fields_json', '[]') or '[]')
    except Exception:
        v['fields'] = []
    try:
        v['layout'] = json.loads(v.get('layout_json', '{}') or '{}')
    except Exception:
        v['layout'] = {}
    try:
        v['linkage'] = json.loads(v.get('linkage_json', '[]') or '[]')
    except Exception:
        v['linkage'] = []
    return v


def create_template(data: dict) -> dict:
    """Create a new form template."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    is_published = int(data.get('is_published', 1))
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO form_templates (name, category, entity_type, description, is_published, current_version, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, 'v1.0', ?, ?)",
                (data['name'], data.get('category', '年度报告'), data.get('entity_type', '企业'),
                 data.get('description', ''), is_published, now, now)
            )
            template_id = cur.lastrowid
    return get_template(template_id)


def update_template(template_id: int, data: dict) -> Optional[dict]:
    """Update a form template."""
    conn = get_connection()
    allowed = ['name', 'category', 'entity_type', 'description', 'is_published', 'current_version']
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return get_template(template_id)
    updates['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [template_id]
    with write_lock():
        with conn:
            conn.execute(f"UPDATE form_templates SET {clause} WHERE id = ?", values)
    return get_template(template_id)


def delete_template(template_id: int) -> bool:
    """Delete a form template."""
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute("DELETE FROM form_templates WHERE id = ?", (template_id,))
    return True


def create_version(template_id: int, data: dict) -> dict:
    """Create or update a version for a template (upsert by template_id + version)."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    version = data.get('version', 'v1.0')
    fields_json = json.dumps(data.get('fields', []), ensure_ascii=False)
    layout_json = json.dumps(data.get('layout', {}), ensure_ascii=False)
    linkage_json = json.dumps(data.get('linkage', []), ensure_ascii=False)
    with write_lock():
        with conn:
            row = conn.execute(
                "SELECT id, is_published FROM form_template_versions WHERE template_id = ? AND version = ?",
                (template_id, version)
            ).fetchone()

            if row:
                # Update existing version, keep its publish state
                version_id = row['id']
                conn.execute(
                    "UPDATE form_template_versions SET fields_json=?, layout_json=?, linkage_json=? WHERE id=?",
                    (fields_json, layout_json, linkage_json, version_id)
                )
            else:
                # Insert new version (default to draft)
                cur = conn.execute(
                    "INSERT INTO form_template_versions (template_id, version, fields_json, layout_json, linkage_json, is_published, created_at) "
                    "VALUES (?, ?, ?, ?, ?, 0, ?)",
                    (template_id, version, fields_json, layout_json, linkage_json, now)
                )
                version_id = cur.lastrowid
            # After updating, re-read is_published state to know the current publish status
            vrow = conn.execute(
                "SELECT is_published FROM form_template_versions WHERE id=?",
                (version_id,)
            ).fetchone()
            is_pub = vrow['is_published'] if vrow else 0

            # If this version is currently published, keep it; unpublish others
            if is_pub == 1:
                conn.execute(
                    "UPDATE form_template_versions SET is_published = 0 WHERE template_id = ? AND id != ?",
                    (template_id, version_id)
                )
            # Update template's current version
            conn.execute(
                "UPDATE form_templates SET current_version = ? WHERE id = ?",
                (version, template_id)
            )
    return {
        'id': version_id,
        'template_id': template_id,
        'version': version,
        'fields': data.get('fields', []),
        'layout': data.get('layout', {}),
        'linkage': data.get('linkage', []),
        'is_published': int(is_pub)
    }


def publish_version(template_id: int, version: str):
    """Publish a specific version of a template."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM form_template_versions WHERE template_id = ? AND version = ?",
        (template_id, version)
    ).fetchone()
    if not row:
        return None
    with write_lock():
        with conn:
            conn.execute("UPDATE form_template_versions SET is_published = 0 WHERE template_id = ?", (template_id,))
            conn.execute("UPDATE form_template_versions SET is_published = 1 WHERE template_id = ? AND version = ?", (template_id, version))
            conn.execute("UPDATE form_templates SET current_version = ? WHERE id = ?", (version, template_id))
    return get_version_by_template(template_id)


def get_draft_version_by_version_id(version_id: int):
    conn = get_connection()
    row = conn.execute("SELECT * FROM form_template_versions WHERE id = ?", (version_id,)).fetchone()
    if not row:
        return None
    v = dict(row)
    try:
        v['fields'] = json.loads(v.get('fields_json', '[]') or '[]')
    except Exception:
        v['fields'] = []
    try:
        v['layout'] = json.loads(v.get('layout_json', '{}') or '{}')
    except Exception:
        v['layout'] = {}
    try:
        v['linkage'] = json.loads(v.get('linkage_json', '[]') or '[]')
    except Exception:
        v['linkage'] = []
    return v


# ==================== AI Helpers ====================

_TYPE_MAP = {
    "text": "text", "input": "text", "文本": "text",
    "number": "number", "数字": "number", "int": "number", "float": "number",
    "amount": "amount", "金额": "amount", "price": "amount",
    "date": "date", "日期": "date", "datetime": "date", "time": "date",
    "select": "select", "下拉": "select", "radio": "select", "单选": "select",
    "checkbox": "checkbox", "multi": "checkbox", "多选": "checkbox",
    "boolean": "boolean", "bool": "boolean", "是/否": "boolean", "switch": "boolean",
    "step": "step", "steps": "step", "步骤": "step", "步骤条": "step",
    "group": "step", "section": "step", "章节": "step", "分组": "step",
    "textarea": "text",
}

_BOOL_OPTIONS = [{"label": "是", "value": "1"}, {"label": "否", "value": "0"}]


def _normalize_options(options):
    """把各种形式的 options 统一成 [{"label":..., "value":...}]。"""
    if isinstance(options, str):
        # "2 企业法人 3 事业法人" / "是,否" / "甲、乙、丙"
        text = options.strip()
        if not text:
            return []
        parts = re.split(r'[、,，;；/|\n]+|\s+(?=\d+\s)', text)
        parsed = []
        for p in parts:
            p = p.strip()
            if not p:
                continue
            m = re.match(r'^(\d+|[A-Za-z])\s+(.+)$', p)
            if m:
                parsed.append({"label": m.group(2).strip(), "value": m.group(1)})
            else:
                parsed.append({"label": p, "value": p})
        return parsed
    if not isinstance(options, list):
        return []
    result = []
    for o in options:
        if isinstance(o, dict):
            label = o.get('label', o.get('name', o.get('text', '')))
            value = o.get('value', o.get('code', label))
            if str(label).strip():
                result.append({"label": str(label), "value": str(value)})
        elif o is not None and str(o).strip():
            result.append({"label": str(o), "value": str(o)})
    return result


def _iter_balanced_json(text: str):
    """按出现顺序扫描 text，yield 所有最外层平衡的 JSON 数组/对象字符串。

    只把「从 [ 或 { 开始且括号配平」的片段视为候选，避免匹配到
    字段内部的空数组（如 "options": []）。
    """
    i, n = 0, len(text)
    pairs = {'[': ']', '{': '}'}
    while i < n:
        ch = text[i]
        if ch not in pairs:
            i += 1
            continue
        open_ch = ch
        close_ch = pairs[ch]
        depth = 0
        in_str = False
        escape = False
        for j in range(i, n):
            c = text[j]
            if in_str:
                if escape:
                    escape = False
                elif c == '\\':
                    escape = True
                elif c == '"':
                    in_str = False
                continue
            if c == '"':
                in_str = True
            elif c == open_ch:
                depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    yield text[i:j + 1]
                    i = j + 1
                    break
        else:
            # 未配平，跳过当前起点
            i += 1


def _extract_json_blocks(text: str):
    """Extract all JSON arrays/objects from free-form LLM output.

    策略：
    1. 优先解析 ```json``` 代码块
    2. 全文平衡扫描（正确跳过 "options": [] 这类内部空数组）
    3. 兜底逐行解析
    最后过滤掉空结果（[] / {}），只保留有效数据。
    """
    if not text:
        return []

    results = []

    # 1) 代码围栏
    for m in re.finditer(r'```(?:json|JSON)?\s*(.*?)```', text, re.DOTALL):
        for cand in _iter_balanced_json(m.group(1).strip()):
            try:
                results.append(json.loads(cand))
            except Exception:
                pass

    # 2) 全文平衡扫描
    if not results:
        for cand in _iter_balanced_json(text):
            try:
                obj = json.loads(cand)
            except Exception:
                continue
            # 只保留有意义的结构
            if isinstance(obj, list) or (isinstance(obj, dict) and obj.get('code')):
                results.append(obj)

    # 3) 逐行兜底
    if not results:
        for line in text.splitlines():
            line = line.strip().rstrip(',')
            if not line:
                continue
            for candidate in (line, f'[{line}]'):
                try:
                    v = json.loads(candidate)
                except Exception:
                    continue
                if isinstance(v, dict) and v.get('code'):
                    results.append(v)
                    break
                if isinstance(v, list) and v:
                    results.extend(v)
                    break

    # 过滤空结构
    return [r for r in results if r]


def _trim_to_json(text: str) -> str:
    """Trim text to a balanced JSON array or object."""
    for start_char, end_char in (('[', ']'), ('{', '}')):
        start = text.find(start_char)
        if start == -1:
            continue
        depth = 0
        for i in range(start, len(text)):
            c = text[i]
            if c == start_char:
                depth += 1
            elif c == end_char:
                depth -= 1
                if depth == 0:
                    candidate = text[start:i + 1]
                    try:
                        json.loads(candidate)
                        return candidate
                    except Exception:
                        break
    return ''


def _normalize_items(raw_items):
    """Normalize a list of raw item dicts from LLM output into standard form-item dicts.

    支持步骤条：type=step 的项作为父级，其余项的 step_parent 指向其 code，
    由前端保存时按 code → id 建立 parent_id 关联。
    """
    if not isinstance(raw_items, list):
        return []
    normalized = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        code  = item.get('code', item.get('field_code', item.get('key', '')))
        name  = item.get('name', item.get('field_name', item.get('label', '')))
        if not code or not name:
            continue
        code = str(code).strip()
        name = str(name).strip()
        type_raw = str(item.get('type', item.get('field_type', 'text'))).lower().strip()
        field_type = _TYPE_MAP.get(type_raw, 'text')
        required = bool(item.get('required', False))
        if isinstance(required, str):
            required = required.lower() in ('true', '1', 'yes', 'required', '是', '必填')
        options = _normalize_options(item.get('options', []))
        if field_type == 'boolean' and not options:
            options = list(_BOOL_OPTIONS)
        description  = item.get('description', item.get('desc', item.get('hint', '')))
        placeholder  = item.get('placeholder', item.get('tip', ''))
        category     = item.get('category', 'other')
        default_val  = item.get('default_value', item.get('default', ''))
        step_parent  = str(item.get('step', item.get('step_code', '')) or '').strip()
        normalized_item = {
            "code": code,
            "name": name,
            "field_type": field_type,
            "required": 1 if required else 0,
            "placeholder": str(placeholder or ''),
            "description": str(description or ''),
            "verification": str(item.get('verification', '') or ''),
            "options": options,
            "category": str(category or 'other'),
            "default_value": str(default_val if default_val is not None else ''),
            "step_parent": step_parent,
        }
        normalized.append(normalized_item)
    return normalized


def _parse_layout_string(html_str: str) -> str:
    """Extract HTML from an AI response string (strip ``` fences)."""
    if not html_str:
        return ""
    fenced = re.search(r'```html?\s*(.*?)```', html_str, re.DOTALL)
    if fenced:
        return fenced.group(1).strip()
    # raw <html or <div or <form
    m = re.search(r'\s*<(?:html|div|form)[\s>]', html_str)
    if m:
        return html_str[m.start():].strip()
    return html_str.strip()


def generate_layout_html(items: list, layout_pref: str = "") -> str:
    """
    Generate a Chenzhou-demo-style HTML form layout.
    Items: list of dicts with code/name/field_type/placeholder/description/required
    Returns: standalone HTML string.
    """
    def _field_html(item: dict) -> str:
        code = item.get("code", "")
        name = item.get("name", "")
        ftype = item.get("field_type", "text")
        req = item.get("required", 0)
        desc = item.get("description", "")
        ph = item.get("placeholder", "")
        required_star = '<span style="color:#ff4d4f;margin-left:4px">*</span>' if req else ""
        desc_html = f'<div style="color:#999;font-size:12px;margin-top:2px">{desc}</div>' if desc else ""
        label = f'<label style="display:block;font-size:13px;margin-bottom:4px;font-weight:500">{name}{required_star}</label>'

        if ftype in ("select",):
            options = item.get("options", [])
            opts_html = "\n".join(f'          <option value="{o}">{o}</option>' for o in options)
            input_html = (f'<select data-field="{code}" style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;'
                          f'border-radius:6px;font-size:14px;background:#fff">{opts_html or "<option>请选择</option>"}</select>')
        elif ftype == "date":
            input_html = (f'<input type="date" data-field="{code}" placeholder="{ph}"'
                          f' style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;border-radius:6px;font-size:14px"/>')
        elif ftype in ("number", "amount"):
            ftype_attr = "number"
            input_html = (f'<input type="{ftype_attr}" data-field="{code}" placeholder="{ph}"'
                          f' style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;border-radius:6px;font-size:14px"/>')
        else:  # text / textarea / checkbox / boolean
            input_html = (f'<input type="text" data-field="{code}" placeholder="{ph}"'
                          f' style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;border-radius:6px;font-size:14px"/>')
        return f'''      <div style="margin-bottom:16px">
        {label}
        {input_html}
        {desc_html}
      </div>'''

    sections = {}
    for item in items:
        cat = item.get("category", "other")
        sections.setdefault(cat, []).append(item)

    cat_labels = {
        "basic": "基本信息", "finance": "财务状况", "social_security": "社保信息",
        "tax": "税务信息", "asset": "资产信息", "other": "其他信息",
    }

    sections_html = ""
    for cat, cat_items in sections.items():
        cat_title = cat_labels.get(cat, cat)
        fields_html = "\n".join(_field_html(i) for i in cat_items)
        sections_html += f'''    <div style="margin-bottom:24px;padding-bottom:16px;border-bottom:1px solid #f0f0f0">
      <h3 style="margin:0 0 16px;font-size:15px;font-weight:600;color:#333">
        <span style="display:inline-block;width:4px;height:16px;background:#1677ff;border-radius:2px;margin-right:8px;vertical-align:middle"></span>
        {cat_title}
      </h3>
      <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:0 24px">
{fields_html}
      </div>
    </div>\n'''

    pref_note = f"<!-- AI生成偏好: {layout_pref[:60]} -->" if layout_pref else ""
    html = f'''{pref_note}
<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>企业年报填报</title></head>
<body style="background:#f5f7fa;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;margin:0;padding:24px 0">
  <div style="max-width:800px;margin:0 auto;background:#fff;border-radius:12px;padding:32px;box-shadow:0 2px 12px rgba(0,0,0,0.06)">
    <div style="text-align:center;margin-bottom:32px">
      <div style="font-size:20px;font-weight:700;color:#1a1a2e;margin-bottom:4px">企业年度数据填报</div>
      <div style="font-size:13px;color:#999">请如实填写以下信息，带 <span style="color:#ff4d4f">*</span> 为必填项</div>
    </div>
{sections_html}
    <div style="text-align:center;padding-top:8px">
      <button type="submit" style="background:#1677ff;color:#fff;border:none;padding:10px 48px;border-radius:6px;font-size:14px;cursor:pointer;letter-spacing:1px">提 交 填 报</button>
    </div>
  </div>
</body>
</html>'''
    return html


def generate_layout_from_items(items: list, title: str = "企业年度数据填报") -> str:
    """
    根据信息项生成 HTML 表单（按身份项顺序逐项渲染，连续 step 合并为步骤条）。
    规则：
      1. 按信息项顺序从上到下展示组件。
      2. 多个连续 step 项属于同一个步骤条。
      3. 子信息项必须显示在父信息项下面（缩进 + 卡片）。
      4. 每个组件独占一行。
    """
    def _field_html(item: dict) -> str:
        code = item.get("code", "")
        name = item.get("name", "")
        ftype = item.get("field_type", "text")
        req = item.get("required", 0)
        desc = item.get("description", "")
        ph = item.get("placeholder", "")
        default_val = item.get("default_value", "") or ""
        required_star = '<span style="color:#ff4d4f;margin-left:4px">*</span>' if req else ""
        desc_html = f'<div style="color:#999;font-size:12px;margin-top:2px">{desc}</div>' if desc else ""
        label = f'<label style="display:block;font-size:13px;margin-bottom:4px;font-weight:500">{name}{required_star}</label>'

        # checkbox 用 hidden + 多选 简化处理
        options = item.get("options", []) or []
        opts_normalized = []
        for o in options:
            if isinstance(o, dict):
                opts_normalized.append((str(o.get("label", "")), str(o.get("value", ""))))
            else:
                opts_normalized.append((str(o), str(o)))

        if ftype == "select":
            opts_html = "<option value=\"\">请选择</option>" + "\n".join(
                f'          <option value="{v}"{" selected" if v == default_val else ""}>{lbl}</option>'
                for lbl, v in opts_normalized
            )
            input_html = (f'<select data-field="{code}" style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;'
                          f'border-radius:6px;font-size:14px;background:#fff">{opts_html}</select>')
        elif ftype == "checkbox" and opts_normalized:
            boxes = "\n".join(
                f'          <label style="display:inline-flex;align-items:center;gap:6px;margin-right:16px;font-size:14px">'
                f'<input type="checkbox" name="{code}" value="{v}"{" checked" if v == default_val else ""}/>{lbl}</label>'
                for lbl, v in opts_normalized
            )
            input_html = f'<div style="line-height:2">{boxes}</div>'
        elif ftype == "boolean":
            checked_true = " checked" if default_val in ("true", "1") else ""
            checked_false = " checked" if default_val in ("false", "0") else ""
            input_html = (
                f'<div style="line-height:2">'
                f'<label style="margin-right:24px;font-size:14px"><input type="radio" name="{code}" value="true"{checked_true}/>是</label>'
                f'<label style="font-size:14px"><input type="radio" name="{code}" value="false"{checked_false}/>否</label>'
                f'</div>'
            )
        elif ftype == "date":
            input_html = (f'<input type="date" value="{default_val}" data-field="{code}" placeholder="{ph}"'
                          f' style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;border-radius:6px;font-size:14px"/>')
        elif ftype in ("number", "amount"):
            input_html = (f'<input type="number" value="{default_val}" data-field="{code}" placeholder="{ph}"'
                          f' style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;border-radius:6px;font-size:14px"/>')
        else:  # text / textarea
            if len(ph) > 0 or ftype in ("textarea", "editor"):
                input_html = (f'<textarea rows="3" value="{default_val}" data-field="{code}" placeholder="{ph}"'
                              f' style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;border-radius:6px;font-size:14px;resize:vertical">{default_val}</textarea>')
            else:
                input_html = (f'<input type="text" value="{default_val}" data-field="{code}" placeholder="{ph}"'
                              f' style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;border-radius:6px;font-size:14px"/>')
        # 行式（一行一个组件）
        return f'''      <div style="margin-bottom:16px">
        {label}
        {input_html}
        {desc_html}
      </div>'''

    def _step_card(step_idx: int, step_name: str, body_html: str) -> str:
        return f'''    <div style="margin-bottom:32px">
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:16px">
        <div style="width:28px;height:28px;border-radius:50%;background:#1677ff;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:600;font-size:14px">{step_idx}</div>
        <div style="font-size:16px;font-weight:600;color:#1a1a2e">{step_name}</div>
      </div>
      <div style="margin-left:14px;padding-left:24px;border-left:2px solid #e6f4ff">
{body_html}
      </div>
    </div>\n'''

    # 1) 找到所有 step 项及其子项；构造渲染平面：[ (kind, item[, parent_id]) ]
    #    kind ∈ {'step','child','normal'}；child 的 parent 必须是某 step 项 id
    step_ids = {it.get("id") for it in items if it.get("field_type") == "step"}
    rendered_ids = set()
    block = []   # 列表元素: (kind, item[, parent_id])
    for it in items:
        if it.get("field_type") == "step":
            block.append(("step", it))
            rendered_ids.add(it.get("id"))
        else:
            parent_id = it.get("parent_id")
            if parent_id in step_ids:
                block.append(("child", it, parent_id))
            else:
                block.append(("normal", it))
            rendered_ids.add(it.get("id"))

    sections_html = ""
    out = []
    step_count = 0
    in_step = False
    step_title = ""
    step_subs = []

    def close_step():
        nonlocal in_step, step_title, step_subs, step_count
        if in_step:
            step_count += 1
            body = "".join(step_subs) if step_subs else ''
            out.append(_step_card(step_count, step_title, body))
            in_step = False
            step_title = ""
            step_subs = []

    for element in block:
        if element[0] == "step":
            if in_step:
                # 在 step 内部，另一个 step：原规则是连续 step 合并为一组
                # 给已有 step 后缀新名
                step_title = step_title + " / " + element[1]["name"]
            else:
                in_step = True
                step_title = element[1]["name"]
        elif element[0] == "child":
            if in_step:
                # 在 step 中渲染子项
                step_subs.append(_field_html(element[1]))
            else:
                # 不知道为什么子项不在 step 中，当作普通项
                out.append(_field_html(element[1]))
        elif element[0] == "normal":
            close_step()
            out.append(_field_html(element[1]))
    close_step()
    sections_html = "".join(out)

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title></head>
<body style="background:#f5f7fa;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;margin:0;padding:24px 0">
  <div style="max-width:800px;margin:0 auto;background:#fff;border-radius:12px;padding:32px;box-shadow:0 2px 12px rgba(0,0,0,0.06)">
    <div style="text-align:center;margin-bottom:32px">
      <div style="font-size:20px;font-weight:700;color:#1a1a2e;margin-bottom:4px">{title}</div>
      <div style="font-size:13px;color:#999">请如实填写以下信息，带 <span style="color:#ff4d4f">*</span> 为必填项</div>
    </div>
{sections_html}
    <div style="text-align:center;padding-top:8px">
      <button type="submit" style="background:#1677ff;color:#fff;border:none;padding:10px 48px;border-radius:6px;font-size:14px;cursor:pointer;letter-spacing:1px">提 交 填 报</button>
    </div>
  </div>
</body>
</html>'''
    return html

def list_records(user_id: int, status: str = None) -> list:
    """List form records for a user."""
    conn = get_connection()
    if status:
        rows = conn.execute(
            "SELECT fr.*, ft.name as template_name FROM form_records fr JOIN form_templates ft ON fr.template_id = ft.id WHERE fr.user_id = ? AND fr.status = ? ORDER BY fr.updated_at DESC",
            (user_id, status)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT fr.*, ft.name as template_name FROM form_records fr JOIN form_templates ft ON fr.template_id = ft.id WHERE fr.user_id = ? ORDER BY fr.updated_at DESC",
            (user_id,)
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d['data'] = json.loads(d.get('data_json', '{}') or '{}')
        except Exception:
            d['data'] = {}
        result.append(d)
    return result


def get_record(record_id: int) -> Optional[dict]:
    """Get a single form record."""
    conn = get_connection()
    row = conn.execute(
        "SELECT fr.*, ft.name as template_name FROM form_records fr JOIN form_templates ft ON fr.template_id = ft.id WHERE fr.id = ?",
        (record_id,)
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d['data'] = json.loads(d.get('data_json', '{}') or '{}')
    except Exception:
        d['data'] = {}
    return d


def save_record_data(record_id: int, data: dict, progress: int = None) -> dict:
    """Save form form record data."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    data_json = json.dumps(data, ensure_ascii=False)
    with write_lock():
        with conn:
            if progress is not None:
                conn.execute("UPDATE form_records SET data_json = ?, progress = ?, updated_at = ? WHERE id = ?",
                             (data_json, progress, now, record_id))
            else:
                conn.execute("UPDATE form_records SET data_json = ?, updated_at = ? WHERE id = ?",
                             (data_json, now, record_id))
    return get_record(record_id)


def submit_record(record_id: int) -> dict:
    """Mark a form record as submitted."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute("UPDATE form_records SET status = 'submitted', progress = 100, updated_at = ? WHERE id = ?", (now, record_id))
    return get_record(record_id)


def get_filling_record(user_id: int, template_id: int) -> Optional[dict]:
    """Get an existing draft record for a user+template, or create new one."""
    init_db()
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM form_records WHERE user_id = ? AND template_id = ? AND status = 'draft' ORDER BY updated_at DESC LIMIT 1",
        (user_id, template_id)
    ).fetchone()
    if row:
        d = dict(row)
        try:
            d['data'] = json.loads(d.get('data_json', '{}') or '{}')
        except Exception:
            d['data'] = {}
        return d
    # Create new draft
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO form_records (user_id, template_id, data_json, status, progress, created_at, updated_at) "
                "VALUES (?, ?, '{}', 'draft', 0, ?, ?)",
                (user_id, template_id, now, now)
            )
            record_id = cur.lastrowid
    return {
        'id': record_id,
        'user_id': user_id,
        'template_id': template_id,
        'data': {},
        'status': 'draft',
        'progress': 0
    }
