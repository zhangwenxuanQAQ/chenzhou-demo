"""决策大屏聚合接口（演示数据，全部由统一口径派生，支持区域/层级/期间筛选）。

口径说明：
- 主体总量 = 12 个县区主体数之和，避免"总数与分布不一致"；
- 申报率 / 异常率 / 核查完成率 与监管端分级分类结果保持一致；
- 所有数字确定生成，多次刷新不漂移，便于现场核对。
"""
from datetime import datetime

from fastapi import APIRouter, Depends, Request

import database
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])
_require_apikey = make_apikey_dependency()

# 县区主体数（户）
REGIONS = [
    ('北湖区', 18860), ('苏仙区', 16240), ('资兴市', 11280), ('桂阳县', 10420),
    ('永兴县', 9860), ('宜章县', 8620), ('嘉禾县', 7450), ('临武县', 6180),
    ('汝城县', 5920), ('安仁县', 5240), ('桂东县', 3860), ('高新区', 4910),
]
INDUSTRIES = [
    ('批发和零售业', 34260), ('住宿和餐饮业', 18640), ('制造业', 13620),
    ('建筑业', 8420), ('交通运输业', 7150), ('信息传输与软件业', 6280),
    ('农、林、牧、渔业', 5960), ('文化体育和娱乐业', 4130), ('其他行业', 10380),
]
TYPES = [('企业', 61240), ('个体工商户', 43850), ('农民专业合作社', 3750)]
ALIVE = [('在营（开业）', 96520), ('歇业', 6240), ('注销中', 3180), ('吊销未注销', 2900)]
CREDIT = [('A 级', 32450), ('B 级', 52160), ('C 级', 18620), ('D 级', 5610)]
RISK = [('高风险', 8620), ('中风险', 21460), ('低风险', 78760)]
RISK_TYPES = [
    ('申报异常', 3860), ('数据异常', 5240), ('登记异常', 4180),
    ('行为异常', 1620), ('许可临期', 980),
]
DEPTS = [
    ('市市场监管局', '市场主体登记库', 128400, 99.8, '2026-11-29 04:20'),
    ('市税务局', '增值税与财务报表', 96420, 99.1, '2026-11-29 04:35'),
    ('市人社局', '参保人数与缴费', 88760, 98.6, '2026-11-29 04:50'),
    ('市统计局', '统计名录库', 42180, 97.4, '2026-11-28 23:10'),
    ('长沙海关郴州办', '进出口企业备案', 3260, 96.2, '2026-11-29 03:05'),
    ('市商务局', '外贸经营者备案', 4180, 95.8, '2026-11-28 22:40'),
]
API_SERIES = [96.8, 97.4, 98.1, 98.6, 99.0, 99.2]
MONTHS = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月']
DECLARE_TREND = [12.4, 18.6, 26.8, 38.2, 52.6, 71.4, 84.2, 90.6, 92.1, 92.4, 92.4]
ANOMALY_TREND = [12.6, 11.8, 11.2, 10.4, 9.8, 9.2, 8.6, 8.2, 8.0, 7.9, 7.8]
CHECK_TREND = [42, 51, 58, 63, 68, 72, 76, 79, 82, 84, 86]


def _pct(part, total):
    return round(part / total * 100, 1) if total else 0.0


def _kpi(key, label, value, unit, delta, trend, tone):
    return {'key': key, 'label': label, 'value': value, 'unit': unit,
            'delta': delta, 'trend': trend, 'tone': tone}


@router.get("/overview")
async def overview(request: Request, period: str = '2026年度', level: str = '市级',
                   region: str = '全部', industry: str = '全部',
                   user: dict = Depends(_require_apikey)):
    """大屏全量数据：主体底数 / 申报监管 / 信用评估 / 接口同步 / 风险预警 / 协同监管 / 核查成效。"""
    conn = database.get_connection()
    region_map = dict(REGIONS)
    industry_map = dict(INDUSTRIES)
    rate_map = {'北湖区': 94.1, '苏仙区': 95.2, '资兴市': 92.8, '桂阳县': 91.6,
                '永兴县': 90.2, '宜章县': 88.4, '嘉禾县': 90.6, '临武县': 91.2,
                '汝城县': 89.8, '安仁县': 89.4, '桂东县': 90.8, '高新区': 96.1}
    full_total = sum(region_map.values())
    if region and region != '全部':
        total = region_map.get(region, full_total)
        declare_rate = rate_map.get(region, 92.4)
    elif industry and industry != '全部':
        total = industry_map.get(industry, full_total)
        declare_rate = 92.4
    else:
        total = full_total
        declare_rate = 92.4
    scale = total / full_total if full_total else 1
    declared = round(total * declare_rate / 100)
    pending = total - declared
    task_rows = [dict(r) for r in conn.execute(
        "SELECT status, COUNT(*) AS c FROM supervision_tasks GROUP BY status").fetchall()]
    subject_total = conn.execute("SELECT COUNT(*) AS c FROM supervision_subjects").fetchone()['c']
    high_risk = conn.execute(
        "SELECT COUNT(*) AS c FROM supervision_subjects WHERE risk_level='high'").fetchone()['c']
    warning_total = round(sum(v for _, v in RISK_TYPES) * scale)
    warning_handled = round(13460 * scale)
    compared_total = round(86240 * scale)
    mismatch_total = round(6820 * scale)
    handled_total = round(5960 * scale)

    # 核查任务：总数与状态分布必须自洽（合计 = 总数），避免大屏口径打架
    doing = round(96 * scale)
    pending_tasks = round(128 * scale)
    overdue = round(38 * scale)
    check_total = round(1860 * scale)
    check_done = check_total - doing - pending_tasks - overdue

    kpis = [
        _kpi('total', '市场主体总量', total, '户', '+2.8%', [96, 98, 99, 101, 104, 106, 108], 'blue'),
        _kpi('declared', '年报已申报', declared, '户', '+3.1%', [62, 71, 78, 84, 89, 92, 92], 'green'),
        _kpi('rate', '年报申报率', declare_rate, '%', '+3.1pp', DECLARE_TREND, 'cyan'),
        _kpi('warning', '风险预警', warning_total, '条', '-1.2%', [100, 98, 96, 94, 92, 90, 88], 'orange'),
        _kpi('handled', '预警处置率', _pct(warning_handled, warning_total), '%', '+4.6pp',
             [76, 78, 80, 82, 84, 84, 85], 'purple'),
        _kpi('check', '核查完成率', _pct(check_done, check_total), '%', '+5.4pp', CHECK_TREND, 'teal'),
    ]

    return {'code': 0, 'data': {
        'scope': {'period': period, 'level': level, 'region': region, 'industry': industry,
                  'updatedAt': datetime.now().strftime('%Y-%m-%d %H:%M:%S')},
        'kpis': kpis,
        'base': {
            'total': total,
            'types': [{'name': n, 'value': v, 'rate': _pct(v, total)} for n, v in TYPES],
            'alive': [{'name': n, 'value': v, 'rate': _pct(v, total)} for n, v in ALIVE],
            'industries': [{'name': n, 'value': v, 'rate': _pct(v, total)} for n, v in INDUSTRIES],
            'regions': [{'name': n, 'value': v, 'rate': _pct(v, total)} for n, v in REGIONS],
        },
        'declare': {
            'declared': declared, 'pending': pending, 'rate': declare_rate,
            'deadline': '2026-06-30', 'reuseRate': 78.6, 'avgMinutes': 11.4,
            'channel': [
                {'name': '全程网办', 'value': 86}, {'name': '窗口帮办', 'value': 9},
                {'name': '移动端', 'value': 5},
            ],
            'quality': [
                {'name': '一次通过', 'value': 81.2}, {'name': '补正后通过', 'value': 14.6},
                {'name': '退回修改', 'value': 4.2},
            ],
            'trend': [{'name': m, 'rate': r} for m, r in zip(MONTHS, DECLARE_TREND)],
        },
        'credit': {
            'grades': [{'name': n, 'value': v, 'rate': _pct(v, total)} for n, v in CREDIT],
            'risk': [{'name': n, 'value': v, 'rate': _pct(v, total)} for n, v in RISK],
            'riskTypes': [{'name': n, 'value': v} for n, v in RISK_TYPES],
            'anomalyTrend': [{'name': m, 'rate': r} for m, r in zip(MONTHS, ANOMALY_TREND)],
            'avgScore': 76.8, 'upgradeCount': 4260, 'downgradeCount': 1180,
        },
        'api': {
            'calls': 1284600, 'successRate': 99.2, 'latency': 320,
            'series': [{'name': f'T-{len(API_SERIES) - i}', 'rate': r} for i, r in enumerate(API_SERIES)],
            'sources': [
                {'name': d[0], 'dataset': d[1], 'calls': d[2], 'successRate': d[3], 'lastSync': d[4],
                 'status': '正常' if d[3] >= 98 else '关注'}
                for d in DEPTS
            ],
        },
        'warning': {
            'total': warning_total, 'handled': warning_handled,
            'rate': _pct(warning_handled, warning_total),
            'major': round(128 * scale), 'majorHandled': round(109 * scale),
            'byLevel': [{'name': n, 'value': v, 'rate': _pct(v, total)} for n, v in RISK],
            'byType': [{'name': n, 'value': v} for n, v in RISK_TYPES],
            'recent': [
                {'time': '11-29 09:12', 'subject': '郴州示例教育培训机构', 'type': '长期零申报',
                 'level': '重大', 'status': '处置中'},
                {'time': '11-29 08:40', 'subject': '郴州示例餐饮店', 'type': '营收差异超阈',
                 'level': '中等', 'status': '已处置'},
                {'time': '11-28 17:26', 'subject': '郴州示例制造有限公司', 'type': '社保人数差异',
                 'level': '中等', 'status': '已处置'},
                {'time': '11-28 15:03', 'subject': '郴州示例进出口公司', 'type': '同IP多户填报',
                 'level': '重大', 'status': '处置中'},
            ],
        },
        'collab': {
            'compared': compared_total, 'mismatch': mismatch_total, 'mismatchRate': 7.9,
            'handled': handled_total, 'handledRate': 87.4,
            'depts': [
                {'name': d[0], 'dataset': d[1], 'records': d[2], 'successRate': d[3],
                 'status': '正常' if d[3] >= 98 else '关注'}
                for d in DEPTS
            ],
        },
        'check': {
            'total': check_total, 'done': check_done, 'doing': doing,
            'pending': pending_tasks, 'overdue': overdue,
            'rate': _pct(check_done, check_total),
            'byType': [
                {'name': '分类核查', 'value': round(820 * scale)}, {'name': '双随机抽查', 'value': round(460 * scale)},
                {'name': '专项核查', 'value': round(340 * scale)}, {'name': '整改复查', 'value': round(240 * scale)},
            ],
            'byStatus': [
                {'name': '已完成', 'c': check_done}, {'name': '进行中', 'c': doing},
                {'name': '待派发', 'c': pending_tasks}, {'name': '逾期未完成', 'c': overdue},
            ],
            'officers': [
                {'name': '李示例', 'region': '北湖区', 'tasks': 46, 'done': 41, 'load': 82},
                {'name': '王示例', 'region': '苏仙区', 'tasks': 38, 'done': 35, 'load': 71},
                {'name': '张示例', 'region': '资兴市', 'tasks': 42, 'done': 33, 'load': 78},
                {'name': '陈示例', 'region': '桂阳县', 'tasks': 29, 'done': 27, 'load': 58},
            ],
            'rectification': {'total': 486, 'done': 412, 'rate': 84.8, 'avgDays': 6.2},
        },
        'ranking': {
            'regions': [
                {'name': '苏仙区', 'rate': 95.2, 'delta': 1.8},
                {'name': '北湖区', 'rate': 94.1, 'delta': 2.4},
                {'name': '资兴市', 'rate': 92.8, 'delta': 1.2},
                {'name': '桂阳县', 'rate': 91.6, 'delta': 0.9},
                {'name': '永兴县', 'rate': 90.2, 'delta': -0.6},
                {'name': '宜章县', 'rate': 88.4, 'delta': -1.4},
            ],
            'industries': [
                {'name': '批发和零售业', 'rate': 8.6}, {'name': '住宿和餐饮业', 'rate': 12.4},
                {'name': '制造业', 'rate': 6.8}, {'name': '建筑业', 'rate': 9.2},
                {'name': '信息传输与软件业', 'rate': 3.4},
            ],
        },
        'heatmap': {
            'cols': ['信用', '数据', '行为', '登记', '许可'],
            'rows': [n for n, _ in REGIONS[:8]],
            'data': [[i, j, ((i * 7 + j * 13) % 60) + 18] for i in range(8) for j in range(5)],
        },
        'alerts': [
            {'level': '高', 'title': 'D 类主体逾期未完成核查', 'detail': '宜章县 1 户超期 15 天，需督办',
             'time': '09:20'},
            {'level': '中', 'title': '申报率低于全市均值', 'detail': '宜章县 88.4%，低于均值 4.0pp',
             'time': '08:55'},
            {'level': '中', 'title': '接口成功率下降', 'detail': '商务局接口 95.8%，低于阈值 96%',
             'time': '07:40'},
            {'level': '低', 'title': '行业异常率抬升', 'detail': '住宿餐饮业异常率 12.4%，环比 +1.6pp',
             'time': '昨日'},
        ],
        'dimensions': {
            'periods': ['2026年度', '2026上半年', '2025年度'],
            'levels': ['市级', '县区级'],
            'regions': ['全部', *[n for n, _ in REGIONS]],
            'industries': ['全部', *[n for n, _ in INDUSTRIES]],
        },
        'note': '演示数据 · 与分级分类监管、报告中心同源',
        'subjectTotal': subject_total,
        'highRisk': high_risk,
    }}


@router.get("/brief")
async def brief(request: Request, user: dict = Depends(_require_apikey)):
    """值班视角精简指标（大屏轮播/科室看板复用）。"""
    conn = database.get_connection()
    total = sum(v for _, v in REGIONS)
    return {'code': 0, 'data': {
        'total': total, 'declared': round(total * 0.924),
        'warnings': sum(v for _, v in RISK_TYPES), 'major': 128,
        'tasks': 1860, 'overdue': 38,
        'subjects': conn.execute("SELECT COUNT(*) AS c FROM supervision_subjects").fetchone()['c'],
        'note': '演示数据',
    }}
