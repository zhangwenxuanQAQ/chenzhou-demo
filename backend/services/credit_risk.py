"""信用风险分类 · 统一数据口径服务

分类分级监管（统计看板 / 查询清单）与决策大屏共用这一份口径，避免"两端各说各话"：

- 基线：辖区经营主体 14,860 户、应报 11,240 户、已报 8,706 户；
- 增量：每有一条年报提交（status 变为 submitted / published），已报 +1、未报 -1，
  且该主体信用等级上调一级（年报及时公示是信用风险分类的加分项）；
- 所有派生指标（报送率、A/B/C/D 占比、区域 / 行业 / 类型分布）均由基线 + 增量推导，
  区域、行业用最大余数法分配，保证"总数 = 各分项之和"，大屏和监管页永远对得上。

前端 frontend/src/pages/supervision/creditRiskData.js 中的配额常量与本文件保持一致；
本文件是统计口径的唯一权威来源。
"""
from datetime import datetime

TOTAL = 14860
SHOULD_REPORT = 11240
BASE_REPORTED = 8706

LEVEL_BASE = {'A': 8916, 'B': 3715, 'C': 1486, 'D': 743}

TYPE_QUOTA = [
    ('企业', 6240), ('个体工商户', 7430),
    ('农民专业合作社', 892), ('分支机构', 298),
]

REGION_QUOTA = [
    ('北湖区', 3120), ('苏仙区', 2480), ('资兴市', 1560), ('桂阳县', 1430),
    ('宜章县', 1210), ('永兴县', 1180), ('嘉禾县', 890), ('临武县', 830),
    ('汝城县', 760), ('桂东县', 620), ('安仁县', 780),
]

INDUSTRY_QUOTA = [
    ('批发和零售业', 3420), ('居民服务、修理和其他服务业', 2594),
    ('住宿和餐饮业', 1864), ('农、林、牧、渔业', 1420),
    ('制造业', 1362), ('建筑业', 1180),
    ('交通运输、仓储和邮政业', 980), ('信息传输、软件和信息技术服务业', 860),
    ('房地产业', 760), ('金融业', 420),
]

REG_STATUS_QUOTA = [
    ('存续（在营、开业、在册）', 14200), ('停业', 300), ('注销', 200), ('吊销', 160),
]

REPORT_STATUS_QUOTA = [
    ('已按时公示', 8124), ('补报后公示', 582), ('未公示', 2534), ('无需报送', 3620),
]

# 已报主体的异常/失信/处罚画像（基线）
ABNORMAL_COUNT = 892
DISHONESTY_COUNT = 238
PENALIZED_COUNT = 1189

# 等级上调规则：年报及时公示 → 信用加分，最多升到 A 类
UPGRADE = {'D': 'C', 'C': 'B', 'B': 'A', 'A': 'A'}

# 区域报送率相对系数（用于区域排名，归一化后仍保证合计等于全局已报）
REGION_BIAS = {
    '北湖区': 1.020, '苏仙区': 1.032, '资兴市': 1.005, '桂阳县': 0.992,
    '永兴县': 0.976, '宜章县': 0.958, '嘉禾县': 0.981, '临武县': 0.988,
    '汝城县': 0.972, '安仁县': 0.968, '桂东县': 0.983,
}

LEVEL_LABEL = {'A': 'A 级', 'B': 'B 级', 'C': 'C 级', 'D': 'D 级'}


def _now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def ensure_schema(conn):
    """报送事件表：一条已公示年报对应一条事件，report_id 唯一保证幂等。"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS credit_risk_report_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER UNIQUE,
            user_id INTEGER,
            subject_name TEXT,
            credit_code TEXT,
            from_level TEXT,
            to_level TEXT,
            created_at TEXT
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_credit_risk_events_code "
        "ON credit_risk_report_events(credit_code)"
    )


def record_submission(conn, report, user=None):
    """年报提交 → 记一条报送事件（幂等）。返回是否新增。"""
    ensure_schema(conn)
    report_id = report.get('id')
    if not report_id:
        return False
    hit = conn.execute(
        "SELECT id FROM credit_risk_report_events WHERE report_id=?", (report_id,)
    ).fetchone()
    if hit:
        return False

    user = user or {}
    # 主体标识优先级：账号企业名 → 报告 username（通常是统一社会信用代码）→ 报告名
    subject_name = (user.get('company_name') or report.get('username')
                    or report.get('name') or '').strip()
    credit_code = (user.get('unified_credit_code') or '').strip()
    if not credit_code and report.get('username', '').startswith('91'):
        credit_code = str(report.get('username')).strip()

    # 找到监管库中对应主体，取其当前信用等级作为上调起点
    row = None
    if credit_code:
        row = conn.execute(
            "SELECT credit_level FROM supervision_subjects WHERE credit_code=?",
            (credit_code,),
        ).fetchone()
    if not row and subject_name:
        row = conn.execute(
            "SELECT credit_level FROM supervision_subjects WHERE name=?",
            (subject_name,),
        ).fetchone()
    from_level = (row['credit_level'] if row else None) or 'C'
    from_level = str(from_level).upper()[:1]
    if from_level not in UPGRADE:
        from_level = 'C'
    to_level = UPGRADE[from_level]

    conn.execute(
        "INSERT OR IGNORE INTO credit_risk_report_events "
        "(report_id, user_id, subject_name, credit_code, from_level, to_level, created_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (report_id, user.get('id') or report.get('user_id'), subject_name,
         credit_code, from_level, to_level, _now()),
    )
    return True


def revoke_submission(conn, report_id):
    """年报撤回 / 退回暂存 → 撤销对应事件。"""
    ensure_schema(conn)
    cur = conn.execute(
        "DELETE FROM credit_risk_report_events WHERE report_id=?", (report_id,)
    )
    return cur.rowcount > 0


def events(conn):
    ensure_schema(conn)
    rows = conn.execute(
        "SELECT report_id, user_id, subject_name, credit_code, from_level, to_level, created_at "
        "FROM credit_risk_report_events ORDER BY id"
    ).fetchall()
    return [dict(r) for r in rows]


def _allocate(entries, target):
    """按配额比例把 target 分配到各项，最大余数法保证合计精确等于 target。"""
    base_sum = sum(v for _, v in entries) or 1
    raw = [(name, target * v / base_sum) for name, v in entries]
    out = [(name, int(v)) for name, v in raw]
    remain = target - sum(v for _, v in out)
    order = sorted(
        range(len(raw)), key=lambda i: raw[i][1] - int(raw[i][1]), reverse=True
    )
    for i in order[:max(0, remain)]:
        out[i] = (out[i][0], out[i][1] + 1)
    return out


def _allocate_bias(entries, target, bias):
    """按配额 × 区域系数分配，归一化后合计仍精确等于 target。"""
    weighted = [(name, v * bias.get(name, 1.0)) for name, v in entries]
    total_w = sum(v for _, v in weighted) or 1
    raw = [(name, target * v / total_w) for name, v in weighted]
    out = [(name, int(v)) for name, v in raw]
    remain = target - sum(v for _, v in out)
    order = sorted(
        range(len(raw)), key=lambda i: raw[i][1] - int(raw[i][1]), reverse=True
    )
    for i in order[:max(0, remain)]:
        out[i] = (out[i][0], out[i][1] + 1)
    return out


def summary(conn):
    """统一口径汇总：基线 + 报送事件增量，所有分项自洽。"""
    evs = events(conn)
    # 同一主体只上调一次等级（多份年报不重复加分），但每条已公示年报都算"已报"
    upgraded = set()
    levels = dict(LEVEL_BASE)
    for ev in evs:
        key = ev.get('credit_code') or ev.get('subject_name') or ev.get('report_id')
        if key in upgraded:
            continue
        upgraded.add(key)
        frm = (ev.get('from_level') or 'C').upper()[:1]
        if frm not in UPGRADE:
            frm = 'C'
        to = UPGRADE[frm]
        if levels.get(frm, 0) > 0:
            levels[frm] -= 1
            levels[to] = levels.get(to, 0) + 1

    added = len(evs)
    reported = min(BASE_REPORTED + added, SHOULD_REPORT)
    not_reported = SHOULD_REPORT - reported
    no_need = TOTAL - SHOULD_REPORT
    rate = round(reported / SHOULD_REPORT * 10000) / 100 if SHOULD_REPORT else 0.0

    # 报送状态：已按时 + 补报 = 已报；未公示 = 未报
    on_time, late = REPORT_STATUS_QUOTA[0][1], REPORT_STATUS_QUOTA[1][1]
    report_status = [
        ('已按时公示', on_time + added),
        ('补报后公示', late),
        ('未公示', not_reported),
        ('无需报送', no_need),
    ]

    region_should = _allocate(REGION_QUOTA, SHOULD_REPORT)
    region_reported = _allocate_bias(
        [(n, s) for n, s in region_should], reported, REGION_BIAS
    )
    regions = []
    for (name, quota), (_, should), (_, rep) in zip(REGION_QUOTA, region_should, region_reported):
        regions.append({
            'name': name,
            'value': quota,
            'rate': round(quota / TOTAL * 100, 1),
            'should': should,
            'reported': rep,
            'reportRate': round(rep / should * 10000) / 100 if should else 0.0,
        })

    industries = [
        {'name': n, 'value': v, 'rate': round(v / TOTAL * 100, 1)}
        for n, v in INDUSTRY_QUOTA
    ]

    return {
        'total': TOTAL,
        'shouldReport': SHOULD_REPORT,
        'reported': reported,
        'notReported': not_reported,
        'noNeedReport': no_need,
        'reportRate': rate,
        'baseReported': BASE_REPORTED,
        'addedBySubmission': added,
        'levels': levels,
        'levelList': [
            {'name': LEVEL_LABEL[k], 'key': k, 'value': levels[k],
             'rate': round(levels[k] / TOTAL * 100, 1)}
            for k in ('A', 'B', 'C', 'D')
        ],
        'types': [
            {'name': n, 'value': v, 'rate': round(v / TOTAL * 100, 1)}
            for n, v in TYPE_QUOTA
        ],
        'regions': regions,
        'industries': industries,
        'regStatus': [
            {'name': n, 'value': v, 'rate': round(v / TOTAL * 100, 1)}
            for n, v in REG_STATUS_QUOTA
        ],
        'reportStatus': [
            {'name': n, 'value': v, 'rate': round(v / SHOULD_REPORT * 100, 1)}
            for n, v in report_status
        ],
        'abnormal': ABNORMAL_COUNT,
        'dishonesty': DISHONESTY_COUNT,
        'penalized': PENALIZED_COUNT,
        'events': evs,
        'updatedAt': _now(),
    }


def reportable_subjects(conn, limit=200):
    """已提交年报的主体名单（大屏预警 / 监管页展示用）。"""
    return events(conn)[:limit]
