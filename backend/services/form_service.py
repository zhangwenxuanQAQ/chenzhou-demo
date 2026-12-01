"""
Form service - form items, templates, versions, records
"""
import json
import re
import sqlite3
from datetime import datetime
from typing import Optional, List

from database import get_connection, write_lock, init_db


# ==================== 信息项「是否公示」 ====================
PUBLICITY_PUBLIC = '公示'
PUBLICITY_HIDDEN = '不公示'
PUBLICITY_OPTIONAL = '自行选择'
PUBLICITY_CHOICES = (PUBLICITY_PUBLIC, PUBLICITY_HIDDEN, PUBLICITY_OPTIONAL)
DEFAULT_PUBLICITY = PUBLICITY_PUBLIC


def normalize_publicity(value) -> str:
    """把任意输入收敛到三个合法值，空值/非法值一律回落默认「公示」。"""
    text = str(value or '').strip()
    return text if text in PUBLICITY_CHOICES else DEFAULT_PUBLICITY


def is_public_item(field: dict, data: dict) -> bool:
    """判断某个信息项是否应出现在「查看完整年报 / 下载文件」中。

    - 公示：始终显示
    - 不公示：始终隐藏
    - 自行选择：按填报页开关值决定，``{code}__public`` 为 '0' 时隐藏；
      未记录开关（历史数据）时默认按公示处理。
    """
    publicity = normalize_publicity((field or {}).get('publicity'))
    if publicity == PUBLICITY_HIDDEN:
        return False
    if publicity == PUBLICITY_OPTIONAL:
        code = (field or {}).get('code') or ''
        return str((data or {}).get(f'{code}__public', '1')) != '0'
    return True


# ==================== Form Items ====================

def list_form_items(category: str = None, template_id: int = None, keyword: str = None) -> list:
    """List form items, optionally filtered by category / template / keyword.

    keyword 由服务端按名称、编码模糊匹配，供管理端信息项列表搜索使用。
    命中项若为步骤或其子项，会一并带回对应父/子项，保证前端树形结构完整。
    """
    init_db()
    conn = get_connection()
    where = []
    params = []
    if template_id is not None:
        where.append("template_id = ?")
        params.append(template_id)
    if category:
        where.append("category = ?")
        params.append(category)
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    rows = conn.execute(f"SELECT * FROM form_items{where_sql} ORDER BY sort_order, id", params).fetchall()
    items = [dict(r) for r in rows]

    # 多个词按空格拆分，需同时命中名称或编码（对应搜索栏的「按名称 + 按编码」）
    terms = [t for t in (keyword or '').strip().lower().split() if t]
    if terms:
        matched = [d for d in items
                   if all(t in (d.get('name') or '').lower()
                          or t in (d.get('code') or '').lower() for t in terms)]
        ids = {d['id'] for d in matched}
        by_id = {d['id']: d for d in items}
        for d in matched:
            if d.get('field_type') == 'step':
                # 步骤命中：带出该步骤下的子项，便于查看整组内容
                for child in items:
                    if child.get('parent_id') == d['id']:
                        ids.add(child['id'])
            else:
                # 子项命中：只补父步骤保持层级，不带出无关的兄弟项
                pid = d.get('parent_id')
                if pid and pid in by_id:
                    ids.add(pid)
        items = [d for d in items if d['id'] in ids]

    result = []
    for d in items:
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
                "INSERT INTO form_items (name, code, field_type, required, placeholder, default_value, options_json, category, verification, validation_rule, description, parent_id, template_id, is_active, publicity, sort_order, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)",
                (data['name'], data['code'], data.get('field_type', 'text'),
                 1 if data.get('required') else 0, data.get('placeholder', ''),
                 data.get('default_value', ''),
                 options_json, data.get('category', '基础信息'),
                 data.get('verification', ''), data.get('validation_rule', ''),
                 data.get('description', ''),
                 data.get('parent_id'),
                 data.get('template_id'),
                 normalize_publicity(data.get('publicity')),
                 data.get('sort_order', 0), now, now)
            )
            item_id = cur.lastrowid
    return get_form_item(item_id)


def update_form_item(item_id: int, data: dict) -> Optional[dict]:
    """Update an existing form item."""
    conn = get_connection()
    allowed = ['name', 'code', 'field_type', 'required', 'placeholder', 'default_value', 'category', 'verification', 'validation_rule', 'description', 'parent_id', 'is_active', 'publicity', 'sort_order']
    if 'options' in data and isinstance(data['options'], list):
        data['options_json'] = json.dumps(data['options'], ensure_ascii=False)
        del data['options']
    if 'required' in data:
        data['required'] = 1 if data['required'] else 0
    if 'publicity' in data:
        data['publicity'] = normalize_publicity(data['publicity'])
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


def _safe_delete_with_fk_cleanup(conn, table: str, where: str, args: list) -> None:
    """按"先子后父"的拓扑顺序删除，并用 FK 关闭兜底绕开失效 FK。

    根因：SQLite 删除父行时会扫描所有引用该表的 FK 子表。
    子表的 ``REFERENCES`` 指向已被 DROP 的旧表（如 ``_bots_bak``、
    ``_chat_sessions_bak``）时，即使 ``PRAGMA foreign_keys=OFF`` 也会
    抛 ``no such table``。
    做法：子表节点拓扑序（深→浅） → 逐层删子表 → 最后删父表；任一步失败再关 FK 重试。
    """
    # 1) 找出所有"引用本表的子表"
    child_tables: List[str] = []
    for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        name = row[0]
        if not name or name.startswith('sqlite_'):
            continue
        try:
            fks = conn.execute(f'PRAGMA foreign_key_list("{name}")').fetchall()
        except sqlite3.OperationalError:
            continue
        if any(f[2] == table for f in fks):
            child_tables.append(name)

    # 2) 拓扑排序（深→浅）
    order: List[str] = []
    visited, temp = set(), set()

    def _topo(t: str):
        if t in visited or t in temp:
            return
        temp.add(t)
        try:
            fks = conn.execute(f'PRAGMA foreign_key_list("{t}")').fetchall()
        except sqlite3.OperationalError:
            fks = []
        for f in fks:
            parent = f[2]
            if parent and not parent.startswith('sqlite_'):
                _topo(parent)
        temp.discard(t)
        visited.add(t)
        order.append(t)

    for t in child_tables:
        _topo(t)
    order.reverse()  # 深→浅，子表先删

    # 3) 逐层删除子表数据（失效 FK 兜底）
    for t in order:
        try:
            cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
            fks = conn.execute(f'PRAGMA foreign_key_list("{t}")').fetchall()
        except sqlite3.OperationalError:
            continue
        ref_cols = [f[3] for f in fks if f[2] == table and f[3] in cols]
        if not ref_cols:
            continue
        for col in ref_cols:
            try:
                conn.execute(
                    f'DELETE FROM "{t}" WHERE "{col}" IN (SELECT id FROM "{table}" WHERE {where})',
                    args
                )
            except sqlite3.OperationalError:
                # 子表自身被其它失效 FK 污染（如 chat_sessions 自引用）→ 关 FK 重跑
                try:
                    conn.execute("PRAGMA foreign_keys=OFF")
                    try:
                        conn.execute(
                            f'DELETE FROM "{t}" WHERE "{col}" IN (SELECT id FROM "{table}" WHERE {where})',
                            args
                        )
                    finally:
                        conn.execute("PRAGMA foreign_keys=ON")
                except sqlite3.OperationalError:
                    continue

    # 4) 删父表自身（同样带 FK 关闭兜底）
    try:
        conn.execute(f'DELETE FROM "{table}" WHERE {where}', args)
    except sqlite3.OperationalError:
        try:
            conn.execute("PRAGMA foreign_keys=OFF")
            try:
                conn.execute(f'DELETE FROM "{table}" WHERE {where}', args)
            finally:
                conn.execute("PRAGMA foreign_keys=ON")
        except sqlite3.OperationalError:
            pass

def list_templates(entity_type: str = None, keyword: str = None) -> list:
    """List all form templates（含 current_version 字符串版本号）。

    keyword 由服务端模糊匹配名称/说明/分类/主体类型，供管理端列表搜索使用。
    """
    init_db()
    conn = get_connection()
    clauses, args = [], []
    if entity_type:
        clauses.append("entity_type = ?")
        args.append(entity_type)
    kw = (keyword or '').strip()
    if kw:
        # 转义 LIKE 通配符，避免用户输入 % / _ 时变成无意义的全量匹配
        escaped = kw.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        like = f"%{escaped}%"
        clauses.append(
            "(name LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\' "
            "OR category LIKE ? ESCAPE '\\' OR entity_type LIKE ? ESCAPE '\\')"
        )
        args.extend([like] * 4)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = conn.execute("SELECT * FROM form_templates" + where + " ORDER BY id", args).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        # 版本号已存于模板 current_version 列（publish_version 写入）
        d['current_version'] = d.get('current_version') or ''
        # 附带已发布信息项数量（便于前端展示「N 项」）
        try:
            v = get_version_by_template(d['id'])
            d['field_count'] = len(v.get('fields', [])) if v else 0
        except Exception:
            d['field_count'] = 0
        result.append(d)
    return result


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
        # 演示端以最新信息项为准：管理端改过的必填/名称/选项等立即反映到版本字段
        d['fields'] = _latest_fields_from_items(template_id, d.get('fields') or [])
        result.append(d)
    return result


def _version_overlap_ratio(v: dict) -> float:
    """fields 的 code 集合与 layout html 中 data-field 码的重合度（0~1）。"""
    fields = v.get('fields') or []
    html = ''
    layout = v.get('layout')
    if isinstance(layout, dict):
        html = layout.get('html', '') or ''
    if not html:
        return 0.0
    codes = {f.get('code') for f in fields if f.get('code')}
    html_codes = set(re.findall(r'data-field="([^"]+)"', html))
    if not codes or not html_codes:
        return 0.0
    return len(codes & html_codes) / max(len(codes), len(html_codes))


def _load_version_fields(v: dict):
    """解析 fields / layout / linkage（原地修改 dict 并返回）。"""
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


def _latest_fields_from_items(template_id: int, snapshot_fields: list) -> list:
    """以 form_items 表的最新信息项为准，重建版本快照的 fields。

    管理端在「表单模板」里修改信息项（必填、名称、类型、选项、所属步骤等）时
    只写入 form_items；而演示端报告填写页、报告助手、QA 上下文读取的是发布版本
    fields_json 快照。这里在读取版本时按最新信息项重建字段，保证创建/打开报告
    始终使用最新信息项，而不是发布当时冻结的旧值。

    - 以 form_items（sort_order / id）为权威顺序与集合，自动纳入新增项、剔除删项；
    - 保留快照中同 id/code 字段的扩展元数据（如 group）；
    - 该模板未绑定任何信息项时退回原快照，兼容旧模板。
    """
    try:
        items = list_form_items(template_id=template_id)
    except Exception:
        return snapshot_fields
    if not items:
        return snapshot_fields
    snap = snapshot_fields or []
    old_by_id = {f.get('id'): f for f in snap
                 if isinstance(f, dict) and f.get('id') is not None}
    old_by_code = {f.get('code'): f for f in snap
                   if isinstance(f, dict) and f.get('code')}
    merged = []
    for it in items:
        old = old_by_id.get(it.get('id')) or old_by_code.get(it.get('code')) or {}
        f = dict(old)
        f.update({
            'id': it.get('id'),
            'code': it.get('code') or f.get('code') or '',
            'name': it.get('name') or f.get('name') or '',
            'field_type': it.get('field_type') or f.get('field_type') or 'text',
            'required': 1 if it.get('required') else 0,
            'options': it.get('options') or [],
            'parent_id': it.get('parent_id'),
            'placeholder': (it.get('placeholder') if it.get('placeholder') is not None
                            else f.get('placeholder', '')),
            'description': (it.get('description') if it.get('description') is not None
                            else f.get('description', '')),
            'verification': (it.get('verification') if it.get('verification') is not None
                             else f.get('verification', '')),
            'validation_rule': (it.get('validation_rule') if it.get('validation_rule') is not None
                                else f.get('validation_rule', '')),
            # 是否公示：随最新信息项同步到版本快照，供填报页开关与年报过滤使用
            'publicity': normalize_publicity(it.get('publicity')),
        })
        merged.append(f)
    return merged


def get_version_by_template(template_id: int):
    """Get the current (latest published) version of a template.

    若同一模板存在多个 ``is_published=1`` 的残量版本（历史上发布逻辑未做互斥
    清发），按 "fields 码与 layout html 中 data-field 码重合度" 排序取最优；
    一枚重合度 >= 0.5 才会采用，否则退化为最新的已发布 version。
    """
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM form_template_versions WHERE template_id = ? "
        "ORDER BY is_published DESC, id DESC",
        (template_id,)
    ).fetchall()
    if not rows:
        return None

    parsed = [_load_version_fields(dict(r)) for r in rows]
    published = [v for v in parsed if v.get('is_published')]
    if not published:
        published = parsed  # 无 published 则取最新一条

    if len(published) == 1:
        chosen = published[0]
    else:
        # 多个 published：选 fields 与 html 重叠度最高的（重合 >= 0.5 才用），
        # 否则退回最新 id（保持向后兼容）。
        best, best_ratio = published[-1], -1.0
        for v in published:
            r = _version_overlap_ratio(v)
            if r > best_ratio:
                best, best_ratio = v, r
        chosen = best if best_ratio >= 0.5 else max(published, key=lambda x: x['id'])

    # 演示端以最新信息项为准：管理端修改信息项后无需重新发布版本即可生效
    chosen['fields'] = _latest_fields_from_items(template_id, chosen.get('fields') or [])
    return chosen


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
    """Delete a form template and all its related data.

    删除链路（按外键依赖顺序）：
      chat_messages → chat_sessions → form_records → form_template_versions → form_templates
    临时关闭 FK 约束绕过历史遗留的失效外键引用（如 _chat_sessions_bak）。
    """
    conn = get_connection()
    with write_lock():
        conn.execute("PRAGMA foreign_keys=OFF")
        try:
            with conn:
                # 1) 查出本模板的所有填报记录 id
                record_ids = [r[0] for r in conn.execute(
                    "SELECT id FROM form_records WHERE template_id = ?", (template_id,)
                ).fetchall()]

                # 2) 删除引用这些记录的聊天数据（chat_messages → chat_sessions）
                if record_ids:
                    ph = ','.join('?' * len(record_ids))
                    conn.execute(
                        f"DELETE FROM chat_messages WHERE session_id IN "
                        f"(SELECT id FROM chat_sessions WHERE form_record_id IN ({ph}))",
                        record_ids
                    )
                    conn.execute(
                        f"DELETE FROM chat_sessions WHERE form_record_id IN ({ph})",
                        record_ids
                    )

                # 3) 删除填报记录
                conn.execute("DELETE FROM form_records WHERE template_id = ?", (template_id,))

                # 4) 删除模板版本
                conn.execute("DELETE FROM form_template_versions WHERE template_id = ?", (template_id,))

                # 5) 删除模板本身
                conn.execute("DELETE FROM form_templates WHERE id = ?", (template_id,))
        finally:
            conn.execute("PRAGMA foreign_keys=ON")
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
            # 兼容 {label,value} 对象与历史字符串选项，避免把对象直接拼进 HTML
            options = _normalize_options(item.get("options", []))
            opts_html = "\n".join(
                f'          <option value="{o["value"]}">{o["label"]}</option>' for o in options)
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
<body style="background:#fff;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;margin:0;padding:24px 0">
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


def build_rules_script(linkage: list = None) -> str:
    """
    生成「规则联动」脚本（<script id="form-rules-script">…</script>）。
    只负责触发逻辑，不含布局，便于在布局不变的情况下单独替换。
    规则字段: trigger_field / trigger_value / target_field / action(show|hide|set_value) / value
    """
    rules_json = json.dumps([{
        'trigger_field': r.get('trigger_field', ''),
        'trigger_value': r.get('trigger_value', ''),
        'target_field': r.get('target_field', ''),
        'action': r.get('action', ''),
        'value': r.get('value', ''),
    } for r in (linkage or [])
        if r.get('trigger_field') and r.get('target_field') and r.get('action')], ensure_ascii=False)

    return f'''<script id="form-rules-script">
(function(){{
  var RULES = {rules_json};
  // 登录用户信息：由父页面注入 window.__FORM_USER__，子 iframe 通过 parent 读取。
  // 支持以 USER. 开头的触发字段，例如 USER.companyTypeKey / USER.unified_credit_code。
  function currentUser() {{
    var u = {{}};
    try {{ u = window.__FORM_USER__ || (window.parent && window.parent.__FORM_USER__) || {{}}; }} catch (e) {{}}
    return u;
  }}
  function getUserValue(path) {{
    var u = currentUser();
    if (u.custom_fields && typeof u.custom_fields === 'string') {{
      try {{ u = Object.assign({{}}, JSON.parse(u.custom_fields), u); }} catch (e) {{}}
    }}
    var parts = String(path || '').replace(/^USER\\./, '').split('.');
    var v = u;
    for (var i = 0; i < parts.length && v != null; i++) v = v[parts[i]];
    return v == null ? '' : String(v);
  }}
  function getFieldRow(code) {{
    return document.querySelector('[data-field-row="' + code + '"]');
  }}
  function getFieldValue(code) {{
    var row = getFieldRow(code);
    if (!row) return '';
    var nodes = row.querySelectorAll('[data-field="' + code + '"], [name="' + code + '"]');
    if (!nodes.length) return '';
    var first = nodes[0];
    if (first.type === 'radio') {{
      var checked = row.querySelector('input[name="' + code + '"]:checked');
      return checked ? checked.value : '';
    }}
    if (first.type === 'checkbox') {{
      var vals = [];
      row.querySelectorAll('input[name="' + code + '"]:checked').forEach(function(c) {{ vals.push(c.value); }});
      return vals.join(',');
    }}
    return first.value || '';
  }}
  function setFieldValue(code, val) {{
    var row = getFieldRow(code);
    if (!row) return;
    var nodes = row.querySelectorAll('[data-field="' + code + '"], [name="' + code + '"]');
    if (!nodes.length) return;
    var first = nodes[0];
    if (first.type === 'radio') {{
      row.querySelectorAll('input[name="' + code + '"]').forEach(function(n) {{ n.checked = (n.value === val); }});
    }} else if (first.type === 'checkbox') {{
      var arr = String(val || '').split(',');
      row.querySelectorAll('input[name="' + code + '"]').forEach(function(n) {{ n.checked = arr.indexOf(n.value) >= 0; }});
    }} else if (first.tagName === 'SELECT') {{
      first.value = val || '';
    }} else {{
      first.value = val || '';
    }}
    first.dispatchEvent(new Event('input', {{ bubbles: true }}));
  }}
  function applyRules(triggerCode) {{
    // USER.* 触发项从登录用户信息取值，其余从表单字段取值
    var current = triggerCode.indexOf('USER.') === 0
      ? getUserValue(triggerCode) : getFieldValue(triggerCode);
    RULES.forEach(function(r) {{
      if (r.trigger_field !== triggerCode) return;
      var tv = String(r.trigger_value == null ? '' : r.trigger_value);
      var allowed = tv.split(',').map(function(s) {{ return s.trim(); }}).filter(Boolean);
      // 多个触发值：任一命中即触发（用于企业类型分组适配）
      var hit = allowed.length
        ? allowed.indexOf(String(current)) >= 0
        : String(current) !== '';
      if (r.action === 'set_value') {{
        if (!hit) return;
        var val = String(r.value || '').replace(/\\$\\{{USER\\.([^}}]+)\\}}/g,
          function(_, key) {{ return getUserValue('USER.' + key); }});
        setFieldValue(r.target_field, val);
        return;
      }}
      var row = getFieldRow(r.target_field);
      if (!row) return;
      var hide = r.action === 'show' ? !hit : hit;
      if (hide) {{
        row.style.display = 'none';
        row.setAttribute('data-hidden', '1');
      }} else {{
        row.removeAttribute('data-hidden');
        // step-pane 的显示由步骤导航控制，规则只负责隐藏不适用的分组
        if (!row.classList || !row.classList.contains('step-pane')) row.style.display = '';
      }}
    }});
  }}
  function evaluateAll() {{
    var codes = {{}};
    RULES.forEach(function(r) {{ codes[r.trigger_field] = 1; }});
    Object.keys(codes).forEach(function(c) {{ applyRules(c); }});
  }}
  document.addEventListener('input', function(e) {{
    var trg = e.target.getAttribute('data-field') || e.target.getAttribute('name');
    if (trg) applyRules(trg);
  }});
  document.addEventListener('change', function(e) {{
    var trg = e.target.getAttribute('data-field') || e.target.getAttribute('name');
    if (trg) applyRules(trg);
  }});
  // 初始评估（含默认值命中）+ iframe 重新载入
  if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', evaluateAll);
  }} else {{
    evaluateAll();
  }}
}})();
</script>'''


def _build_step_nav_script() -> str:
    """生成「步骤导航 + 必填校验 + 提交」脚本。

    校验逻辑：
      - 必填项行用 data-required="1" 标记（与 [data-field-row="code"] 同级）。
      - 收集可见的必填行；任一为空 → 切到该步骤并 toast 提示字段名。
      - 点击「提交填报」（data-submit="true"）时，先做必填校验；通过后再触发 onsubmit。
      - 没有步骤条时，「提交填报」按钮（data-step-next="0" data-last="true"）同样走同一校验。
    """
    return '''<script id="form-step-nav-script">
(function(){
  function getFieldValue(code){
    var row = document.querySelector('[data-field-row="' + code + '"]');
    if (!row) return '';
    var r = row.style.display !== 'none';
    if (row.getAttribute('data-hidden') == '1') r = false;
    if (!r) return '';
    var sel = document.querySelector('[data-field="' + code + '"]');
    if (!sel) return '';
    if (sel.type === 'radio') {
      var g = document.querySelectorAll('input[type="radio"][name="' + code + '"]');
      for (var i = 0; i < g.length; i++) if (g[i].checked) return g[i].value;
      return '';
    }
    if (sel.tagName === 'SELECT' || sel.tagName === 'TEXTAREA') return sel.value;
    if (sel.type === 'checkbox') {
      var arr = [];
      var boxes = document.querySelectorAll('input[type="checkbox"][name="' + code + '"]');
      boxes.forEach(function(b){ if (b.checked) arr.push(b.value); });
      return arr.join(',');
    }
    return sel.value;
  }

  function buildMessage(name, row){
    var inputEl = row.querySelector('[data-field]');
    var anyInput = (inputEl && inputEl.type !== 'checkbox') ? inputEl
                 : (row.querySelector('input[type="text"], textarea, select, input[type="number"], input[type="date"], input[type="radio"]'));
    if (anyInput) {
      try { anyInput.focus(); } catch(e){}
      anyInput.style.borderColor = '#ff4d4f';
      anyInput.style.boxShadow = '0 0 0 2px rgba(255,77,79,0.15)';
      setTimeout(function(){
        try{ anyInput.style.borderColor = ''; anyInput.style.boxShadow = ''; }catch(e){}
      }, 3000);
    }
    var oldTip = row.querySelector('.required-tip');
    if (oldTip) oldTip.remove();
    var tip = document.createElement('div');
    tip.className = 'required-tip';
    tip.textContent = name + ' 为必填项，请填写';
    tip.style.cssText = 'color:#ff4d4f;font-size:12px;margin-top:4px';
    row.appendChild(tip);
    if (typeof showToast === 'function') showToast(name + ' 为必填项，请填写');
  }

  function showToast(msg){
    var t = document.createElement('div');
    t.textContent = msg;
    t.style.cssText = 'position:fixed;top:20px;left:50%;transform:translateX(-50%);background:#fff2e8;border:1px solid #ffd8bf;padding:10px 18px;border-radius:6px;box-shadow:0 4px 16px rgba(0,0,0,0.12);z-index:9999;font-size:14px';
    document.body.appendChild(t);
    setTimeout(function(){
      t.style.transition = 'opacity 0.3s'; t.style.opacity = '0';
      setTimeout(function(){ if (t.parentNode) t.parentNode.removeChild(t); }, 300);
    }, 1600);
  }

  function validateVisible(){
    // 仅校验当前可见的 step-pane（或无 step 时全部）
    var currentPaneEl = null;
    var panes = document.querySelectorAll('.step-pane');
    if (panes.length > 0) {
      panes.forEach(function(p){
        if (p.style.display !== 'none') currentPaneEl = p;
      });
    }
    var scopeEl = currentPaneEl || document;
    var seen = {};
    var res = [];
    scopeEl.querySelectorAll('[data-field-row][data-required="1"]').forEach(function(row){
      var code = row.getAttribute('data-field-row');
      if (seen[code]) return; seen[code] = 1;
      if (row.getAttribute('data-hidden') == '1') return;
      var v = getFieldValue(code);
      if (v === '' || v === null || v === undefined || String(v).trim() === '') {
        var name = '';
        var lab = row.querySelector('label');
        if (lab) name = lab.textContent.replace(/\\s*[*：:].*$/g, '').trim();
        res.push({ row: row, code: code, name: name });
      }
    });
    return res;
  }

  function submit(){
    var missing = validateVisible();
    if (missing.length > 0) {
      missing.forEach(function(m){ buildMessage(m.name, m.row); });
      return false;
    }
    var w = window;
    w.dispatchEvent(new Event('form-submit'));
    if (w.parent && w.parent !== w) {
      w.parent.postMessage({ type: 'form-submitted' }, '*');
    }
    setTimeout(function(){
      var onSub = w.__onSubmitForm;
      if (typeof onSub === 'function') { try { onSub(); } catch(e){} }
      else if (typeof window !== 'undefined') window.alert('表单校验通过，提交成功！（演示）');
    }, 30);
    return true;
  }

  function showStep(i){
    document.querySelectorAll('.step-pane').forEach(function(el){
      el.style.display = (el.getAttribute('data-step-idx') == String(i)) ? '' : 'none';
    });
    document.querySelectorAll('[data-step-tab]').forEach(function(el){
      const active = el.getAttribute('data-step-tab') == String(i);
      el.style.color = active ? '#1677ff' : '#595959';
      el.style.fontWeight = active ? '600' : '500';
      el.style.borderBottom = '2px solid ' + (active ? '#1677ff' : 'transparent');
      const dot = el.querySelector('span');
      if (dot) dot.style.background = active ? '#1677ff' : '#d9d9d9';
    });
  }

  document.addEventListener('click', function(e){
    var next = e.target.closest('[data-step-next]');
    if (next) {
      var idx = parseInt(next.getAttribute('data-step-next'),10);
      var last = next.hasAttribute('data-last') && next.getAttribute('data-last') !== 'false';
      if (last) { submit(); return; }
      // 下一步不校验必填，仅切换步骤
      showStep(idx + 1);
      return;
    }
    var prev = e.target.closest('[data-step-prev]');
    if (prev) {
      var i2 = parseInt(prev.getAttribute('data-step-prev'),10);
      if (i2 > 1) showStep(i2 - 1);
      return;
    }
    var tab = e.target.closest('[data-step-tab]');
    if (tab) {
      var ti = parseInt(tab.getAttribute('data-step-tab'),10);
      if (ti > 1) {
        // 跳步点击 Tab 不校验，直接显示
      }
      showStep(ti);
    }
  });

  // ── 不自动跳步：必填校验只在「提交填报」时执行 ──
  function maybeAutoNext(){
  }

  document.addEventListener('input', function(e){ maybeAutoNext(); });
  document.addEventListener('change', function(e){ maybeAutoNext(); });

  function validateInPane(idx){
    var res = [];
    var pane = null;
    document.querySelectorAll('.step-pane').forEach(function(el){
      if (el.getAttribute('data-step-idx') == String(idx)) pane = el;
    });
    if (!pane) return validateVisible();
    pane.querySelectorAll('[data-field-row][data-required="1"]').forEach(function(row){
      var code = row.getAttribute('data-field-row');
      if (row.getAttribute('data-hidden') == '1') return;
      var v = getFieldValue(code);
      if (v === '' || v === null || v === undefined || String(v).trim() === '') {
        var name = '';
        var lab = row.querySelector('label');
        if (lab) name = lab.textContent.replace(/\\s*[*：:].*$/g, '').trim();
        res.push({ row: row, code: code, name: name });
      }
    });
    return res;
  }
})();
</script>'''


def apply_html_edits(html: str, pairs: list) -> str:
    """
    按顺序应用 AI 输出的 [old, new] 替换对。
    old 过长（>300字）时回退到后缀/前缀模糊匹配，避免转义漂移。
    返回 (html, applied, total)。
    """
    applied = 0
    for pair in (pairs or []):
        if not isinstance(pair, (list, tuple)) or len(pair) < 2:
            continue
        old, new = pair[0], pair[1]
        if old is None or new is None:
            continue
        old, new = str(old), str(new)
        if not old:
            continue
        if old in html:
            html = html.replace(old, new, 1)
            applied += 1
            continue
        key = old[-120:] if len(old) > 120 else old
        idx = html.rfind(key)
        if idx >= 0:
            start = max(0, idx - (len(old) - len(key)))
            html = html[:start] + new + html[idx + len(key):]
            applied += 1
    return html, applied, len(pairs or [])


_RULES_SCRIPT_RE = re.compile(r'<script id="form-rules-script">.*?</script>', re.S)
_LEGACY_COMBINED_RE = re.compile(r'<script>(?:(?!</script>).)*?\b(?:const|var)\s+RULES\s*=.*?</script>', re.S)

# 表单与父窗口（智能填报页）的通信桥接脚本：
# - 收集 [data-field] 输入变更，postMessage 上报 {type:'form-value'}
# - 监听 {type:'form-set-value'} 外部联动填充
FORM_BRIDGE_SCRIPT = '''<script>
(function(){
  function postChange(el){
    if(!el) return;
    var code = el.getAttribute('data-field');
    if(!code) return;
    try{ window.parent.postMessage({type:'form-value', code: code, value: el.value}, '*'); }catch(e){}
  }
  document.addEventListener('input', function(e){
    var el = e.target;
    if(el && el.getAttribute && el.hasAttribute('data-field')) postChange(el);
  });
  // select / checkbox / radio / date 触发 change 与 input 都可能
  document.addEventListener('change', function(e){
    var el = e.target;
    if(el && el.getAttribute && el.hasAttribute('data-field')) postChange(el);
  });
  // 恢复已有值：DOM 就绪后执行
  setTimeout(function(){
    var DATA = {};
    try{ DATA = window.parent.__FORM_DATA__ || {}; }catch(e){}
    var HIGHLIGHT = [];
    try{ HIGHLIGHT = window.parent.__BACKFILL_CODES__ || []; }catch(e){}
    Object.keys(DATA).forEach(function(code){
      var el = document.querySelector('[data-field="'+code+'"]');
      if(el && DATA[code] !== '' && DATA[code] != null){ el.value = DATA[code]; }
    });
    // 高亮：历史回填的字段集合
    if (HIGHLIGHT && HIGHLIGHT.length) {
      HIGHLIGHT.forEach(function(code){
        var el = document.querySelector('[data-field="'+code+'"]');
        if (el && el.classList) el.classList.add('form-fill-highlight');
      });
      var s = document.createElement('style');
      s.textContent = '.form-fill-highlight{background:#fffbe6 !important; border-color:#faad14 !important; box-shadow:0 0 0 2px rgba(250,173,20,.25) !important;}';
      (document.head || document.documentElement).appendChild(s);
    }
  }, 0);
  // 外部联动填充（AI 自动填报）
  window.addEventListener('message', function(e){
    var d = e && e.data;
    if(d && d.type === 'form-set-value' && d.code){
      console.log('[form-bridge] form-set-value', d.code, d.value);
      var el = document.querySelector('[data-field="'+d.code+'"]');
      if(!el){ console.warn('[form-bridge] no element for', d.code); return; }
      if(!el.dataset._bridgeInit){
        console.log('[form-bridge] below:', el.outerHTML.substring(0,200));
        el.dataset._bridgeInit = '1';
      }
      var targetValue = (d.value == null ? '' : String(d.value)).trim();
      var proto;
      if(el.tagName === 'SELECT') proto = HTMLSelectElement.prototype;
      else if(el.tagName === 'TEXTAREA') proto = HTMLTextAreaElement.prototype;
      else proto = HTMLInputElement.prototype;
      // 下拉框：优先按 option.value 匹配；若全是 label 没有 value（种子数据
      // 常见情况），退化为按 option text 匹配，再把 select 强制置为
      // 命中的 option 的 value，否则浏览器直接忽略不存在的 value
      if(el.tagName === 'SELECT'){
        var opt = el.querySelector('option[value="' + targetValue + '"]');
        if(!opt){
          var byText = Array.prototype.filter.call(el.querySelectorAll('option'), function(o){
            return (o.textContent || '').trim() === targetValue || o.value === targetValue;
          })[0];
          opt = byText;
        }
        if(opt){
          targetValue = opt.value;
        } else {
          // 找不到对应 option：不要改 select，避免取值丢失，只上报给父窗口
          try{ window.parent.postMessage({type:'form-value', code: d.code, value: ''}, '*'); }catch(err){}
          return;
        }
      }
      Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, targetValue);
      el.dispatchEvent(new Event('input', {bubbles:true}));
      el.dispatchEvent(new Event('change', {bubbles:true}));
    }
    if (d && d.type === 'form-highlight' && Array.isArray(d.codes)) {
      // 高亮/取消高亮：clear 模式全清，否则只对 codes 中处理
      if (d.clear) {
        document.querySelectorAll('.form-fill-highlight').forEach(function(el){
          if (el.classList) el.classList.remove('form-fill-highlight');
        });
      } else {
        d.codes.forEach(function(code){
          var el = document.querySelector('[data-field="'+code+'"]');
          if (el && el.classList) el.classList.add('form-fill-highlight');
        });
        var s = document.createElement('style');
        s.textContent = '.form-fill-highlight{background:#fffbe6 !important; border-color:#faad14 !important; box-shadow:0 0 0 2px rgba(250,173,20,.25) !important;}';
        (document.head || document.documentElement).appendChild(s);
      }
    }
  });
})();
</script>
'''


def refresh_layout_rules(html: str, linkage: list = None) -> str:
    """
    在「不改变布局」的前提下，只更新 HTML 中的规则触发脚本。
      1. 存在 <script id="form-rules-script"> → 仅替换该脚本
      2. 存在旧版「步骤导航 + 规则」合并脚本 → 替换为 新步骤脚本 + 新规则脚本
      3. 都没有 → 追加到 </body> 前
    """
    html = html or ''
    new_rules = build_rules_script(linkage)
    if _RULES_SCRIPT_RE.search(html):
        return _RULES_SCRIPT_RE.sub(lambda _m: new_rules, html, count=1)
    if _LEGACY_COMBINED_RE.search(html):
        repl = _build_step_nav_script() + '\n' + new_rules
        return _LEGACY_COMBINED_RE.sub(lambda _m: repl, html, count=1)
    if '</body>' in html:
        return html.replace('</body>', new_rules + '\n</body>', 1)
    return html + '\n' + new_rules


def generate_layout_from_items(items: list, title: str = "企业年度数据填报",
                               linkage: list = None) -> str:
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
        else:  # text — 默认用输入框
            input_html = (f'<input type="text" value="{default_val}" data-field="{code}" placeholder="{ph}"'
                          f' style="width:100%;padding:8px 12px;border:1px solid #d9d9d9;border-radius:6px;font-size:14px"/>')
        # 行式（一行一个组件）
        req_attr = ' data-required="1"' if req else ''
        return f'''      <div data-field-row="{code}"{req_attr} style="margin-bottom:16px">
        {label}
        {input_html}
        {desc_html}
      </div>'''

    def _step_card(step_idx: int, step_name: str, body_html: str, step_code: str = '') -> str:
        # stepidx 从 1 起；默认第一步显示，其它 hidden。
        display = '' if step_idx == 1 else ' style="display:none"'
        is_last = step_idx == last_idx
        next_label = "提交填报" if is_last else "下一步"
        submit_attr = ' data-submit="true"' if is_last else ''
        # 暴露 step 编码供 USER.* 规则按企业类型显示/隐藏整个分组
        row_attr = f' data-field-row="{step_code}"' if step_code else ''
        return (
            f'<div class="step-pane" data-step-idx="{step_idx}"{row_attr}{display}>'
            '<div style="margin-bottom:24px;padding:16px;background:#f6f9ff;border-radius:8px">'
            + body_html +
            '<div style="display:flex;justify-content:space-between;margin-top:12px;align-items:center">'
            f'<button type="button" data-step-prev="{step_idx}" style="background:#fff;color:#1a1a2e;border:1px solid #d9d9d9;padding:8px 24px;border-radius:6px;font-size:14px;cursor:pointer">上一步</button>'
            f'<button type="button" data-step-next="{step_idx}" data-last="{str(is_last).lower()}"{submit_attr} style="background:#1677ff;color:#fff;border:none;padding:8px 24px;border-radius:6px;font-size:14px;cursor:pointer">{next_label}</button>'
            '</div></div></div>\n'
        )

    # 1) 按 parent_id 把子项分组到对应 step（保留原顺序）
    step_children = {}  # step_id -> [item]
    rendered_ids = set()
    for it in items:
        if it.get("field_type") == "step":
            rendered_ids.add(it.get("id"))
    for it in items:
        if it.get("field_type") == "step":
            continue
        pid = it.get("parent_id")
        if pid in rendered_ids:
            step_children.setdefault(pid, []).append(it)
            rendered_ids.add(it.get("id"))

    # 收集 steps 列表（按 items 顺序）
    steps = [it for it in items if it.get("field_type") == "step"]
    last_idx = len(steps)
    # 步骤导航标签（横向）
    nav_tabs = ""
    if steps:
        nav_tabs = '<div data-step-tabs style="display:flex;gap:0;margin:16px 0 24px;border-bottom:2px solid #f0f0f0">'
        for i, s in enumerate(steps, start=1):
            active = ' data-active="1"' if i == 1 else ''
            nav_tabs += (
                f'<div data-step-tab="{i}"{active} style="padding:10px 22px;cursor:pointer;font-size:14px;'
                f'color:{"#1677ff" if i == 1 else "#595959"};font-weight:{"600" if i == 1 else "500"};'
                f'border-bottom:2px solid {"#1677ff" if i == 1 else "transparent"};margin-bottom:-2px">'
                f'<span style="display:inline-block;width:20px;height:20px;border-radius:50%;background:{"#1677ff" if i == 1 else "#d9d9d9"};color:#fff;text-align:center;line-height:20px;font-size:12px;margin-right:6px">{i}</span>'
                f'{s.get("name", "")}</div>'
            )
        nav_tabs += '</div>'

    # 2) 按 items 顺序渲染：step → 一张卡片（含其全部 children）；普通项 → 一行
    out = []
    step_count = 0
    for it in items:
        if it.get("field_type") == "step":
            step_count += 1
            body_items = step_children.get(it.get("id"), [])
            body = "".join(_field_html(x) for x in body_items) if body_items else ''
            out.append(_step_card(step_count, it.get("name", ""), body,
                                  it.get("code", "")))
        else:
            if it.get("id") in rendered_ids:
                if it.get("parent_id") in rendered_ids:
                    continue
            out.append(_field_html(it))
    sections_html = ''.join(out)

    # 无步骤条：在所有组件末尾追加「提交填报」按钮
    submit_bar = ""
    if step_count == 0 and out:
        submit_bar = (
            '<div style="text-align:right;margin-top:8px">'
            '<button type="button" data-step-next="0" data-last="true" data-submit="true" '
            'style="background:#1677ff;color:#fff;border:none;padding:10px 32px;border-radius:6px;font-size:15px;cursor:pointer">提交填报</button>'
            '</div>'
        )

    boot_js = _build_step_nav_script() + '\n' + build_rules_script(linkage) + '\n' + FORM_BRIDGE_SCRIPT

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  *{{ box-sizing: border-box; }}
  body{{ background:#fff; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; margin:0; padding:24px 0; }}
  .layout-card {{ max-width:800px; margin:0 auto; background:#fff; border-radius:12px; padding:32px; box-shadow:0 2px 12px rgba(0,0,0,0.06); overflow-x:auto; }}
  .layout-card input, .layout-card select, .layout-card textarea {{ max-width:100%; }}
  input, select, textarea, button {{ font-family: inherit; }}
</style>
<title>{title}</title></head>
<body>
  <div class="layout-card">
    <div style="text-align:center;margin-bottom:24px">
      <div style="font-size:20px;font-weight:700;color:#1a1a2e;margin-bottom:4px">{title}</div>
      <div style="font-size:13px;color:#999">请如实填写以下信息，带 <span style="color:#ff4d4f">*</span> 为必填项</div>
    </div>
    {nav_tabs}
{sections_html}
{submit_bar}
  </div>
  {boot_js}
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


def save_record_data(record_id: int, data: dict, progress: int = None,
                     status: str = None) -> dict:
    """Save form form record data."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    data_json = json.dumps(data, ensure_ascii=False)
    updates = ["data_json = ?", "updated_at = ?"]
    values = [data_json, now]
    if progress is not None:
        updates.append("progress = ?")
        values.append(progress)
    if status:
        updates.append("status = ?")
        values.append(status)
    values.append(record_id)
    with write_lock():
        with conn:
            conn.execute(f"UPDATE form_records SET {', '.join(updates)} WHERE id = ?", values)
    return get_record(record_id)


def submit_record(record_id: int) -> dict:
    """Mark a form record as submitted."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute("UPDATE form_records SET status = 'submitted', progress = 100, updated_at = ? WHERE id = ?", (now, record_id))
    return get_record(record_id)


def peek_filling_record(user_id: int, template_id: int) -> Optional[dict]:
    """只查询不新建：返回该用户该模板最新的一条填报记录。

    用于「智能填报」列表/详情展示 form_record_id，避免每次查看列表都
    产生一条空的草稿记录，污染用户历史填报数据。
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM form_records WHERE user_id = ? AND template_id = ? "
        "ORDER BY updated_at DESC, id DESC LIMIT 1",
        (user_id, template_id),
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d['data'] = json.loads(d.get('data_json', '{}') or '{}')
    except Exception:
        d['data'] = {}
    return d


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
