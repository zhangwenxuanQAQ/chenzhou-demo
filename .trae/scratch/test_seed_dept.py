import os, sys
sys.path.insert(0, 'E:/project_git/chenzhou-demo/backend')
os.chdir('E:/project_git/chenzhou-demo/backend')
from database import init_db, get_connection
conn = get_connection()
init_db()

from seed_data import _upsert_dept_forms
# 测试不删除已有 demo
with conn:
    _upsert_dept_forms(conn)

# Verify
rows = conn.execute("SELECT id, name, is_published, current_version FROM form_templates ORDER BY id").fetchall()
print('\n\n========== 模板列表 ==========')
for r in rows:
    print(f"  [{r['id']}] {r['name']}  published={r['is_published']}  version={r['current_version']}")

# Count items
cnt = conn.execute("SELECT COUNT(*) FROM form_items").fetchone()[0]
print(f'\nform_items 总数: {cnt}')

# Verify versions
ver_rows = conn.execute("""
    SELECT fv.id, fv.template_id, fv.version, fv.is_published, t.name
    FROM form_template_versions fv JOIN form_templates t ON fv.template_id = t.id
    WHERE t.name LIKE '%填报表单%' OR t.name LIKE '%年报%' OR t.name LIKE '%毕业生%' OR t.name LIKE '%待遇%' OR t.name LIKE '%等级认定%' OR t.name LIKE '%进出口%'
    ORDER BY t.id, fv.version
""").fetchall()
for r in ver_rows:
    print(f"  version_row: id={r['id']} tpl={r['template_id']} v={r['version']} pub={r['is_published']} name={r['name']}")
