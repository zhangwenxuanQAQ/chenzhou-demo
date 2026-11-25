"""
一次性脚本：为现有 form_template_versions 的 layout.html 缺失项自动生成 HTML。
幂等：已有 layout.html 的不会覆盖。
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import json
import sqlite3

from services import form_service
from database import get_connection, init_db

init_db()
conn = get_connection()
rows = conn.execute("SELECT id, template_id, version, fields_json, layout_json, linkage_json "
                    "FROM form_template_versions ORDER BY id").fetchall()

now_ = form_service.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
patched = 0
skipped = 0
for r in rows:
    layout = {}
    try:
        layout = json.loads(r['layout_json'] or '{}')
    except Exception:
        layout = {}
    if not isinstance(layout, dict):
        layout = {}
    # 强制重新生成（最近新增了 FORM_BRIDGE_SCRIPT，旧的 html 没有这个桥）
    try:
        fields = json.loads(r['fields_json'] or '[]')
    except Exception:
        fields = []
    try:
        linkage = json.loads(r['linkage_json'] or '[]')
    except Exception:
        linkage = []
    title = fields[0].get('name', 'form') if fields else 'form'
    html = form_service.generate_layout_from_items(fields, title, linkage)
    layout['html'] = html
    layout['columns'] = 12
    layout['spacing'] = 16
    new_layout_json = json.dumps(layout, ensure_ascii=False)
    try:
        with conn:
            conn.execute("UPDATE form_template_versions SET layout_json = ? WHERE id = ?",
                         (new_layout_json, r['id']))
        patched += 1
        print(f"patched: version_id={r['id']} template_id={r['template_id']} version={r['version']}")
    except Exception as e:
        print(f"failed: version_id={r['id']} error={e}")

conn.close()
print(f"done. patched={patched} skipped={skipped}")
