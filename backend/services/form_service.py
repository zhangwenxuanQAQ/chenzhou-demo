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
                "INSERT INTO form_items (name, code, field_type, required, placeholder, options_json, category, verification, description, is_active, sort_order, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)",
                (data['name'], data['code'], data.get('field_type', 'text'),
                 1 if data.get('required') else 0, data.get('placeholder', ''),
                 options_json, data.get('category', '基础信息'),
                 data.get('verification', ''), data.get('description', ''),
                 data.get('sort_order', 0), now, now)
            )
            item_id = cur.lastrowid
    return get_form_item(item_id)


def update_form_item(item_id: int, data: dict) -> Optional[dict]:
    """Update an existing form item."""
    conn = get_connection()
    allowed = ['name', 'code', 'field_type', 'required', 'placeholder', 'category', 'verification', 'description', 'is_active', 'sort_order']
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
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO form_templates (name, category, entity_type, description, is_published, current_version, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, 0, 'v1.0', ?, ?)",
                (data['name'], data.get('category', '年度报告'), data.get('entity_type', '企业'),
                 data.get('description', ''), now, now)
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
    """Create a new version for a template."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    version = data.get('version', 'v1.0')
    fields_json = json.dumps(data.get('fields', []), ensure_ascii=False)
    layout_json = json.dumps(data.get('layout', {}), ensure_ascii=False)
    linkage_json = json.dumps(data.get('linkage', []), ensure_ascii=False)
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO form_template_versions (template_id, version, fields_json, layout_json, linkage_json, is_published, created_at) "
                "VALUES (?, ?, ?, ?, ?, 0, ?)",
                (template_id, version, fields_json, layout_json, linkage_json, now)
            )
            version_id = cur.lastrowid
            # Unpublish all previous versions
            conn.execute("UPDATE form_template_versions SET is_published = 0 WHERE template_id = ? AND id != ?", (template_id, version_id))
            # Update template's current version
            conn.execute("UPDATE form_templates SET current_version = ? WHERE id = ?", (version, template_id))
    return {
        'id': version_id,
        'template_id': template_id,
        'version': version,
        'fields': data.get('fields', []),
        'layout': data.get('layout', {}),
        'linkage': data.get('linkage', []),
        'is_published': 0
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
    "select": "select", "下拉": "select", "radio": "select",
    "checkbox": "boolean", "multi": "boolean", "多选": "boolean",
    "boolean": "boolean", "bool": "boolean", "是/否": "boolean",
    "textarea": "text", "text": "text",
}


def _extract_json_blocks(text: str):
    """Extract all JSON arrays/strings from free-form LLM output (balanced-brace scan)."""
    results = []
    for m in re.finditer(r'```(?:json)?\s*(.*?)```', text, re.DOTALL):
        block = m.group(1).strip()
        trimmed = _trim_to_json(block)
        if trimmed:
            try:
                results.append(json.loads(trimmed))
            except Exception:
                pass
    for m in re.finditer(r'\[[^\s\[]*\]', text, re.DOTALL):
        raw = m.group(0)
        if raw and raw not in [json.dumps(r) for r in results]:
            try:
                results.append(json.loads(raw))
            except Exception:
                pass
    for m in re.finditer(r'[{][\s\S]*[}]', text):
        raw = m.group(0)
        trimmed = _trim_to_json(raw)
        if trimmed:
            try:
                obj = json.loads(trimmed)
                if isinstance(obj, list) or (isinstance(obj, dict) and "code" in obj):
                    if obj not in results:
                        results.append(obj)
            except Exception:
                pass
    # last-resort: JSON LINES
    if not results:
        for line in text.splitlines():
            line = line.strip().rstrip(',')
            if not line:
                continue
            for candidate in (line, f'[{line}]'):
                try:
                    v = json.loads(candidate)
                    if isinstance(v, dict) and "code" in v:
                        results.append(v)
                        break
                    if isinstance(v, list):
                        results.extend(v)
                        break
                except Exception:
                    continue
    return results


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
    """Normalize a list of raw item dicts from LLM output into standard form-item dicts."""
    if not isinstance(raw_items, list):
        raw_items = raw_items if isinstance(raw_items, list) else []
    normalized = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        code  = item.get('code', item.get('field_code', item.get('key', '')))
        name  = item.get('name', item.get('field_name', item.get('label', '')))
        if not code or not name:
            continue
        type_raw = str(item.get('type', item.get('field_type', 'text'))).lower().strip()
        field_type = _TYPE_MAP.get(type_raw, 'text')
        required = bool(item.get('required', False))
        if isinstance(required, str):
            required = required.lower() in ('true', '1', 'yes', 'required')
        options = item.get('options', [])
        if isinstance(options, str):
            try:
                options = json.loads(options)
            except Exception:
                options = []
        verification = item.get('verification', item.get('rule', ''))
        description  = item.get('description', item.get('desc', item.get('hint', '')))
        placeholder  = item.get('placeholder', item.get('tip', ''))
        category     = item.get('category', 'other')
        normalized_item = {
            "code": str(code),
            "name": str(name),
            "field_type": field_type,
            "required": 1 if required else 0,
            "placeholder": str(placeholder),
            "description": str(description),
            "verification": str(verification),
            "options": options if isinstance(options, list) else [],
            "category": str(category),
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


# ==================== Form Records ====================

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
