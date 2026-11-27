"""
一次性脚本：清理 form_records / filling_flows 的 data_json
  1) 删除 step 类冗余键（step, step_1..step_N 等既非 code 也非 name 的键）
  2) 对 status != 'submitted' 的记录重算 progress
     （按当前记录对应记录版本的「非 step 字段」匹配，code 与 name 都算）
  3) 让历史脏数据不再污染前端 calcProgress
"""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from database import get_connection, init_db

init_db()
conn = get_connection()

INVALID_KEY_RE = re.compile(r'^(step|step_\d+)$', re.IGNORECASE)
clean_v = lambda x: x not in (None, '', 0, False, [], {}) and str(x).strip() not in ('', 'null', '0', 'false', '[]', '{}')

def strip_step_keys(d):
    if not isinstance(d, dict):
        return d
    return {k: v for k, v in d.items() if not INVALID_KEY_RE.match(k)}

def fields_of(template_id, version_str):
    if not version_str:
        return []
    row = conn.execute(
        "SELECT fields_json FROM form_template_versions WHERE template_id=? AND version=?",
        (template_id, version_str)
    ).fetchone()
    if not row:
        return []
    try:
        return json.loads(row['fields_json'] or '[]')
    except Exception:
        return []

def calc_progress(fields, data):
    items = [f for f in fields if isinstance(f, dict) and (f.get('field_type') or f.get('type') or '') != 'step']
    total = len(items)
    if not total:
        return 0
    filled = 0
    for f in items:
        by_code = data.get(f.get('code'))
        by_name = data.get(f.get('name')) if f.get('name') else None
        v = by_code if by_code is not None else by_name
        # model 给的 0 / False 这种用 clean_v 判 falsy
        if clean_v(v):
            filled += 1
    return min(100, (filled // total) * 100)


print('=== 处理 form_records ===')
for r in conn.execute('SELECT id, template_id, progress, status, data_json FROM form_records').fetchall():
    try:
        d = json.loads(r['data_json'] or '{}')
        if not isinstance(d, dict):
            continue
    except Exception:
        continue
    cleaned = strip_step_keys(d)
    trow = conn.execute('SELECT current_version FROM form_templates WHERE id=?', (r['template_id'],)).fetchone()
    ver = trow['current_version'] if trow else None
    fields = fields_of(r['template_id'], ver)
    if (r['status'] or '') == 'submitted':
        new_progress = 100
    else:
        new_progress = calc_progress(fields, cleaned)
    new_data_json = json.dumps(cleaned, ensure_ascii=False)
    # 仅在 data 或 progress 有变化时更新
    if cleaned != d or new_progress != r['progress']:
        conn.execute(
            'UPDATE form_records SET data_json=?, progress=? WHERE id=?',
            (new_data_json, new_progress, r['id'])
        )
        removed = list(set(d.keys()) - set(cleaned.keys()))
        print(f'  record id={r["id"]} tpl={r["template_id"]} status={r["status"]} '
              f'progress {r["progress"]} -> {new_progress}'
              + (f' 移除键: {removed}' if removed else ''))

print('\n=== 处理 filling_flows ===')
for r in conn.execute('SELECT id, form_id, form_version, progress, status, data_json FROM filling_flows').fetchall():
    try:
        d = json.loads(r['data_json'] or '{}')
        if not isinstance(d, dict):
            continue
    except Exception:
        continue
    cleaned = strip_step_keys(d)
    fields = fields_of(r['form_id'], r['form_version'] or None)
    if (r['status'] or '') == 'submitted':
        new_progress = 100
    else:
        new_progress = calc_progress(fields, cleaned)
    new_data_json = json.dumps(cleaned, ensure_ascii=False)
    if cleaned != d or new_progress != r['progress']:
        conn.execute(
            'UPDATE filling_flows SET data_json=?, progress=? WHERE id=?',
            (new_data_json, new_progress, r['id'])
        )
        removed = list(set(d.keys()) - set(cleaned.keys()))
        print(f'  flow id={r["id"]} form_id={r["form_id"]} status={r["status"]} '
              f'progress {r["progress"]} -> {new_progress}'
              + (f' 移除键: {removed}' if removed else ''))

conn.commit()
print('\nDONE')
