"""
Seed demo entities - 对外演示用经营主体账号与市监年报表单入库。

数据来源：frontend/src/data/enterpriseUsers.js 与 marketSupervisionForm.js 导出的 JSON
（见 backend/seed_data_files/）。所有写入均幂等，可重复执行。
"""
import json
import os
import secrets
import hashlib
from datetime import datetime

from database import get_connection, write_lock
from services.auth import hash_password
from services import form_service

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SEED_DIR = os.path.join(BASE_DIR, 'seed_data_files')

USERS_JSON = os.path.join(SEED_DIR, 'enterprise_users.json')
FORM_JSON = os.path.join(SEED_DIR, 'market_supervision_form.json')

# 独立分类，避免被 _clean_legacy_form_items 的「年度报告」清理逻辑误删
MARKET_CATEGORY = '市监年报一件事'
MARKET_TEMPLATE_NAME = '市监年报（企业数据填报一件事）'

# 前端字段类型 → 后端布局生成器可识别类型
TYPE_MAP = {
    'text': 'text', 'number': 'number', 'date': 'date',
    'select': 'select', 'radio': 'select', 'multiple': 'checkbox',
    'textarea': 'textarea',
}


def _load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _demo_cert_no(seed: str, variant: int = 1) -> str:
    """生成演示用证件号（18 位数字，确定性、非真实身份信息）。

    联络员 / 经营者登录页需要「填写信用代码后自动带回证件信息」，这些值随
    主体账号一起入库到 custom_fields，后端查询接口只做读取，不做即时编造。
    """
    h = hashlib.md5(f'{seed}:{variant}'.encode('utf-8')).hexdigest()
    digits = ''.join(str(int(c, 16) % 10) for c in h)
    year = 1960 + int(h[:2], 16) % 40
    return f'431002{year:04d}{digits[:8]}'


def upsert_demo_enterprise_users(db=None):
    """16 个 8 类经营主体模拟账号入 users 表（普通角色），幂等。"""
    if db is None:
        db = get_connection()
    payload = _load_json(USERS_JSON)
    users = payload.get('users', [])
    password = payload.get('password', '123456')
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    password_hash = hash_password(password)
    count = 0

    for u in users:
        username = u.get('username') or u.get('unifiedCreditCode')
        if not username:
            continue
        extra = {
            'companyTypeKey': u.get('companyTypeKey', ''),
            'companyTypeDetail': u.get('companyTypeDetail', ''),
            'regNo': u.get('regNo', ''),
            'postalCode': u.get('postalCode', ''),
            'operatingStatus': u.get('operatingStatus', ''),
            'holdingType': u.get('holdingType', ''),
            'empNum': u.get('empNum', ''),
            'femaleEmpNum': u.get('femaleEmpNum', ''),
            'mainBusiness': u.get('mainBusiness', ''),
            # 登录页自动填充所需的联络员 / 经营者资料（演示数据，随账号入库）
            'liaisonName': u.get('liaisonName') or u.get('legalPerson') or '',
            'liaisonIdNo': u.get('liaisonIdNo') or _demo_cert_no(username, 1),
            'operatorIdNo': u.get('operatorIdNo') or _demo_cert_no(username, 2),
        }
        custom_fields = json.dumps(extra, ensure_ascii=False)
        row = db.execute("SELECT id, api_key FROM users WHERE username = ?", (username,)).fetchone()
        with write_lock():
            with db:
                if row:
                    db.execute(
                        "UPDATE users SET display_name=?, role='user', user_type='enterprise', "
                        "password_hash=?, email=?, phone=?, status='active', "
                        "unified_credit_code=?, legal_person=?, registered_capital=?, "
                        "company_type=?, business_scope=?, established_date=?, "
                        "business_phone=?, business_address=?, custom_fields=?, updated_at=? "
                        "WHERE id=?",
                        (
                            u.get('display_name', ''), password_hash,
                            u.get('email', ''), u.get('phone', ''),
                            u.get('unifiedCreditCode', username), u.get('legalPerson', ''),
                            u.get('registeredCapital', ''), u.get('companyType', ''),
                            u.get('businessScope', ''), u.get('establishedDate', ''),
                            u.get('businessPhone', ''), u.get('businessAddress', ''),
                            custom_fields, now, row['id'],
                        ),
                    )
                    api_key = row['api_key']
                else:
                    api_key = secrets.token_urlsafe(32)
                    cur = db.execute(
                        "INSERT INTO users (username, display_name, role, password_hash, api_key, "
                        "email, phone, status, user_type, unified_credit_code, legal_person, "
                        "registered_capital, company_type, business_scope, established_date, "
                        "business_phone, business_address, custom_fields, created_at, updated_at) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            username, u.get('display_name', ''), 'user', password_hash, api_key,
                            u.get('email', ''), u.get('phone', ''), 'active', 'enterprise',
                            u.get('unifiedCreditCode', username), u.get('legalPerson', ''),
                            u.get('registeredCapital', ''), u.get('companyType', ''),
                            u.get('businessScope', ''), u.get('establishedDate', ''),
                            u.get('businessPhone', ''), u.get('businessAddress', ''),
                            custom_fields, now, now,
                        ),
                    )
                    db.execute(
                        "INSERT INTO api_keys (user_id, key_name, api_key, created_at) VALUES (?, 'initial', ?, ?)",
                        (cur.lastrowid, api_key, now),
                    )
        count += 1
    print(f"[seed] 演示经营主体账号已入库: {count} 个（密码 {password}）")
    return count


def _upsert_item(db, code, name, field_type, required, options, category,
                 verification='', description='', sort_order=0, now=None,
                 template_id=None, parent_id=None, validation_rule='',
                 overwrite=False):
    """单个 form_items upsert，返回 item id。

    必须写入 template_id：管理端「信息项管理」按当前表单模板 id 过滤，
    未绑定模板的信息项在表单详情里看不到。

    默认 ``overwrite=False``：后端每次启动都会调用 seed，此时**不能**把管理端
    在「信息项管理」里做的最新修改（必填、名称、类型、选项等）冲掉，否则演示端
    创建/打开的报告会退回发布时的旧配置。已存在的信息项只补齐可能缺失的模板
    绑定关系；需要强制用源数据重置时传 ``overwrite=True``。
    """
    now = now or datetime.now().isoformat()
    if not overwrite:
        existing = db.execute(
            "SELECT id, template_id, parent_id FROM form_items WHERE code = ?", (code,)
        ).fetchone()
        if existing:
            # 只补历史数据缺失的绑定关系，不动任何用户可编辑字段
            if template_id is not None and not existing['template_id']:
                db.execute("UPDATE form_items SET template_id=? WHERE id=?",
                           (template_id, existing['id']))
            if parent_id is not None and not existing['parent_id']:
                db.execute("UPDATE form_items SET parent_id=? WHERE id=?",
                           (parent_id, existing['id']))
            return existing['id']
    db.execute(
        "INSERT INTO form_items (name, code, field_type, required, options_json, category, "
        "verification, validation_rule, description, is_active, sort_order, created_at, updated_at, "
        "template_id, parent_id) "
        "VALUES (?,?,?,?,?,?,?,?,?,1,?,?,?,?,?) "
        "ON CONFLICT(code) DO UPDATE SET name=excluded.name, field_type=excluded.field_type, "
        "required=excluded.required, options_json=excluded.options_json, "
        "category=excluded.category, verification=excluded.verification, "
        "validation_rule=excluded.validation_rule, "
        "description=excluded.description, is_active=1, sort_order=excluded.sort_order, "
        "updated_at=excluded.updated_at, template_id=excluded.template_id, "
        "parent_id=excluded.parent_id",
        (name, code, field_type, 1 if required else 0,
         json.dumps(options or [], ensure_ascii=False), category,
         verification or '', validation_rule or '', description or '',
         sort_order, now, now, template_id, parent_id),
    )
    row = db.execute("SELECT id FROM form_items WHERE code = ?", (code,)).fetchone()
    return row['id']


def _snapshot_field(db, item_id, group_name=''):
    """从 form_items 读取最新信息项构造版本快照字段。

    版本快照 / 布局 HTML 也必须以管理端的最新信息项为准（必填星号、名称、
    选项等），而不是种子数据里的旧值。
    """
    r = db.execute("SELECT * FROM form_items WHERE id = ?", (item_id,)).fetchone()
    if not r:
        return None
    try:
        opts = json.loads(r['options_json'] or '[]')
    except Exception:
        opts = []
    return {
        'id': r['id'], 'code': r['code'], 'name': r['name'],
        'field_type': r['field_type'], 'required': r['required'],
        'options': opts, 'parent_id': r['parent_id'],
        'description': r['description'] or '',
        'verification': r['verification'] or '',
        'validation_rule': r['validation_rule'] or '',
        'group': group_name,
    }


# 管理端「字段联动规则」抽屉使用的行格式：
# trigger_field / trigger_value / target_field / action / value
# 以 USER. 开头的触发项来自登录用户信息，由布局脚本从父页面注入的用户对象读取。
# 内置校验规则编码（管理端下拉与前端表单校验共用）
BUILTIN_VALIDATION_RULES = [
    'unified_credit_code', 'reg_no', 'phone', 'tel', 'email', 'postal_code',
    'amount', 'integer', 'positive_integer', 'date', 'percent', 'id_card',
    'url', 'text_len_50', 'text_len_200',
]


def _validation_rule_for(code: str, name: str, verify: str = '', ftype: str = 'text',
                         options=None) -> str:
    """从源表字段编码/校验说明推断内置校验规则。"""
    c = (code or '').upper()
    n = name or ''
    v = verify or ''
    # 是否类/公示类字段是选项，不应套用文本格式校验
    if ('是否' in n or '公示' in n or c.startswith('HAS')
            or any(('是' in str(o) and '否' in str(o)) for o in (options or []))):
        return ''
    checks = [
        (['UNISCID', 'CREDITCODE'], 'unified_credit_code'),
        (['POSTALCODE', 'ZIPCODE'], 'postal_code'),
        (['EMAIL'], 'email'),
        (['MOBILE'], 'phone'),
        (['TEL', 'PHONE'], 'tel'),
        (['IDNO', 'IDCARD', 'CERTNO'], 'id_card'),
        (['WEBSITE', 'URL'], 'url'),
        (['REGCAP', 'FUNDAM', 'AMOUNT', 'AMT', 'MONEY'], 'amount'),
        (['DATE', 'ESTDATE', 'BIRTH'], 'date'),
        (['EMP', 'NUM', 'COUNT', 'NUMBER'], 'positive_integer'),
    ]
    for keys, rule in checks:
        if any(k in c for k in keys):
            return rule
    if '邮箱' in v: return 'email'
    if '手机' in v: return 'phone'
    if '邮政编码' in v or '邮编' in v: return 'postal_code'
    if '日期' in v: return 'date'
    if '金额' in v or '万元' in n: return 'amount'
    if '整数' in v or '人数' in n: return 'positive_integer'
    if '比例' in v or '%' in v: return 'percent'
    if ftype == 'number': return 'integer'
    return ''


USER_TYPE_FIELD = 'USER.companyTypeKey'
USER_FIELD_OPTIONS = [
    ('USER.companyTypeKey', '企业类型标识'),
    ('USER.companyType', '企业类型'),
    ('USER.operatingStatus', '经营状态'),
    ('USER.holdingType', '控股情况'),
    ('USER.empNum', '从业人数'),
    ('USER.unified_credit_code', '统一社会信用代码'),
    ('USER.business_address', '企业通讯地址'),
]


def _build_linkage_rows(groups, type_rules, extra_rules, conditional):
    """把源文件的适配规则转换成管理端可展示、可编辑的联动规则行。"""
    rows = []
    group_codes = {g.get('id'): 'MS_STEP_' + g.get('id', '') for g in groups}
    group_names = {g.get('id'): g.get('name', '') for g in groups}

    # 1) 按登录用户企业类型显示对应分组：一条规则控制一个分组的可见性，
    #    trigger_value 为该分组适用的企业类型列表（逗号分隔）。
    for gid, step_code in group_codes.items():
        allowed = [k for k, gs in type_rules.items()
                   if any(g.get('id') == gid for g in gs)]
        rows.append({
            'trigger_field': USER_TYPE_FIELD,
            'trigger_value': ','.join(allowed),
            'target_field': step_code,
            'action': 'show',
            'value': '',
            'remark': f'用户信息触发：仅【{group_names.get(gid, gid)}】适用主体可见',
        })

    # 2) 表内字段触发的附加分组（担保/网站/股权变更等）
    for c in conditional:
        gid = c.get('groupId')
        if gid not in group_codes:
            continue
        rows.append({
            'trigger_field': c.get('field', ''),
            'trigger_value': ','.join(c.get('values', []) or []),
            'target_field': group_codes[gid],
            'action': 'show',
            'value': '',
            'remark': '表内字段触发：' + (c.get('field') or ''),
        })

    # 3) 附加填报事项不再作为独立 UI 区块/规则注入：后端表单模板中没有
    #    「附加填报事项」这个节点，所有可见分组必须来自模板本身。
    #    extraRules 仅作为源资料保留，不生成 USER.extraFlags 规则。

    # 4) 登录用户信息自动带入表单字段
    for code, user_key in [
        ('ENTNAME', 'USER.display_name'),
        ('UNISCID', 'USER.unified_credit_code'),
        ('ADDR', 'USER.business_address'),
        ('LEGALREP', 'USER.legal_person'),
        ('REGCAP', 'USER.registered_capital'),
        ('TEL', 'USER.phone'),
    ]:
        rows.append({
            'trigger_field': USER_TYPE_FIELD,
            'trigger_value': ','.join(type_rules.keys()),
            'target_field': code,
            'action': 'set_value',
            'value': '${' + user_key + '}',
            'remark': '用户信息触发：自动带入' + user_key,
        })
    return rows


def upsert_market_supervision_form(db=None, overwrite=False):
    """市监年报表单（24 分组 / 201 信息项）入库并在管理端发布，幂等。

    ``overwrite=True`` 时用源数据强制刷新已存在的信息项（默认保留管理端修改）。
    """
    if db is None:
        db = get_connection()
    payload = _load_json(FORM_JSON)
    meta = payload.get('meta', {})
    groups = payload.get('groups', [])
    type_rules = payload.get('typeRules', {})
    extra_rules = payload.get('extraRules', [])
    conditional = payload.get('conditionalGroups', [])
    now = datetime.now().isoformat()
    field_count = sum(len(g.get('fields', [])) for g in groups)
    description = (
        f"依据《企业数据填报-市监信息项》生成的市监年度报告表单，"
        f"覆盖 {len(groups)} 个分组 / {field_count} 个信息项，"
        f"支持 8 类经营主体按类型适配显示。"
    )

    # 0) 先建表单模板，信息项才能绑定 template_id（管理端按模板 id 过滤）
    with write_lock():
        with db:
            row = db.execute("SELECT id FROM form_templates WHERE name = ?",
                             (MARKET_TEMPLATE_NAME,)).fetchone()
            if row:
                tpl_id = row['id']
                db.execute(
                    "UPDATE form_templates SET category='年度报告', entity_type='企业', "
                    "description=?, is_published=1, current_version='v1.0', updated_at=? WHERE id=?",
                    (description, now, tpl_id),
                )
            else:
                cur = db.execute(
                    "INSERT INTO form_templates (name, category, entity_type, description, "
                    "is_published, current_version, created_at, updated_at) "
                    "VALUES (?, '年度报告', '企业', ?, 1, 'v1.0', ?, ?)",
                    (MARKET_TEMPLATE_NAME, description, now, now),
                )
                tpl_id = cur.lastrowid

    # 1) 分组步骤 + 信息项入库（全部绑定当前模板）
    fields_snapshot = []
    sort = 0
    for g in groups:
        gid = g.get('id', '')
        step_code = f"MS_STEP_{gid}"
        step_id = _upsert_item(db, step_code, g.get('name', gid), 'step', False, [],
                               MARKET_CATEGORY, sort_order=sort, now=now,
                               template_id=tpl_id, overwrite=overwrite)
        step_snap = _snapshot_field(db, step_id, g.get('name', gid))
        if step_snap:
            fields_snapshot.append(step_snap)
        sort += 1
        for f in g.get('fields', []):
            code = f.get('code')
            if not code:
                continue
            ftype = TYPE_MAP.get(f.get('type', 'text'), 'text')
            options = f.get('options') or []
            required = 1 if (not f.get('public') and not f.get('logic')) else 0
            desc_parts = [f.get('stdName', '')]
            if f.get('verify'):
                desc_parts.append('校验：' + f['verify'])
            if f.get('logic'):
                desc_parts.append('联动：' + f['logic'])
            if f.get('auto'):
                desc_parts.append('自动带入：' + f['auto'])
            description = '；'.join(p for p in desc_parts if p)
            val_rule = _validation_rule_for(code, f.get('name', ''), f.get('verify', ''),
                                            ftype, f.get('options'))
            item_id = _upsert_item(db, code, f.get('name', code), ftype, required, options,
                                   MARKET_CATEGORY, verification=f.get('verify', ''),
                                   validation_rule=val_rule,
                                   description=description, sort_order=sort, now=now,
                                   template_id=tpl_id, parent_id=step_id,
                                   overwrite=overwrite)
            snap = _snapshot_field(db, item_id, g.get('name', gid))
            if snap:
                fields_snapshot.append(snap)
            sort += 1

    # 2) 版本快照 / 布局 / 联动规则（规则行与页面规则抽屉格式一致）
    linkage = _build_linkage_rows(groups, type_rules, extra_rules, conditional)
    with write_lock():
        with db:
            html = form_service.generate_layout_from_items(
                fields_snapshot, title=meta.get('name', MARKET_TEMPLATE_NAME), linkage=linkage,
            )
            fields_json = json.dumps(fields_snapshot, ensure_ascii=False)
            layout_json = json.dumps({'html': html}, ensure_ascii=False)
            linkage_json = json.dumps(linkage, ensure_ascii=False)
            ver = db.execute(
                "SELECT id FROM form_template_versions WHERE template_id=? AND version='v1.0'",
                (tpl_id,),
            ).fetchone()
            if ver:
                db.execute(
                    "UPDATE form_template_versions SET fields_json=?, layout_json=?, "
                    "linkage_json=?, is_published=1 WHERE id=?",
                    (fields_json, layout_json, linkage_json, ver['id']),
                )
            else:
                db.execute(
                    "INSERT INTO form_template_versions (template_id, version, fields_json, "
                    "layout_json, linkage_json, is_published, created_at) VALUES (?, 'v1.0', ?, ?, ?, 1, ?)",
                    (tpl_id, fields_json, layout_json, linkage_json, now),
                )
    # 3) 清理历史版本中由 extraRules 生成的「附加填报事项」规则
    #    页面只展示模板本身的信息项分组，不再展示独立附加事项勾选区。
    with write_lock():
        with db:
            ver_rows = db.execute(
                "SELECT id, linkage_json FROM form_template_versions WHERE template_id=?",
                (tpl_id,),
            ).fetchall()
            for vr in ver_rows:
                try:
                    rows = json.loads(vr['linkage_json'] or '[]')
                except Exception:
                    continue
                cleaned = [r for r in rows if r.get('trigger_field') != 'USER.extraFlags']
                if len(cleaned) != len(rows):
                    db.execute(
                        "UPDATE form_template_versions SET linkage_json=? WHERE id=?",
                        (json.dumps(cleaned, ensure_ascii=False), vr['id']),
                    )

    print(f"[seed] 市监年报表单已入库: {MARKET_TEMPLATE_NAME} "
          f"(tpl_id={tpl_id}, groups={len(groups)}, fields={field_count})")
    return tpl_id


def seed_demo_entities(db=None, overwrite=False):
    if db is None:
        db = get_connection()
    upsert_demo_enterprise_users(db)
    upsert_market_supervision_form(db, overwrite=overwrite)


if __name__ == '__main__':
    import sys
    # 默认保留管理端修改；`python seed_demo_entities.py --force` 强制用源数据重置
    seed_demo_entities(overwrite='--force' in sys.argv)
