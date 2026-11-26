"""
修复 template 6 的 v1.1 layout.html：
重新用 form_items 生成 html + 同步 fields_json，确保 placeholder 完整。
"""
import sys, json, time
sys.path.insert(0, 'backend')
import config
from datetime import datetime
from database import get_connection, write_lock, init_db
from services import form_service

init_db()

template_id = 6
TARGET_VERSION = 'v1.1'

conn = get_connection()
# 1. 取 v1.1 的现有 fields（作为权威的 fields_json）
row = conn.execute(
    "SELECT * FROM form_template_versions WHERE template_id=? AND version=? LIMIT 1",
    (template_id, TARGET_VERSION)
).fetchone()
if not row:
    print("找不到 v1.1，退出")
    sys.exit(1)

fields = json.loads(row['fields_json'] or '[]')
layout = json.loads(row['layout_json'] or '{}')
print(f"v1.1 现有 fields 数量: {len(fields)}, html 长度: {len(layout.get('html',''))}")

# 2. 取 template_id 对应的所有 form_items（latest form_items table）
items = form_service.list_form_items()
# 过滤 matching template 6 的 items（通过 category 或 template 绑定）
# form_items 没有 template_id 列，需要通过 version fields 的 code 匹配
target_codes = set(f.get('code') or f.get('field_code') or '' for f in fields)
matched = [it for it in items if it.get('code') in target_codes]
print(f"form_items 总数: {len(items)}, 匹配本次 fields 的: {len(matched)}")

# 打印少 placeholder 的 fields
no_ph_fields = [f for f in fields if not (f.get('placeholder') or '')]
print(f"fields 中缺少 placeholder 的: {len(no_ph_fields)}")
for f in no_ph_fields[:5]:
    print(f"  code={f.get('code')} name={f.get('name')}")

# 3. 用 form_items 的 placeholder 补充 fields
updated_fields = []
for f in fields:
    code = f.get('code') or f.get('field_code')
    item = next((it for it in matched if it.get('code') == code), None)
    nf = dict(f)
    # 用 form_item 的 placeholder 替换
    if item and (item.get('placeholder') or '').strip():
        nf['placeholder'] = item['placeholder']
    # 同步 name
    if item and (item.get('name') or '').strip():
        nf['name'] = item['name']
    updated_fields.append(nf)

# 4. 重新生成 layout.html
tpl_row = conn.execute("SELECT name FROM form_templates WHERE id=?", (template_id,)).fetchone()
layout_html = form_service.generate_layout_from_items(
    updated_fields,
    title=tpl_row['name'] if tpl_row else "企业年度数据填报",
    linkage=json.loads(row['linkage_json'] or '[]') if row['linkage_json'] else None,
)
if not layout_html:
    print("生成 layout.html 失败，退出")
    sys.exit(1)

layout['html'] = layout_html
new_fields_json = json.dumps(updated_fields, ensure_ascii=False)
new_layout_json = json.dumps(layout, ensure_ascii=False)

# 5. 写回数据库
now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
with write_lock():
    with conn:
        conn.execute(
            "UPDATE form_template_versions SET fields_json=?, layout_json=? WHERE template_id=? AND version=?",
            (new_fields_json, new_layout_json, template_id, TARGET_VERSION)
        )
print("✓ v1.1 已更新: fields + layout.html 已同步，placeholder 已补全")

# 6. 验证
row2 = conn.execute(
    "SELECT layout_json, fields_json FROM form_template_versions WHERE template_id=? AND version=?",
    (template_id, TARGET_VERSION)
).fetchone()
import re
html2 = json.loads(row2['layout_json'])['html']
ph_count = html2.count('placeholder="')
dc_count = html2.count('data-field="')
print(f"验证: html 里 data-field 数={dc_count}, placeholder 数={ph_count}")
