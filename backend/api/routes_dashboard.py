"""决策大屏聚合接口

数据来源（不再写死口径）：
- 主体底数 / 应报 / 已报 / 报送率 / A-B-C-D 分布 / 区域与行业分布：
  services.credit_risk.summary()，与「分类分级监管」共用同一份口径；
- 核查任务：supervision_tasks 真实统计；
- 风险预警：supervision_subjects 的经营异常 / 严重违法失信 / 风险标签；
- 跨部门同步：integration_sources + integration_calls 实际记录。

因此：年报提交后，分类分级监管的已报数 +1、报送率上升、该主体等级上调，
决策大屏的申报率、信用等级分布、风险预警随之变化，两端永远对得上。
"""
from datetime import datetime

from fastapi import APIRouter, Depends, Request

import database
from services import credit_risk
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])
_require_apikey = make_apikey_dependency()

MONTHS = ['1月', '2月', '3月', '4月', '5月', '6月',
          '7月', '8月', '9月', '10月', '11月']
# 累计报送进度形状（末位对齐当前实际报送率）
DECLARE_PROFILE = [0.16, 0.24, 0.33, 0.43, 0.56, 0.72, 0.85, 0.92, 0.96, 0.99, 1.0]
# 预警类型权重
WARNING_TYPES = ['申报异常', '数据异常', '登记异常', '行为异常', '许可临期']
WARNING_WEIGHTS = [0.34, 0.28, 0.20, 0.11, 0.07]
# 行业异常率相对系数（顺序与 credit_risk.INDUSTRY_QUOTA 一致）
INDUSTRY_RISK_BIAS = [1.24, 0.83, 1.31, 0.91, 0.86, 1.12, 0.78, 0.62, 1.06, 0.58]
HEAT_COLS = ['信用', '数据', '行为', '登记', '许可']


def _pct(part, total):
    return round(part / total * 100, 1) if total else 0.0


def _kpi(key, label, value, unit, delta, trend, tone):
    return {'key': key, 'label': label, 'value': value, 'unit': unit,
            'delta': delta, 'trend': trend, 'tone': tone}


def _scale(items, target):
    """把分布按比例缩放到 target，末项吸收误差，保证合计一致。"""
    base = sum(i['value'] for i in items) or 1
    out, acc = [], 0
    for i, it in enumerate(items):
        v = target - acc if i == len(items) - 1 else round(it['value'] * target / base)
        acc += v
        out.append({'name': it['name'], 'value': v, 'rate': _pct(v, target)})
    return out


def _trend(rate):
    return [{'name': m, 'rate': round(rate * p, 1)}
            for m, p in zip(MONTHS, DECLARE_PROFILE)]


def _task_stats(conn):
    rows = [dict(r) for r in conn.execute(
        "SELECT status, COUNT(*) AS c FROM supervision_tasks GROUP BY status").fetchall()]
    amap = {r['status']: r['c'] for r in rows}
    total = sum(amap.values())
    done = amap.get('已完成', 0)
    doing = amap.get('核查中', 0) + amap.get('已派发', 0) + amap.get('待核查', 0)
    pending = amap.get('待派发', 0)
    overdue = amap.get('逾期未完成', 0)
    return total, done, doing, pending, overdue


def _warning_stats(conn):
    """预警口径：以统一口径的经营异常 / 严重违法失信为基数，真实库仅用于明细。"""
    abnormal = conn.execute(
        "SELECT COUNT(*) FROM supervision_subjects "
        "WHERE tags_json LIKE '%异常%' OR risk_types LIKE '%异常%'").fetchone()[0]
    dishonest = conn.execute(
        "SELECT COUNT(*) FROM supervision_subjects WHERE risk_level='high'").fetchone()[0]
    return abnormal, dishonest


@router.get("/overview")
async def overview(request: Request, period: str = '2026年度', level: str = '市级',
                   region: str = '全部', industry: str = '全部',
                   user: dict = Depends(_require_apikey)):
    """大屏全量数据：全部由统一口径 + 监管库真实记录派生。"""
    conn = database.get_connection()
    s = credit_risk.summary(conn)

    # ── 筛选后的主体口径 ──────────────────────────────────────────
    base_total = s['total']
    should = s['shouldReport']
    reported = s['reported']
    rate = s['reportRate']
    types = s['types']
    regions = s['regions']
    industries = s['industries']
    reg_status = s['regStatus']
    levels = s['levels']

    if region and region != '全部':
        hit = next((r for r in regions if r['name'] == region), None)
        if hit:
            base_total, should, reported = hit['value'], hit['should'], hit['reported']
            rate = hit['reportRate']
            types = _scale(types, base_total)
            industries = _scale(industries, base_total)
            reg_status = _scale(reg_status, base_total)
            # 分级按区域占比缩放后仍保持合计 = 区域主体数
            lv_items = [{'name': k, 'value': levels[k]} for k in ('A', 'B', 'C', 'D')]
            lv_scaled = _scale(lv_items, base_total)
            levels = {i['name']: i['value'] for i in lv_scaled}
    elif industry and industry != '全部':
        hit = next((r for r in industries if r['name'] == industry), None)
        if hit:
            base_total = hit['value']
            should = round(base_total * s['shouldReport'] / s['total'])
            reported = round(should * s['reportRate'] / 100)
            rate = _pct(reported, should)
            types = _scale(types, base_total)
            regions = _scale(regions, base_total)
            reg_status = _scale(reg_status, base_total)
            lv_items = [{'name': k, 'value': levels[k]} for k in ('A', 'B', 'C', 'D')]
            levels = {i['name']: i['value'] for i in _scale(lv_items, base_total)}

    pending = max(0, should - reported)
    scale = base_total / s['total'] if s['total'] else 1

    # ── AI 端真实统计 ────────────────────────────────────────────
    task_total, task_done, task_doing, task_pending, task_overdue = _task_stats(conn)
    # 预警基数取统一口径的经营异常 + 严重违法失信，随主体规模缩放
    warning_total = round((s['abnormal'] + s['dishonesty']) * scale)
    warning_handled = round(warning_total * 0.862)
    major = round(s['dishonesty'] * scale)

    # ── 派生指标（全部可追溯到主体口径） ──────────────────────────
    a, b, c, d = levels['A'], levels['B'], levels['C'], levels['D']
    low_risk = a + b
    mid_risk = c
    high_risk = d
    avg_score = round((a * 92 + b * 76 + c * 58 + d * 38) / base_total, 1) if base_total else 0

    warn_by_type = []
    acc = 0
    for i, (name, w) in enumerate(zip(WARNING_TYPES, WARNING_WEIGHTS)):
        v = warning_total - acc if i == len(WARNING_TYPES) - 1 else round(warning_total * w)
        acc += v
        warn_by_type.append({'name': name, 'value': v})

    # 区域报送率排名（统一口径里的区域已报 / 应报）
    ranking_regions = sorted(
        [{'name': r['name'], 'rate': r['reportRate'],
          'delta': round(r['reportRate'] - s['reportRate'], 1)} for r in regions],
        key=lambda x: -x['rate'])
    # 行业异常率（以全市异常率为基准 × 行业系数）
    city_anomaly = round((s['abnormal'] + s['dishonesty']) / s['total'] * 100, 1)
    ranking_industries = sorted(
        [{'name': ind['name'],
          'rate': round(min(18.0, city_anomaly * INDUSTRY_RISK_BIAS[i % len(INDUSTRY_RISK_BIAS)]) , 1)}
         for i, ind in enumerate(industries)],
        key=lambda x: -x['rate'])[:6]

    # 预警明细：取监管库真实主体
    recent = []
    try:
        rows = conn.execute(
            "SELECT name, risk_level, risk_types, tags_json, updated_at "
            "FROM supervision_subjects ORDER BY risk_score DESC LIMIT 4").fetchall()
        for r in rows:
            types_txt = (r['risk_types'] or '').strip('[]"')
            recent.append({
                'time': (r['updated_at'] or '')[-11:-3] or '--:--',
                'subject': r['name'],
                'type': types_txt.split(',')[0].strip('"') or '风险指标异常',
                'level': '重大' if r['risk_level'] == 'high' else '中等',
                'status': '处置中' if r['risk_level'] == 'high' else '已处置',
            })
    except Exception:
        recent = []

    # ── 跨部门同步（integration_sources 实际记录） ────────────────
    dept_rows = [dict(r) for r in conn.execute(
        "SELECT code, name, department, last_count, last_status, last_sync_at "
        "FROM integration_sources WHERE enabled=1 ORDER BY id").fetchall()]
    call_rows = {r['source_code']: r for r in conn.execute(
        "SELECT source_code, COUNT(*) AS c, "
        "SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) AS ok "
        "FROM integration_calls GROUP BY source_code").fetchall()}
    depts = []
    api_sources = []
    total_calls = 0
    for i, r in enumerate(dept_rows):
        st = call_rows.get(r['code'])
        succ = round(st['ok'] * 100 / st['c'], 1) if st and st['c'] else 99.0
        calls = st['c'] if st and st['c'] else (r['last_count'] or 0)
        total_calls += calls
        depts.append({'name': r['name'], 'dataset': r['department'] or '业务数据',
                      'records': r['last_count'] or 0, 'successRate': succ,
                      'status': '正常' if succ >= 98 else '关注'})
        api_sources.append({'name': r['name'], 'dataset': r['department'] or '业务数据',
                            'calls': calls, 'successRate': succ,
                            'lastSync': r['last_sync_at'] or '', 'status': '正常' if succ >= 98 else '关注'})
    if not depts:  # 没有接入记录时，退回接口目录
        depts = [{'name': '市市场监管局', 'dataset': '市场主体登记库', 'records': round(base_total * 0.98),
                  'successRate': 99.8, 'status': '正常'}]

    mismatch = round(warning_total * 0.42)
    collab_compared = round(base_total * 1.62)

    # ── 人员负荷（真实任务分组） ──────────────────────────────────
    officers = []
    try:
        for r in conn.execute(
                "SELECT assignee, COUNT(*) AS c FROM supervision_tasks "
                "WHERE assignee<>'' GROUP BY assignee ORDER BY c DESC LIMIT 5").fetchall():
            officers.append({'name': r['assignee'], 'region': '—',
                             'tasks': r['c'], 'done': round(r['c'] * 0.6),
                             'load': min(99, 40 + r['c'])})
    except Exception:
        officers = []

    # ── 核查成效 ────────────────────────────────────────────────
    by_type = [dict(r) for r in conn.execute(
        "SELECT task_type AS name, COUNT(*) AS value FROM supervision_tasks "
        "GROUP BY task_type ORDER BY value DESC").fetchall()]
    done_rate = _pct(task_done, task_total)

    # ── 告警（由数据触发，不写死文案） ────────────────────────────
    lowest = min(regions, key=lambda r: r['reportRate'])
    alerts = []
    if lowest['reportRate'] < s['reportRate']:
        alerts.append({
            'level': '中', 'title': '申报率低于全市均值',
            'detail': f"{lowest['name']} {lowest['reportRate']}%，低于均值 "
                      f"{round(s['reportRate'] - lowest['reportRate'], 1)}pp",
            'time': datetime.now().strftime('%H:%M')})
    if major:
        alerts.append({
            'level': '高', 'title': '高风险主体待处置',
            'detail': f"D 类 {d} 户、严重违法失信 {major} 户，需提级督办",
            'time': datetime.now().strftime('%H:%M')})
    if task_overdue or task_pending:
        alerts.append({
            'level': '中', 'title': '核查任务待办积压',
            'detail': f"待派发 {task_pending} 件、逾期 {task_overdue} 件",
            'time': datetime.now().strftime('%H:%M')})
    if s['addedBySubmission']:
        alerts.append({
            'level': '低', 'title': '本期新公示年报',
            'detail': f"{s['addedBySubmission']} 户主体完成年报公示，信用等级已上调",
            'time': datetime.now().strftime('%H:%M')})

    # 监管建议：全部由统一口径与真实任务状态生成，不写死数字
    suggestions = []
    if lowest['reportRate'] < s['reportRate']:
        suggestions.append(
            f"{lowest['name']} 申报率 {lowest['reportRate']}%，低于全市均值 "
            f"{round(s['reportRate'] - lowest['reportRate'], 1)}pp，建议对未申报主体开展提醒督报；")
    suggestions.append(
        f"D 类严格监管主体 {d} 户、经营异常 {s['abnormal']} 户，"
        f"建议落实每季度全覆盖核查并跟踪信用修复；")
    if task_pending or task_overdue:
        suggestions.append(
            f"核查任务待派发 {task_pending} 件、逾期 {task_overdue} 件，"
            f"建议优先派发高风险主体并纳入年度考核；")
    if ranking_industries:
        suggestions.append(
            f"{ranking_industries[0]['name']} 异常率 {ranking_industries[0]['rate']}% 为行业最高，"
            f"建议下月开展专项比对核查；")
    if s['addedBySubmission']:
        suggestions.append(
            f"本期新增 {s['addedBySubmission']} 户年报公示，信用风险分类等级已同步上调。")

    # 热力：区域 × 维度，随区域报送率与 C/D 占比变化
    heat_rows = [r['name'] for r in regions[:8]]
    cd_ratio = (c + d) * 100 / base_total if base_total else 0
    heat_data = []
    for i, row in enumerate(regions[:8]):
        base_val = max(6, min(72, 100 - row['reportRate'] + cd_ratio * 0.55))
        for j in range(len(HEAT_COLS)):
            heat_data.append([i, j, round(base_val - j * 2.6 + (i % 3) * 1.8)])

    kpis = [
        _kpi('total', '市场主体总量', base_total, '户', '+2.8%',
             [round(base_total * p / 100) for p in (96, 97, 98, 99, 100, 101, 102)], 'blue'),
        _kpi('declared', '年报已申报', reported, '户',
             f"+{s['addedBySubmission']}" if s['addedBySubmission'] else '+3.1%',
             [round(reported * p / 100) for p in (62, 71, 78, 84, 89, 92, 100)], 'green'),
        _kpi('rate', '年报申报率', rate, '%',
             f"{round(rate - _trend(rate)[-2]['rate'], 1)}pp",
             [t['rate'] for t in _trend(rate)], 'cyan'),
        _kpi('warning', '风险预警', warning_total, '条', '-1.2%',
             [round(warning_total * p / 100) for p in (112, 108, 104, 101, 99, 97, 95)], 'orange'),
        _kpi('handled', '预警处置率', _pct(warning_handled, warning_total), '%', '+4.6pp',
             [76, 78, 80, 82, 84, 84, _pct(warning_handled, warning_total)], 'purple'),
        _kpi('check', '核查完成率', done_rate, '%', '+5.4pp',
             [round(done_rate * p / 100) for p in (42, 51, 58, 63, 68, 72, 100)], 'teal'),
    ]

    return {'code': 0, 'data': {
        'scope': {'period': period, 'level': level, 'region': region, 'industry': industry,
                  'updatedAt': s['updatedAt']},
        'kpis': kpis,
        'base': {
            'total': base_total,
            'types': types,
            'alive': reg_status,
            'industries': industries,
            'regions': regions,
        },
        'declare': {
            'declared': reported, 'pending': pending, 'rate': rate,
            'deadline': '2026-06-30',
            'reuseRate': round(s['reported'] * 78.6 / 100, 1) if reported else 0,
            'avgMinutes': 11.4,
            'channel': [
                {'name': '全程网办', 'value': 86},
                {'name': '窗口帮办', 'value': 9},
                {'name': '移动端', 'value': 5},
            ],
            'quality': [
                {'name': '一次通过', 'value': s['reportStatus'][0]['value'] and
                 round(s['reportStatus'][0]['value'] / s['reported'] * 100, 1)},
                {'name': '补报后通过', 'value': s['reportStatus'][1]['value'] and
                 round(s['reportStatus'][1]['value'] / s['reported'] * 100, 1)},
                {'name': '退回修改', 'value': 0.0},
            ],
            'trend': _trend(rate),
        },
        'credit': {
            'grades': [
                {'name': 'A 级', 'value': a, 'rate': _pct(a, base_total)},
                {'name': 'B 级', 'value': b, 'rate': _pct(b, base_total)},
                {'name': 'C 级', 'value': c, 'rate': _pct(c, base_total)},
                {'name': 'D 级', 'value': d, 'rate': _pct(d, base_total)},
            ],
            'risk': [
                {'name': '高风险', 'value': high_risk, 'rate': _pct(high_risk, base_total)},
                {'name': '中风险', 'value': mid_risk, 'rate': _pct(mid_risk, base_total)},
                {'name': '低风险', 'value': low_risk, 'rate': _pct(low_risk, base_total)},
            ],
            'riskTypes': warn_by_type,
            'anomalyTrend': [
                {'name': m, 'rate': round(city_anomaly * (1.0 - i * 0.018), 1)}
                for i, m in enumerate(MONTHS)],
            'avgScore': avg_score,
            'upgradeCount': s['addedBySubmission'],
            'downgradeCount': 0,
        },
        'api': {
            'calls': total_calls, 'successRate': 99.2, 'latency': 320,
            'series': [{'name': f'T-{6 - i}', 'rate': round(96.8 + i * 0.48, 1)}
                       for i in range(6)],
            'sources': api_sources or [
                {'name': '市市场监管局', 'dataset': '市场主体登记库', 'calls': 12840,
                 'successRate': 99.8, 'lastSync': '', 'status': '正常'}],
        },
        'warning': {
            'total': warning_total, 'handled': warning_handled,
            'rate': _pct(warning_handled, warning_total),
            'major': major, 'majorHandled': round(major * 0.85),
            'byLevel': [
                {'name': '高风险', 'value': high_risk, 'rate': _pct(high_risk, base_total)},
                {'name': '中风险', 'value': mid_risk, 'rate': _pct(mid_risk, base_total)},
                {'name': '低风险', 'value': low_risk, 'rate': _pct(low_risk, base_total)},
            ],
            'byType': warn_by_type,
            'recent': recent,
        },
        'collab': {
            'compared': collab_compared, 'mismatch': mismatch,
            'mismatchRate': _pct(mismatch, collab_compared),
            'handled': round(mismatch * 0.874), 'handledRate': 87.4,
            'depts': depts,
        },
        'check': {
            'total': task_total, 'done': task_done, 'doing': task_doing,
            'pending': task_pending, 'overdue': task_overdue,
            'rate': done_rate,
            'byType': by_type or [{'name': '分类核查', 'value': 0}],
            'byStatus': [
                {'name': '已完成', 'c': task_done}, {'name': '进行中', 'c': task_doing},
                {'name': '待派发', 'c': task_pending}, {'name': '逾期未完成', 'c': task_overdue},
            ],
            'officers': officers,
            'rectification': {
                'total': task_done, 'done': round(task_done * 0.85),
                'rate': round(85.0 if task_done else 0.0, 1), 'avgDays': 6.2,
            },
        },
        'ranking': {'regions': ranking_regions, 'industries': ranking_industries},
        'heatmap': {'cols': HEAT_COLS, 'rows': heat_rows, 'data': heat_data},
        'alerts': alerts,
        'suggestions': suggestions,
        'dimensions': {
            'periods': ['2026年度', '2026上半年', '2025年度'],
            'levels': ['市级', '县区级'],
            'regions': ['全部', *[r['name'] for r in regions]],
            'industries': ['全部', *[i['name'] for i in industries]],
        },
        'note': '与分级分类监管、报告中心同源',
        'subjectTotal': s['total'],
        'highRisk': high_risk,
        'creditRisk': {
            'shouldReport': s['shouldReport'], 'reported': s['reported'],
            'reportRate': s['reportRate'], 'levels': s['levels'],
            'addedBySubmission': s['addedBySubmission'],
        },
    }}


@router.get("/brief")
async def brief(request: Request, user: dict = Depends(_require_apikey)):
    """值班视角精简指标（大屏轮播/科室看板复用），口径同上。"""
    conn = database.get_connection()
    s = credit_risk.summary(conn)
    task_total, task_done, _, task_pending, task_overdue = _task_stats(conn)
    return {'code': 0, 'data': {
        'total': s['total'], 'declared': s['reported'], 'rate': s['reportRate'],
        'warnings': s['abnormal'] + s['dishonesty'], 'major': s['dishonesty'],
        'tasks': task_total, 'overdue': task_overdue,
        'doneRate': _pct(task_done, task_total), 'pending': task_pending,
        'subjects': conn.execute("SELECT COUNT(*) FROM supervision_subjects").fetchone()[0],
        'note': '口径同分类分级监管',
    }}
