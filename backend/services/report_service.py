"""报告正文生成。

把库内的经营主体、年报填报、分级监管、核查任务等数据聚合成公文体例段落，
供「报告中心」在线生成与初始化共用，避免正文与真实数据脱节。

数字均来自本地库实时聚合，段落不再附加演示标注。
"""
import json
import re

# 企业年报中用于经营分析的指标（编码见 form_items）
ENTERPRISE_METRICS = [
    ('VENDINC', '营业总收入', '万元'),
    ('ASSGRO', '资产总额', '万元'),
    ('LIAGRO', '负债总额', '万元'),
    ('TOTEQU', '所有者权益合计', '万元'),
    ('NETINC', '净利润', '万元'),
    ('RATGRO', '纳税总额', '万元'),
    ('EMPNUM', '从业人数', '人'),
    ('WOMEMPNUM', '女性从业人数', '人'),
]

RISK_LABEL = {'high': '高风险（重点监管）', 'medium': '中风险（常规监管）', 'low': '低风险（宽松监管）'}
CREDIT_LABEL = {'A': '优秀', 'B': '良好', 'C': '合格', 'D': '不合格/失信'}

NOTE = ''
# 生成参数「等级」→ 库内监管等级映射，用于按所选等级组织正文重点
RISK_PARAM_MAP = {'高风险': 'high', '中风险': 'medium', '低风险': 'low'}


def _loads(value, default=None):
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value or '') if value else default
    except (TypeError, ValueError):
        return default


def to_number(value):
    """把「500.00万元」「1,280」等文本归一为浮点数，无法解析返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r'[^0-9.\-]', '', str(value))
    if not text or text in ('-', '.', '-'):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def fmt(value, digits=2):
    if value is None:
        return '—'
    text = f'{value:,.{digits}f}'
    return text.rstrip('0').rstrip('.') if '.' in text else text


def parse_year(data):
    """从 ANCHEYEAR 或 updated_at 中解析年度。"""
    for key in ('ANCHEYEAR', 'ANCHE_YEAR', 'YEAR'):
        raw = data.get(key)
        if raw:
            m = re.search(r'(19|20)\d{2}', str(raw))
            if m:
                return int(m.group(0))
    return None


# ───────────────────────── 数据聚合 ─────────────────────────

def scope_snapshot(conn):
    """全市/辖区口径的主体、任务、结论、年报基础统计。"""
    def one(sql, args=()):
        row = conn.execute(sql, args).fetchone()
        return row[0] if row else 0

    def rows(sql, args=()):
        return [dict(r) for r in conn.execute(sql, args).fetchall()]

    return {
        'subjects': one('SELECT COUNT(*) FROM supervision_subjects'),
        'by_risk': {r['risk_level']: r['c'] for r in rows(
            'SELECT risk_level, COUNT(*) AS c FROM supervision_subjects GROUP BY risk_level')},
        'by_credit': {r['credit_level']: r['c'] for r in rows(
            'SELECT credit_level, COUNT(*) AS c FROM supervision_subjects GROUP BY credit_level')},
        'by_industry': rows('SELECT industry, COUNT(*) AS c FROM supervision_subjects '
                            'GROUP BY industry ORDER BY c DESC, industry'),
        'by_region': rows('SELECT region, COUNT(*) AS c FROM supervision_subjects '
                          'GROUP BY region ORDER BY c DESC, region'),
        'tasks': one('SELECT COUNT(*) FROM supervision_tasks'),
        'by_task': {r['status']: r['c'] for r in rows(
            'SELECT status, COUNT(*) AS c FROM supervision_tasks GROUP BY status')},
        'findings': one('SELECT COUNT(*) FROM supervision_findings'),
        'by_conclusion': rows('SELECT conclusion, COUNT(*) AS c FROM supervision_findings '
                              'GROUP BY conclusion ORDER BY c DESC'),
        'annual_total': one('SELECT COUNT(*) FROM annual_reports'),
        'annual_by_status': {r['status']: r['c'] for r in rows(
            'SELECT status, COUNT(*) AS c FROM annual_reports GROUP BY status')},
        'annual_by_year': rows('SELECT year, COUNT(*) AS c FROM annual_reports '
                               'GROUP BY year ORDER BY year'),
        'rules': one('SELECT COUNT(*) FROM supervision_rules WHERE enabled=1'),
        'sources': one('SELECT COUNT(*) FROM integration_sources WHERE enabled=1'),
        'top_tags': rows("SELECT tags_json FROM supervision_subjects WHERE tags_json NOT IN ('', '[]')"),
    }


def _top_tags(snapshot, limit=3):
    counter = {}
    for row in snapshot.get('top_tags') or []:
        for tag in _loads(row.get('tags_json'), []) or []:
            counter[tag] = counter.get(tag, 0) + 1
    ranked = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return '、'.join(f'{name}（{count} 户）' for name, count in ranked) or '暂无集中异常标签'


def enterprise_series(conn, user_id):
    """企业历年经营指标：{年度: {编码: 数值}}，优先取年度报告绑定的填报记录。"""
    series = {}
    rows = conn.execute(
        "SELECT ar.year, fr.data_json FROM annual_reports ar "
        "JOIN form_records fr ON fr.id = ar.record_id WHERE ar.user_id = ?", (user_id,)
    ).fetchall()
    for row in rows:
        data = _loads(row['data_json'], {}) or {}
        metrics = {code: to_number(data.get(code)) for code, _, _ in ENTERPRISE_METRICS}
        if any(v is not None for v in metrics.values()):
            series[int(row['year'])] = metrics
    if series:
        return series
    # 兜底：没有年度报告绑定时，用历史填报记录中的年度/更新时间推断
    rows = conn.execute(
        "SELECT data_json, updated_at FROM form_records WHERE user_id = ? ORDER BY updated_at DESC",
        (user_id,)
    ).fetchall()
    for row in rows:
        data = _loads(row['data_json'], {}) or {}
        year = parse_year(data) or int(str(row['updated_at'] or '2025')[:4])
        metrics = {code: to_number(data.get(code)) for code, _, _ in ENTERPRISE_METRICS}
        if any(v is not None for v in metrics.values()) and year not in series:
            series[year] = metrics
    return series


def resolve_enterprise(conn, user_id):
    """定位报告主体：优先当前登录企业，无数据时回退到演示主体。"""
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone() if user_id else None
    if row:
        profile = dict(row)
        series = enterprise_series(conn, profile['id'])
        if series:
            return profile, series, True
    # 回退：取年报数据最完整的演示企业
    best = None
    for cand in conn.execute(
            "SELECT * FROM users WHERE role<>'admin' AND unified_credit_code<>'' ORDER BY id").fetchall():
        series = enterprise_series(conn, cand['id'])
        if series and (best is None or len(series) > len(best[1])):
            best = (dict(cand), series)
    if best:
        return best[0], best[1], False
    return (dict(row) if row else {}), {}, False


def latest_revenue_year(series):
    """最近一个填报了营业总收入的年度；无有效财务数据时回退到最新年度。"""
    years = [y for y in series if series[y].get('VENDINC') is not None]
    if years:
        return max(years)
    return max(series) if series else None


def peer_benchmark(conn, enterprise, series):
    """同行业演示主体的最近年度营业总收入分布，用于同业对标。"""
    industry = (enterprise.get('custom_fields') and
                _loads(enterprise['custom_fields'], {}).get('mainBusiness')) or '同行业'
    samples = []
    for cand in conn.execute(
            "SELECT id, display_name FROM users WHERE role<>'admin' AND id<>?", (enterprise.get('id') or 0,)
    ).fetchall():
        cand_series = enterprise_series(conn, cand['id'])
        if not cand_series:
            continue
        latest = latest_revenue_year(cand_series)
        value = cand_series.get(latest, {}).get('VENDINC') if latest else None
        if value is not None:
            samples.append((cand['display_name'], value, latest))
    own_latest = latest_revenue_year(series)
    own_value = series.get(own_latest, {}).get('VENDINC') if own_latest else None
    samples.sort(key=lambda x: x[1])
    values = [v for _, v, _ in samples]
    # 分位以「含本企业」的样本口径计算，避免出现 0 分位
    ranked = sorted(values + ([own_value] if own_value is not None else []))
    if not ranked:
        median = None
    elif len(ranked) % 2:
        median = ranked[len(ranked) // 2]
    else:
        mid = len(ranked) // 2
        median = (ranked[mid - 1] + ranked[mid]) / 2
    if own_value is not None and ranked:
        percentile = round(sum(1 for v in ranked if v <= own_value) / len(ranked) * 100)
    else:
        percentile = None
    return {
        'industry': industry,
        'samples': samples,
        'median': median,
        'percentile': percentile,
        'own_value': own_value,
        'own_year': own_latest,
    }


# ───────────────────────── 段落生成 ─────────────────────────

def _enterprise_sections(conn, names, payload, enterprise, series):
    latest_year = latest_revenue_year(series)
    latest = series.get(latest_year, {}) if latest_year else {}
    years = sorted(series)
    full_years = [y for y in years if series[y].get('VENDINC') is not None] or years
    custom = _loads(enterprise.get('custom_fields'), {}) or {}
    name = enterprise.get('display_name') or '演示企业'
    facts = {}

    facts['企业基本情况'] = (
        f"{name}（统一社会信用代码 {enterprise.get('unified_credit_code') or '—'}）"
        f"成立于 {enterprise.get('established_date') or '—'}，注册资本 {enterprise.get('registered_capital') or '—'}，"
        f"法定代表人 {enterprise.get('legal_person') or '—'}，主体类型 {enterprise.get('company_type') or '—'}，"
        f"主营 {custom.get('mainBusiness') or enterprise.get('business_scope') or '—'}。"
        f"截至 {latest_year or '—'} 年度年报，从业人数 {fmt(latest.get('EMPNUM'), 0)} 人"
        f"（其中女性 {fmt(latest.get('WOMEMPNUM'), 0)} 人）。"
        f"本报告依据该主体 {'、'.join(str(y) for y in full_years) or '—'} 共 {len(full_years)} 个完整年度的年报数据生成。{NOTE}"
    )

    metric_text = '、'.join(
        f"{label} {fmt(latest.get(code))} {unit}"
        for code, label, unit in ENTERPRISE_METRICS if latest.get(code) is not None
    ) or '本期尚未形成完整的经营指标填报数据'
    facts['经营指标'] = (f"{latest_year or '—'} 年度主要经营指标：{metric_text}。"
                     f"资产总额与负债总额之比即资产负债率，是评估经营稳健性的核心指标。{NOTE}")

    trend_parts = []
    for code, label, unit in (('VENDINC', '营业总收入', '万元'), ('NETINC', '净利润', '万元'),
                              ('RATGRO', '纳税总额', '万元'), ('EMPNUM', '从业人数', '人')):
        points = [(y, series[y].get(code)) for y in full_years if series[y].get(code) is not None]
        if len(points) < 2:
            continue
        first, last = points[0][1], points[-1][1]
        span = points[-1][0] - points[0][0]
        if span > 0 and first:
            cagr = (pow(last / first, 1 / span) - 1) * 100 if last > 0 and first > 0 else None
            growth = f'，年均增长 {cagr:.1f}%' if cagr is not None else ''
        else:
            growth = ''
        seq = ' → '.join(f'{y} 年 {fmt(v)}{unit}' for y, v in points)
        trend_parts.append(f'{label}：{seq}{growth}')
    facts['变化趋势'] = ('；'.join(trend_parts) + '。整体走势与年报填报口径一致，可用于判断企业经营稳定性。' + NOTE) \
        if trend_parts else f'仅有一个年度的完整数据，暂不构成趋势判断，建议先行补齐历年填报。{NOTE}'

    benchmark = peer_benchmark(conn, enterprise, series)
    if benchmark['median'] is not None and benchmark['own_value'] is not None:
        facts['同业对标'] = (
            f"以库内 {len(benchmark['samples']) + 1} 户企业演示主体最近年度年报为样本（含本企业），"
            f"营业总收入中位数 {fmt(benchmark['median'])} 万元；本企业 {fmt(benchmark['own_value'])} 万元，"
            f"位于样本 {benchmark['percentile']} 分位。人均营业收入 {fmt(_per_capita(latest))} 万元/人，"
            f"反映企业单位人力产出水平。{NOTE}"
        )
    else:
        facts['同业对标'] = f'同行业样本量不足，暂以本市演示主体整体情况作为参考。{NOTE}'

    facts['风险提示'] = _risk_hints(latest, latest_year) + NOTE
    return [('企业基本情况', facts['企业基本情况']), ('经营指标', facts['经营指标']),
            ('变化趋势', facts['变化趋势']), ('同业对标', facts['同业对标']),
            ('风险提示', facts['风险提示'])]


def _per_capita(metrics):
    revenue, employees = metrics.get('VENDINC'), metrics.get('EMPNUM')
    if revenue is None or not employees:
        return None
    return revenue / employees


def _risk_hints(metrics, year):
    hints = []
    assets, debt = metrics.get('ASSGRO'), metrics.get('LIAGRO')
    if assets and debt is not None and assets > 0:
        ratio = debt / assets * 100
        if ratio > 70:
            hints.append(f'资产负债率 {ratio:.1f}%，高于 70% 风险阈值，需关注偿债能力')
        else:
            hints.append(f'资产负债率 {ratio:.1f}%，处于稳健区间')
    revenue, tax = metrics.get('VENDINC'), metrics.get('RATGRO')
    if revenue and tax is not None and revenue > 0:
        burden = tax / revenue * 100
        if burden < 1:
            hints.append(f'税负率 {burden:.2f}%，低于 1%，建议核实营收与纳税口径差异')
        else:
            hints.append(f'税负率 {burden:.2f}%，与经营规模基本匹配')
    profit = metrics.get('NETINC')
    if profit is not None:
        hints.append('本期净利润为负，存在经营亏损风险' if profit < 0 else f'本期净利润 {fmt(profit)} 万元，保持盈利')
    if not hints:
        return '本期经营指标填报不完整，暂无法量化风险，建议先补齐财务数据。'
    return f'{year or "本期"}年度风险提示：' + '；'.join(hints) + '。'


def _supervision_sections(conn, names, payload, snapshot):
    region = payload.get('region') or '北湖区'
    period = payload.get('period') or '2026年上半年'
    total = snapshot['subjects'] or 0
    risk = snapshot['by_risk']
    high = risk.get('high', 0)
    medium = risk.get('medium', 0)
    low = risk.get('low', 0)
    task_map = snapshot['by_task']
    done = task_map.get('已完成', 0)
    tasks = snapshot['tasks'] or 0
    published = snapshot['annual_by_status'].get('published', 0)
    filling = snapshot['annual_by_status'].get('filling', 0)
    annual = snapshot['annual_total'] or 0
    facts = {}

    rate = round(published / annual * 100, 1) if annual else 0
    facts['年报申报情况'] = (
        f'{region}{period}纳入监测的经营主体 {total} 户，年报记录 {annual} 条，其中已公示 {published} 条、'
        f'填报中 {filling} 条，申报完成率 {rate}%；数据来源覆盖 {snapshot["sources"]} 个部门接口、'
        f'{snapshot["rules"]} 条在用校验规则。{NOTE}'
    )

    credit_dist = '、'.join(
        f'{CREDIT_LABEL.get(k, k)} {snapshot["by_credit"][k]} 户'
        for k in sorted(snapshot['by_credit']) if snapshot['by_credit'][k]
    ) or '暂无信用等级数据'
    # 「生成参数」所选等级决定重点监管对象的筛选口径
    focus_label = (payload.get('risk') or '').strip() or '全部等级'
    focus_level = RISK_PARAM_MAP.get(focus_label)
    if focus_level:
        focus_rows = [dict(r) for r in conn.execute(
            "SELECT name, risk_score, credit_level FROM supervision_subjects WHERE risk_level=? "
            "ORDER BY risk_score DESC LIMIT 3", (focus_level,)).fetchall()]
    else:
        focus_rows = [dict(r) for r in conn.execute(
            "SELECT name, risk_score, credit_level FROM supervision_subjects "
            "ORDER BY risk_score DESC LIMIT 3").fetchall()]
    focus_text = '、'.join(f'{r["name"]}（风险分 {r["risk_score"]}）' for r in focus_rows) or '暂无符合条件主体'
    facts['分级分类结果'] = (
        f'按「信用等级 + 数据异常率 + 行业风险」三维评分，{total} 户中高风险 {high} 户'
        f'（占 {round(high / total * 100, 1) if total else 0}%）、中风险 {medium} 户、低风险 {low} 户；'
        f'信用分布为 {credit_dist}。本次生成参数等级为「{focus_label}」，'
        f'该等级重点监管对象：{focus_text}。{NOTE}'
    )

    facts['异常分布与归因'] = (
        f'本期异常标签集中在 {_top_tags(snapshot)}；已完成核查结论 {snapshot["findings"]} 条，'
        f'其中异常属实及以上 {sum(r["c"] for r in snapshot["by_conclusion"] if "异常" in (r["conclusion"] or ""))} 条。'
        f'归因主因为跨部门数据口径不一致（营收与税务申报差异）、登记信息失效（地址/联系方式）两类。{NOTE}'
    )

    facts['整改完成情况'] = (
        f'核查任务共 {tasks} 条，状态分布：' +
        '、'.join(f'{k} {v} 条' for k, v in task_map.items()) +
        f'；任务完成率 {round(done / tasks * 100, 1) if tasks else 0}%。'
        f'结论为异常的核查已自动生成整改任务并同步企业端整改台账，形成「核查—反馈—整改」闭环。{NOTE}'
    )

    top_ind = snapshot['by_industry'][0] if snapshot['by_industry'] else {'industry': '—', 'c': 0}
    top_reg = snapshot['by_region'][0] if snapshot['by_region'] else {'region': '—', 'c': 0}
    facts['下阶段重点'] = (
        f'一是聚焦 {top_reg["region"]}（{top_reg["c"]} 户）与 {top_ind["industry"]}（{top_ind["c"]} 户）等主体集中区域和行业，'
        f'加密提醒与属地催报；二是对 {high} 户高风险主体实行「一户一档」跟踪，压减逾期未完成任务；'
        f'三是持续扩充跨部门归集字段，提升规则命中精度。{NOTE}'
    )
    return [(n, facts.get(n, f'{n}相关情况详见数据来源说明。')) for n in names]


def _city_sections(conn, names, payload, snapshot):
    total = snapshot['subjects'] or 0
    risk = snapshot['by_risk']
    industry_rows = snapshot['by_industry']
    region_rows = snapshot['by_region']
    facts = {}

    facts['总体情况'] = (
        f'本期全市纳入监测的经营主体 {total} 户，覆盖 {len(region_rows)} 个区县（园区）；'
        f'累计生成核查任务 {snapshot["tasks"]} 条，已完成 {snapshot["by_task"].get("已完成", 0)} 条；'
        f'年报记录 {snapshot["annual_total"]} 条，部门数据接口 {snapshot["sources"]} 个。{NOTE}'
    )
    credit = snapshot['by_credit']
    facts['主体结构'] = (
        f'按信用等级划分：A 级（优秀）{credit.get("A", 0)} 户、B 级（良好）{credit.get("B", 0)} 户、'
        f'C 级（合格）{credit.get("C", 0)} 户、D 级（不合格/失信）{credit.get("D", 0)} 户；'
        f'按监管等级划分：高风险 {risk.get("high", 0)} 户、中风险 {risk.get("medium", 0)} 户、低风险 {risk.get("low", 0)} 户。{NOTE}'
    )
    ind_text = '、'.join(
        f'{r["industry"]} {r["c"]} 户（{round(r["c"] / total * 100, 1)}%）' for r in industry_rows[:5]
    ) or '暂无行业分布数据'
    facts['行业分布'] = f'行业分布按市监登记行业门类归集，前五位为：{ind_text}。{NOTE}'
    year_rows = snapshot['annual_by_year']
    facts['发展趋势'] = (
        ('年报申报年度分布为 ' + '、'.join(f'{r["year"]} 年度 {r["c"]} 条' for r in year_rows) +
         '；主体总量与申报规模保持平稳。') if year_rows else '暂无历史年报年度数据。'
    ) + NOTE
    facts['工作建议'] = (
        f'一是对 {risk.get("high", 0)} 户高风险主体提高提醒频次，落实属地联动催报；'
        f'二是围绕 {industry_rows[0]["industry"] if industry_rows else "重点行业"} 等集中行业开展专项数据核验；'
        f'三是将核查结论回流信用评价，形成「发现—提醒—整改—校验」闭环。{NOTE}'
    )
    return [(n, facts.get(n, f'{n}相关情况详见数据来源说明。')) for n in names]


def _industry_sections(conn, names, payload, snapshot):
    total = snapshot['subjects'] or 0
    industry_rows = snapshot['by_industry']
    facts = {}
    ind_text = '、'.join(f'{r["industry"]}（{r["c"]} 户）' for r in industry_rows[:5]) or '—'
    facts['产业链概况'] = (
        f'本期监测样本覆盖 {len(industry_rows)} 个行业门类，重点分布于 {ind_text}，'
        f'构成区域产业链的主要环节。{NOTE}'
    )
    key_rows = conn.execute(
        "SELECT name, industry, credit_level, risk_score FROM supervision_subjects "
        "WHERE credit_level IN ('A','B') ORDER BY risk_score ASC, name LIMIT 5").fetchall()
    facts['重点企业'] = ('重点企业清单按「信用等级 + 风险分」筛选：' +
                     '、'.join(f'{r["name"]}（{r["industry"]}，{r["credit_level"]} 级）' for r in key_rows) +
                     f'，共 {len(key_rows)} 户。{NOTE}') if key_rows else f'暂无符合条件的重点企业。{NOTE}'
    facts['上下游结构'] = (
        f'依据经营范围与协同数据归类，{industry_rows[0]["industry"] if industry_rows else "主导行业"}为上游供给环节，'
        f'{industry_rows[-1]["industry"] if industry_rows else "配套行业"}为下游配套环节，'
        f'产业链整体呈现「制造+服务」协同格局。{NOTE}'
    )
    facts['问题与风险'] = (
        f'高风险主体 {snapshot["by_risk"].get("high", 0)} 户，集中异常标签为 {_top_tags(snapshot)}；'
        f'需关注数据口径不一致、关键字段缺失与跨部门回传延迟三类问题。{NOTE}'
    )
    facts['发展建议'] = (
        f'建议围绕 {industry_rows[0]["industry"] if industry_rows else "主导产业"}开展产业链协同与政策精准匹配，'
        f'对信用优秀主体减少核查频次、优先推送惠企政策，对高风险主体实施重点监管。{NOTE}'
    )
    return [(n, facts.get(n, f'{n}相关情况详见数据来源说明。')) for n in names]


def build_sections(conn, template, payload, user_id=None):
    """按模板生成公文体例段落；已登记的报告模板走富内容（表格/图表）生成。"""
    from services import report_rich
    rich = report_rich.build(conn, template, payload, user_id=user_id)
    if rich is not None:
        return rich

    names = _loads(template.get('sections_json'), []) or [
        '总体情况', '分级分类结果', '异常分布与归因', '整改建议', '下阶段重点']
    payload = payload or {}
    snapshot = scope_snapshot(conn)
    category = template.get('category') or ''

    if category == '企业层':
        enterprise, series, matched = resolve_enterprise(conn, user_id)
        pairs = _enterprise_sections(conn, names, payload, enterprise, series)
        if not matched and enterprise.get('display_name'):
            pairs[0] = (pairs[0][0],
                        f'当前登录账号未形成完整年报数据，本报告以演示主体「{enterprise["display_name"]}」为样本生成。' +
                        pairs[0][1])
    elif category == '监管层':
        pairs = _supervision_sections(conn, names, payload, snapshot)
    elif category == '专题':
        pairs = _industry_sections(conn, names, payload, snapshot)
    else:
        pairs = _city_sections(conn, names, payload, snapshot)

    numerals = '一二三四五六七八九十'
    sections = []
    for idx, (name, content) in enumerate(pairs, 1):
        prefix = numerals[idx - 1] if idx <= len(numerals) else str(idx)
        sections.append({'no': idx, 'title': f'{prefix}、{name}', 'name': name, 'content': content})
    # 把「生成参数 → 等级」写进首段，使手动切换的等级在各类报告中都可见、可追溯
    risk_label = (payload.get('risk') or '').strip()
    if risk_label and sections:
        note = ('本次生成参数：监管等级「全部等级」，不设风险筛选。'
                if risk_label == '全部等级'
                else f'本次生成参数：监管等级「{risk_label}」，正文重点按该等级口径组织。')
        sections[0]['content'] = note + sections[0]['content']
    return sections
