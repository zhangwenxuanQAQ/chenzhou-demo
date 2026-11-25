"""
一次性脚本：把 form_items 表的 6 个 step 类作为顶层 step，
其余 form_items 按 category 关联到对应 step，写入虚的 version 3 的 fields_json。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
from datetime import datetime
from services import form_service
from database import get_connection, init_db

init_db()
conn = get_connection()

rows = conn.execute(
    "SELECT id, name, code, field_type, required, placeholder, options_json, "
    "category, verification, description, parent_id, default_value, sort_order "
    "FROM form_items ORDER BY sort_order, id"
).fetchall()

cats = {}
for r in rows:
    cats.setdefault(r[7] or '基础信息', []).append(r)

# 提取 step 类别（按首次出现顺序）
step_order = []
for cat, group in cats.items():
    if any(g[3] == 'step' for g in group):
        st = [g for g in group if g[3] == 'step'][0]
        step_order.append((cat, st))

# 重建 fields
fields = []
for cat, group in cats.items():
    for g in group:
        if g[3] == 'step':
            fields.append({
                'id': g[0], 'code': g[2], 'name': g[1], 'field_type': g[3],
                'required': 1 if g[4] else 0, 'placeholder': g[5] or '',
                'options': json.loads(g[6] or '[]'), 'category': cat,
                'default_value': g[11] or '', 'sort_order': g[12] or 0,
                'parent_id': None,
            })
        else:
            # 该 item 属于的 step（即 category 对应的 step）
            step_local = [x for x in group if x[3] == 'step']
            pid = g[10] or (step_local[0][0] if step_local else None)
            fields.append({
                'id': g[0], 'code': g[2], 'name': g[1], 'field_type': g[3] or 'text',
                'required': 1 if g[4] else 0, 'placeholder': g[5] or '',
                'options': json.loads(g[6] or '[]'), 'category': cat,
                'default_value': g[11] or '', 'sort_order': g[12] or 0,
                'parent_id': pid,
            })

now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
print(f'total fields={len(fields)}, steps={len(step_order)}')
for v in conn.execute("SELECT id, template_id, version, fields_json, layout_json, linkage_json FROM form_template_versions").fetchall():
    try:
        old_fields = json.loads(v[3] or '[]')
    except Exception:
        old_fields = []
    if old_fields:
        print(f'skip fields (version {v[0]} already has {len(old_fields)} fields), but regenerating html with linkage')
        # fields 已有，只重新生成 html（注入 linkage 规则脚本）
        try:
            fields = json.loads(v[3] or '[]')
        except Exception:
            fields = []
        t_row = conn.execute("SELECT name FROM form_templates WHERE id = ?", (v[1],)).fetchone()
        title = t_row[0] if t_row else 'form'
        try:
            linkage = json.loads(v[5] or '[]')
        except Exception:
            linkage = []
        html = form_service.generate_layout_from_items(fields, title, linkage)
        try:
            layout = json.loads(v[4] or '{}')
        except Exception:
            layout = {}
        layout['html'] = html
        with conn:
            conn.execute("UPDATE form_template_versions SET layout_json = ? WHERE id = ?",
                         (json.dumps(layout, ensure_ascii=False), v[0]))
        print(f'regenerated html for version {v[0]} (template_id={v[1]}, {v[2]})')
        continue
    t_row = conn.execute("SELECT name FROM form_templates WHERE id = ?", (v[1],)).fetchone()
    title = t_row[0] if t_row else 'form'
    # 提取当前版本的联动规则（linkage_json），注入规则脚本
    try:
        linkage = json.loads(v[5] or '[]')
    except Exception:
        linkage = []
    html = form_service.generate_layout_from_items(fields, title, linkage)
    try:
        layout = json.loads(v[4] or '{}')
    except Exception:
        layout = {}
    layout['html'] = html
    with conn:
        conn.execute(
            "UPDATE form_template_versions SET fields_json = ?, layout_json = ? WHERE id = ?",
            (json.dumps(fields, ensure_ascii=False),
             json.dumps(layout, ensure_ascii=False), v[0]))
    print(f'patched version {v[0]} (template_id={v[1]}, {v[2]})')
print('DONE')
