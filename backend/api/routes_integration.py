"""税务 / 社保接口取数（经市级共享交换平台的演示适配层）。"""
import json
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request

import database
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/integration", tags=["Integration"])
_require_apikey = make_apikey_dependency()

DEMO_VALUES = {
    'T1': {'不含税销售额': 1280.0, '征收率': '13%', '所属期': '2026-06'},
    'T2': {'营业收入': 1280.0, '利润总额': 86.4, '资产总额': 1350.0, '负债合计': 420.0},
    'T3': {'各税种实缴合计': 62.8, '纳税信用等级': 'A', '评级年度': 2025},
    'S1': {'参保人数': 28, '统计月份': '2026-06'},
    'S2': {'缴费基数合计': 214.5, '单位缴费额': 68.2},
    'S3': {'参保状态': '正常参保', '变更日期': '2026-01-12'},
    # 市监年报「企业数据填报一件事」专项：以下均为演示模拟数据，
    # 键名与 integration_sources.fields_json 保持一致（对应表单分组的信息项）。
    # 注意：M1（企业基本信息）不在此处写死，改由 company_basic_values(user)
    # 按当前登录账户的企业档案实时生成，不同企业登录返回各自的登记信息。
    'S4': {
        '从业人数': 42,
        '其中女性从业人数': 18,
        '高校毕业生人数': 6,
        '退役士兵人数': 2,
        '残疾人数': 1,
        '失业人员再就业人数': 3,
        '统计月份': '2026-11',
    },
    'M2': {
        '股东（发起人）姓名或名称': '郴州星河投资合伙企业（有限合伙）',
        '认缴出资额': 800.0,
        '认缴出资时间': '2025-06-30',
        '认缴出资方式': '货币',
        '实缴出资额': 800.0,
        '实缴出资时间': '2025-06-30',
        '实缴出资方式': '货币',
    },
    'T4': {
        '资产总额': 3250.0,
        '负债总额': 1150.0,
        '营业总收入': 5100.0,
        '其中主营业务收入': 4980.0,
        '利润总额': 420.0,
        '净利润': 315.0,
        '纳税总额': 168.0,
        '所有者权益合计': 2100.0,
    },
    'E1': {
        '办理使用登记特种设备总台（套）数': 6,
        '检验有效期内特种设备总台（套）数': 6,
    },
}


def _loads(value, default=None):
    try:
        return json.loads(value or '') if value else default
    except (TypeError, ValueError):
        return default


# M1「市场主体登记基本信息」：表单信息项编码 → 接口返回键名
# 键名与 integration_sources.fields_json（M1）保持一致
_M1_FIELD_BY_CODE = {
    'ENTNAME': '企业名称',
    'UNISCID': '统一社会信用代码/注册号',
    'ADDR': '企业通讯地址',
    'POSTALCODE': '邮政编码',
    'TEL': '企业联系电话',
    'EMAIL': '电子邮箱',
    'MAINBUSIACT': '企业主营业务活动',
}

# 工商登记经营状态编码翻译（仅枚举映射，不含任何企业专属数据）
_OPERATING_STATUS_LABELS = {'1': '开业', '2': '歇业', '3': '清算'}


def _pick(source, *keys):
    """按顺序取字典里第一个非空字段，统一为去空格的字符串。"""
    for k in keys:
        v = (source or {}).get(k)
        if v is not None and str(v).strip():
            return str(v).strip()
    return ''


def company_basic_values(user: dict) -> dict:
    """M1 市场主体登记基本信息：按当前登录账户的企业档案动态生成返回数据。

    不再写死某一家演示企业。数据取自 users 表的企业档案字段：
      display_name            -> 企业名称
      unified_credit_code     -> 统一社会信用代码/注册号
      business_address        -> 企业通讯地址
      business_phone / phone  -> 企业联系电话
      email                   -> 电子邮箱
      custom_fields.postalCode        -> 邮政编码
      custom_fields.operatingStatus   -> 企业经营状态（编码翻译）
      custom_fields.mainBusiness / business_scope -> 企业主营业务活动

    账户档案里没有的信息项不返回（不编造、不回退到演示值）。
    """
    user = user or {}
    cf = _loads(user.get('custom_fields'), {}) or {}
    if not isinstance(cf, dict):
        cf = {}
    status = str(cf.get('operatingStatus') or '').strip()
    values = {
        '企业名称': _pick(user, 'display_name', 'company_name'),
        '统一社会信用代码/注册号': _pick(user, 'unified_credit_code'),
        '企业通讯地址': _pick(user, 'business_address', 'address'),
        '邮政编码': _pick(cf, 'postalCode'),
        '企业联系电话': _pick(user, 'business_phone', 'phone'),
        '电子邮箱': _pick(user, 'email'),
        '企业经营状态': _OPERATING_STATUS_LABELS.get(status, status) if status else '',
        '企业主营业务活动': _pick(cf, 'mainBusiness') or _pick(user, 'business_scope'),
    }
    # 只保留实际查得到的信息项，避免调用记录/回填建议里出现空白建议值
    return {k: v for k, v in values.items() if v != ''}


@router.get("/sources")
async def list_sources(request: Request, user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM integration_sources ORDER BY id").fetchall()]
    for row in rows:
        row['fields'] = _loads(row.pop('fields_json', '[]'), [])
    return {"code": 0, "data": rows}


@router.post("/fetch")
async def fetch_sources(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    codes = body.get('source_codes') or []
    mode = body.get('mode') or 'success'
    entity_id = body.get('entity_id') or 'DEMO-CZ-0001'
    if not codes:
        raise HTTPException(400, "请选择取数接口")
    if mode not in ('success', 'timeout', 'unauthorized'):
        raise HTTPException(400, "mode 只能是 success/timeout/unauthorized")

    trace_id = 'TR-' + uuid.uuid4().hex[:12].upper()
    conn = database.get_connection()
    results = []
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with database.write_lock():
        with conn:
            for code in codes:
                src = conn.execute("SELECT * FROM integration_sources WHERE code=?", (code,)).fetchone()
                if not src:
                    continue
                if mode == 'timeout':
                    status, message, values = 'timeout', '接口调用超时（3s），保留上次值', {}
                elif mode == 'unauthorized':
                    status, message, values = 'unauthorized', '企业未授权共享，未写入任何接口值', {}
                else:
                    # M1 企业基本信息按当前登录账户实时返回，其余接口仍用演示模拟值
                    values = (company_basic_values(user) if code == 'M1'
                              else DEMO_VALUES.get(code, {}))
                    status, message = 'success', '取数成功'
                conn.execute(
                    "INSERT INTO integration_calls (trace_id, source_code, entity_id, status, duration_ms, message, value_json, called_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (trace_id, code, entity_id, status, 120 if status == 'success' else 3000,
                     message, json.dumps(values, ensure_ascii=False), now),
                )
                conn.execute(
                    "UPDATE integration_sources SET last_status=?, last_sync_at=?, last_count=? WHERE code=?",
                    (status, now if status == 'success' else '', len(values), code),
                )
                results.append({
                    'code': code, 'name': src['name'], 'department': src['department'],
                    'status': status, 'message': message, 'values': values,
                    'source_label': f"来源：{src['name']}", 'trace_id': trace_id,
                })
    return {"code": 0, "data": {"trace_id": trace_id, "results": results}}


@router.get("/calls")
async def list_calls(request: Request, trace_id: str = None, entity_id: str = None,
                     user: dict = Depends(_require_apikey)):
    sql = "SELECT * FROM integration_calls WHERE 1=1"
    args = []
    if trace_id:
        sql += " AND trace_id=?"; args.append(trace_id)
    if entity_id:
        sql += " AND entity_id=?"; args.append(entity_id)
    sql += " ORDER BY id DESC LIMIT 30"
    conn = database.get_connection()
    rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
    for row in rows:
        row['values'] = _loads(row.pop('value_json', '{}'), {})
    return {"code": 0, "data": rows}


# 市监年报（企业数据填报一件事 · 模板 11）专项接口回填建议。
# code 必须是模板版本里的真实信息项编码，取数面板 resolveCode 才能找到对应字段；
# 显示名带口径后缀，避免与原有 5 条建议在表格里重名（前端 rowKey 用 field）。
# 条目：code, 信息项显示名, 来源简称, 来源平台, 建议值, 口径说明, 阈值, 级别
# M1 的建议值留 None：企业基本信息由 company_basic_values(user) 按登录账户注入，
# 账户档案里查不到的信息项不生成建议，避免把某一家演示企业的数据写死在这里。
_REPORT_INTERFACE_ITEMS = [
    # M1 市场主体综合管理平台 → 企业基本信息（部分信息项）
    ('ENTNAME', '企业名称', '市场主体 M1', '市场主体综合管理平台',
     None, '登记机关登记名称，建议直接沿用', '', 'ok'),
    ('UNISCID', '统一社会信用代码/注册号', '市场主体 M1', '市场主体综合管理平台',
     None, '登记主体唯一标识，请勿手工改写', '', 'ok'),
    ('ADDR', '企业通讯地址', '市场主体 M1', '市场主体综合管理平台',
     None, '登记/年报通信地址，建议沿用', '', 'ok'),
    ('POSTALCODE', '邮政编码', '市场主体 M1', '市场主体综合管理平台',
     None, '与通讯地址所属区域一致', '', 'ok'),
    ('TEL', '企业联系电话', '市场主体 M1', '市场主体综合管理平台',
     None, '联络员电话，如已变更请更正', '', 'ok'),
    ('EMAIL', '电子邮箱', '市场主体 M1', '市场主体综合管理平台',
     None, '用于年报公示联络', '', 'ok'),
    ('MAINBUSIACT', '企业主营业务活动', '市场主体 M1', '市场主体综合管理平台',
     None, '取自经营范围主营项，可据实调整', '', 'ok'),
    # S4 社保缴纳数据 → 从业人数（部分信息项）
    ('EMPNUM', '从业人数（社保缴纳口径）', '社保 S4', '社保缴纳数据',
     42, '社保缴纳人数仅作参考，年报按实际用工人数填写', '±30%', 'warn'),
    ('WOMEMPNUM', '(其中女性从业人数)', '社保 S4', '社保缴纳数据',
     18, '社保缴纳明细中的女性参保人数', '±30%', 'ok'),
    ('COLGRANUM', '高校毕业生人数（经营者）', '社保 S4', '社保缴纳数据',
     6, '按社保缴纳台账统计', '±30%', 'ok'),
    ('COLEMPLNUM', '高校毕业生人数（雇工）', '社保 S4', '社保缴纳数据',
     5, '按社保缴纳台账统计', '±30%', 'ok'),
    ('RETSOLNUM', '退役士兵人数（经营者）', '社保 S4', '社保缴纳数据',
     2, '按社保缴纳台账统计', '±30%', 'ok'),
    ('DISPERNUM', '残疾人数（经营者）', '社保 S4', '社保缴纳数据',
     1, '按社保缴纳台账统计', '±30%', 'ok'),
    # M2 市场主体综合管理平台 → 股东及出资信息
    ('INVNAME', '股东（发起人）姓名或名称', '市场主体 M2', '市场主体综合管理平台',
     '郴州星河投资合伙企业（有限合伙）', '登记在册股东，多名股东请逐条添加', '', 'ok'),
    ('LISUBCONAM', '认缴出资额', '市场主体 M2', '市场主体综合管理平台',
     800.0, '章程记载的认缴出资额（万元）', '±10%', 'ok'),
    ('SUBCONDATE', '认缴出资时间', '市场主体 M2', '市场主体综合管理平台',
     '2025-06-30', '章程约定的认缴出资到期日', '', 'ok'),
    ('LIACCONAM', '实缴出资额', '市场主体 M2', '市场主体综合管理平台',
     800.0, '已实缴到位金额（万元）', '±10%', 'ok'),
    ('ACCONDATE', '实缴出资时间', '市场主体 M2', '市场主体综合管理平台',
     '2025-06-30', '验资/到账日期', '', 'ok'),
    # T4 税务申报数据 → 资产状况信息
    ('ASSGRO', '资产总额（税务申报口径）', '税务 T4', '税务申报数据',
     3250.0, '取税务申报资产负债表期末数（万元）', '±10%', 'warn'),
    ('LIAGRO', '负债总额', '税务 T4', '税务申报数据',
     1150.0, '与资产总额同一报表口径', '±10%', 'ok'),
    ('MAIBUSINC', '其中主营业务收入', '税务 T4', '税务申报数据',
     4980.0, '利润表主营收入（万元）', '±10%', 'ok'),
    ('PROGRO', '利润总额', '税务 T4', '税务申报数据',
     420.0, '利润表利润总额（万元）', '±10%', 'ok'),
    ('NETINC', '净利润', '税务 T4', '税务申报数据',
     315.0, '利润表净利润（万元）', '±10%', 'ok'),
    ('TOTEQU', '所有者权益合计', '税务 T4', '税务申报数据',
     2100.0, '资产总额减负债总额，口径自洽', '±10%', 'ok'),
    # E1 特种设备监管平台 → 特种设备信息
    ('SPEEQUIPMENTUSAGE', '办理使用登记特种设备总台（套）数', '特种设备 E1', '特种设备监管平台',
     6, '监管平台在册已登记设备', '±10%', 'ok'),
    ('SPEEQUIPMENTVALID', '检验有效期内特种设备总台（套）数', '特种设备 E1', '特种设备监管平台',
     6, '检验合格且在有效期内', '±10%', 'ok'),
]


# 接口中文名：来源说明只展示「平台 · 接口中文名」，不暴露接口编码和取数时间
_INTERFACE_NAMES = {
    'M1': '市场主体登记基本信息',
    'S4': '社保缴纳从业人数明细',
    'M2': '股东及出资信息',
    'T4': '税务申报资产状况',
    'E1': '特种设备使用登记与检验',
}


def _report_interface_suggestions(user=None):
    """把专项接口数据转成取数面板可回填的建议项（同时供聊天推荐、历史候选复用）。

    M1 企业基本信息的建议值按当前登录账户档案动态注入；账户里查不到的信息项
    直接跳过，不再生成任何写死的演示值。其余接口仍为演示模拟数据。
    """
    profile = company_basic_values(user)
    out = []
    for code, field, source, platform, suggested, advice, threshold, level in _REPORT_INTERFACE_ITEMS:
        tag = source.split()[-1]  # '市场主体 M1' → 'M1'
        if tag == 'M1':
            suggested = profile.get(_M1_FIELD_BY_CODE.get(code))
            if suggested in (None, ''):
                continue
        out.append({
            'field': field, 'code': code, 'source': source,
            'current': '', 'suggested': suggested,
            'diff': '—', 'threshold': threshold, 'level': level,
            'advice': advice,
            # 信息项下的来源说明不带接口 ID 与时间，避免展示内部编码
            'source_label': f'{platform} · {_INTERFACE_NAMES.get(tag, source)}',
        })
    return out


def build_suggestions(user=None):
    """差异规则 + 专项接口建议，返回可直接回填的建议值与口径说明（供其它路由复用）。

    user 为当前登录账户（X-API-Key 解析出的 users 行）；传入后 M1 企业基本信息
    建议会按该账户动态生成。历史候选、聊天推荐等复用点应一并传入。
    """
    conn = database.get_connection()
    row = conn.execute(
        "SELECT value_json FROM integration_calls WHERE status='success' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    values = _loads(row['value_json'], {}) if row else {}
    # 与演示主体「郴州鑫盛电子有限公司」2025 年度草稿口径保持一致
    t1 = 5100.0
    t2_assets = 3250.0
    t2_debt = 1150.0
    s1 = 38
    own = {'营业总收入': 4780.0, '资产总额': 3180.0, '负债总额': 1220.0, '从业人数': 42, '社保参保人数': 38}
    items = [
        {'field': '营业总收入', 'code': 'VENDINC', 'source': '税务 T1', 'current': own['营业总收入'], 'suggested': t1,
         'diff': f"{round((t1 - own['营业总收入']) / own['营业总收入'] * 100, 1)}%", 'threshold': '±5%',
         'level': 'warn', 'advice': '差异超阈，请核实含税/不含税口径后确认', 'source_label': '税务共享数据 · 增值税申报销售额'},
        {'field': '纳税总额', 'code': 'RATGRO', 'source': '税务 T3', 'current': 168.0, 'suggested': 175.0,
         'diff': '4.2%', 'threshold': '±30%', 'level': 'ok', 'advice': '与营收比值处于区间内', 'source_label': '税务共享数据 · 纳税总额与信用等级'},
        {'field': '从业人数', 'code': 'EMPNUM', 'source': '社保 S1', 'current': own['从业人数'], 'suggested': s1,
         'diff': f"{round((s1 - own['从业人数']) / own['从业人数'] * 100, 1)}%", 'threshold': '±30%',
         'level': 'ok', 'advice': '社保仅作参考值，年报按实际用工人数填写', 'source_label': '社保共享数据 · 参保人数'},
        {'field': '社保参保人数', 'source': '社保 S1', 'current': own['社保参保人数'], 'suggested': s1,
         'diff': '0.0%', 'threshold': '±30%', 'level': 'ok', 'advice': '建议沿用接口值并标注来源', 'source_label': '社保共享数据 · 参保人数'},
        {'field': '资产总额', 'code': 'ASSGRO', 'source': '税务 T2', 'current': own['资产总额'], 'suggested': t2_assets,
         'diff': f"{round((t2_assets - own['资产总额']) / own['资产总额'] * 100, 1)}%", 'threshold': '±10%', 'level': 'ok',
         'advice': (t2_debt < t2_assets) and '资产负债结构正常' or '资产小于负债，请核实对外担保',
         'source_label': '税务共享数据 · 财务报表主要指标'},
    ]
    return items + _report_interface_suggestions(user)


@router.get("/suggestions")
async def suggestions(request: Request, entity_id: str = None, user: dict = Depends(_require_apikey)):
    return {"code": 0, "data": {
        "entity_id": entity_id or 'DEMO-CZ-0001',
        "items": build_suggestions(user),
        "note": "数据口径见附注",
    }}
