"""报告中心「富内容」正文生成。

按模板名称生成公文体例段落，并为段落挂载表格 / 图表 / 清单块：
  - table:   {type, caption, headers, rows}
  - chart:   {type, caption, chart, data|labels+series, unit, ...}
  - bullets: {type, caption, items}

块与旧版纯文本段落完全兼容：旧报告没有 blocks 字段，前端/导出按原样渲染。
所有数字均来自本地库实时聚合。
"""
import json

from services import report_service as rs

_loads = rs._loads
fmt = rs.fmt
to_number = rs.to_number
RISK_PARAM_MAP = rs.RISK_PARAM_MAP
RISK_CN = {'high': '高风险', 'medium': '中风险', 'low': '低风险'}
CREDIT_CN = {'A': '优秀', 'B': '良好', 'C': '合格', 'D': '不合格/失信'}
NUMERALS = '一二三四五六七八九十'


# ───────────────────────── 块构造 ─────────────────────────

def table(caption, headers, rows):
    return {
        'type': 'table', 'caption': caption,
        'headers': [str(h) for h in headers],
        'rows': [['—' if v is None or v == '' else str(v) for v in row] for row in rows],
    }


def chart(caption, kind, data=None, **kwargs):
    block = {'type': 'chart', 'chart': kind, 'caption': caption}
    if data is not None:
        block['data'] = data
    block.update(kwargs)
    return block


def bullets(caption, items):
    return {'type': 'bullets', 'caption': caption, 'items': [str(i) for i in items]}


def _numeral(idx):
    return NUMERALS[idx - 1] if idx <= len(NUMERALS) else str(idx)


def section(no, name, content, blocks=None):
    return {
        'no': no, 'title': f'{_numeral(no)}、{name}', 'name': name,
        'content': content, 'blocks': blocks or [],
    }


def pct(part, total, digits=1):
    return round((part or 0) / total * 100, digits) if total else 0


def clamp(value, low=0, high=100):
    return max(low, min(high, round(float(value))))


def pair_data(mapping, labels):
    return [{'name': labels.get(k, k), 'value': v or 0} for k, v in mapping.items()]


# ───────────────────────── 数据聚合 ─────────────────────────

def context(conn, payload, user_id=None):
    payload = dict(payload or {})
    filters = payload.get('filters')
    if isinstance(filters, str):
        filters = _loads(filters, {}) or {}
    for key in ('risk', 'department', 'subject', 'granularity'):
        if not payload.get(key) and isinstance(filters, dict) and filters.get(key):
            payload[key] = filters.get(key)

    snapshot = rs.scope_snapshot(conn)
    region = str(payload.get('region') or '').strip()
    level = str(payload.get('level') or '').strip()
    risk_label = str(payload.get('risk') or '').strip()
    period = str(payload.get('period') or '').strip() or '2026年上半年'

    subjects = [dict(r) for r in conn.execute('SELECT * FROM supervision_subjects ORDER BY id')]
    if region and level not in ('郴州市', '市级', '湖南省'):
        scoped = [s for s in subjects if s.get('region') == region]
        if scoped:
            subjects = scoped
    if risk_label in RISK_PARAM_MAP:
        scoped = [s for s in subjects if s.get('risk_level') == RISK_PARAM_MAP[risk_label]]
        if scoped:
            subjects = scoped

    reports = [dict(r) for r in conn.execute(
        'SELECT ar.*, u.user_type, u.address FROM annual_reports ar '
        'LEFT JOIN users u ON u.id=ar.user_id ORDER BY ar.year DESC, ar.id DESC')]
    rules = [dict(r) for r in conn.execute('SELECT * FROM supervision_rules ORDER BY id')]
    sources = [dict(r) for r in conn.execute('SELECT * FROM integration_sources ORDER BY id')]
    tasks = [dict(r) for r in conn.execute('SELECT * FROM supervision_tasks ORDER BY id')]
    findings = [dict(r) for r in conn.execute('SELECT * FROM supervision_findings ORDER BY id')]

    subject_name = str(payload.get('subject') or '').strip()
    target = next((s for s in subjects if subject_name and subject_name in (s.get('name') or '')), None)
    if target is None:
        target = next((s for s in sorted(subjects, key=lambda x: -(x.get('risk_score') or 0))), None)

    return {
        'payload': payload, 'snapshot': snapshot, 'region': region, 'level': level,
        'period': period, 'risk_label': risk_label, 'department': str(payload.get('department') or '').strip(),
        'subjects': subjects, 'reports': reports, 'rules': rules, 'sources': sources,
        'tasks': tasks, 'findings': findings, 'target': target,
        'by_year': snapshot.get('annual_by_year') or [],
        'by_industry': snapshot.get('by_industry') or [],
        'by_region': snapshot.get('by_region') or [],
    }


def risk_counts(ctx):
    counter = {'high': 0, 'medium': 0, 'low': 0}
    for s in ctx['subjects']:
        if s.get('risk_level') in counter:
            counter[s['risk_level']] += 1
    return counter


def credit_counts(ctx):
    counter = {'A': 0, 'B': 0, 'C': 0, 'D': 0}
    for s in ctx['subjects']:
        if s.get('credit_level') in counter:
            counter[s['credit_level']] += 1
    return counter


def tag_counter(ctx, limit=8):
    counter = {}
    for s in ctx['subjects']:
        for key in ('tags_json', 'risk_types'):
            for tag in _loads(s.get(key), []) or []:
                counter[tag] = counter.get(tag, 0) + 1
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]


def annual_status(ctx):
    counter = {}
    for r in ctx['reports']:
        counter[r.get('status') or 'draft'] = counter.get(r.get('status') or 'draft', 0) + 1
    return counter


def anomaly_counts(conn):
    """按样例报告的六类异常情形，从年报填报数据中实时统计。"""
    result = {
        '注册资本过亿元但无收益': 0, '无注册资本或较小且收益较大': 0, '成立一年以上无收益': 0,
        '有利润无纳税': 0, '有收入无纳税': 0, '资产负债率超100%': 0,
    }
    rows = conn.execute(
        'SELECT fr.data_json, u.registered_capital FROM form_records fr '
        'LEFT JOIN users u ON u.id=fr.user_id').fetchall()
    for row in rows:
        data = _loads(row['data_json'], {}) or {}
        revenue = to_number(data.get('VENDINC'))
        profit = to_number(data.get('NETINC'))
        tax = to_number(data.get('RATGRO'))
        assets = to_number(data.get('ASSGRO'))
        debt = to_number(data.get('LIAGRO'))
        capital = to_number(row['registered_capital'])
        if capital is not None and capital > 10000 and (revenue is None or revenue == 0):
            result['注册资本过亿元但无收益'] += 1
        if capital is not None and capital < 3 and revenue is not None and revenue > 100:
            result['无注册资本或较小且收益较大'] += 1
        if revenue is None or revenue == 0:
            result['成立一年以上无收益'] += 1
        if profit is not None and profit > 0 and (tax is None or tax == 0):
            result['有利润无纳税'] += 1
        if revenue is not None and revenue > 0 and (tax is None or tax == 0):
            result['有收入无纳税'] += 1
        if assets and debt is not None and debt > assets:
            result['资产负债率超100%'] += 1
    return result


def credit_dimensions(subject):
    """五维动态评分：基础合规 / 年报质量 / 经营稳健 / 纳税履约 / 跨部门一致。"""
    subject = subject or {}
    risk = subject.get('risk_score') or 0
    anomaly = subject.get('anomaly_rate') or 0
    hits = subject.get('rule_hits') or 0
    capital = to_number(subject.get('reg_capital')) or 0
    declared = subject.get('annual_status') == '已申报'
    dims = [
        {'name': '基础合规', 'value': clamp(100 - risk * 0.45 - hits * 2)},
        {'name': '年报质量', 'value': clamp(100 - anomaly * 0.8 + (6 if declared else -18))},
        {'name': '经营稳健', 'value': clamp(62 + min(capital, 5000) / 100 - anomaly * 0.3)},
        {'name': '纳税履约', 'value': clamp(100 - anomaly * 0.5 - hits * 3)},
        {'name': '跨部门一致', 'value': clamp(100 - anomaly * 1.1)},
    ]
    weights = (0.20, 0.25, 0.15, 0.20, 0.20)
    total = sum(d['value'] * w for d, w in zip(dims, weights))
    if subject.get('credit_score'):
        total = total * 0.7 + (subject['credit_score'] or 0) * 0.3
    total = clamp(total)
    level = 'A' if total >= 85 else ('B' if total >= 70 else ('C' if total >= 60 else 'D'))
    return dims, total, level


def _wrap(sections, payload):
    bits = []
    risk = str((payload or {}).get('risk') or '').strip()
    if risk:
        bits.append('本次生成参数：监管等级「全部等级」，不设风险筛选。' if risk == '全部等级'
                    else f'本次生成参数：监管等级「{risk}」，正文重点按该等级口径组织。')
    department = str((payload or {}).get('department') or '').strip()
    if department:
        bits.append(f'监管科室：{department}')
    subject = str((payload or {}).get('subject') or '').strip()
    if subject:
        bits.append(f'聚焦对象：{subject}')
    if bits and sections:
        sections[0]['content'] = '；'.join(bits) + '。' + sections[0]['content']
    return sections


def _names(template, fallback):
    names = _loads(template.get('sections_json'), []) or fallback
    return [n for n in names if n]


# ───────────────────────── 既有模板（丰富图表表格） ─────────────────────────

def build_city(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    names = _names(template, ['总体情况', '主体结构', '行业分布', '发展趋势', '工作建议'])
    pairs = rs._city_sections(conn, names, payload, ctx['snapshot'])
    snap, risks, credits = ctx['snapshot'], risk_counts(ctx), credit_counts(ctx)
    blocks = {
        '总体情况': [
            table('表1  全市主体与监管工作主要指标', ['指标', '数值', '口径'], [
                ['纳入监测主体', f"{len(ctx['subjects'])} 户", '监管主体台账'],
                ['年报记录', f"{snap['annual_total']} 条", '年报库'],
                ['核查任务', f"{snap['tasks']} 条", '双随机 / 分类核查'],
                ['跨部门接口', f"{snap['sources']} 个", '共享交换平台'],
            ]),
            chart('图1  监管等级构成', 'donut', pair_data(risks, RISK_CN), centerValue=len(ctx['subjects']), centerLabel='主体总数', unit='户'),
        ],
        '主体结构': [
            table('表2  信用等级与监管等级分布', ['维度', '类别', '户数', '占比'],
                  [[('信用等级' if idx == 0 else '监管等级'), item['name'], item['value'],
                    f'{pct(item["value"], len(ctx["subjects"]))}%']
                   for idx, (mapping, labels) in enumerate(((credits, CREDIT_CN), (risks, RISK_CN)))
                   for item in pair_data(mapping, labels)]),
            chart('图2  信用等级分布', 'bar', pair_data(credits, CREDIT_CN), unit='户'),
        ],
        '行业分布': [
            table('表3  行业主体分布（前八位）', ['行业', '主体数', '占比'],
                  [[r['industry'], r['c'], f'{pct(r["c"], len(ctx["subjects"]))}%'] for r in ctx['by_industry'][:8]]),
            chart('图3  行业主体分布', 'bar', [{'name': r['industry'], 'value': r['c']} for r in ctx['by_industry'][:8]], unit='户'),
        ],
        '发展趋势': [
            table('表4  年报记录年度分布', ['年度', '年报记录数'], [[r['year'], r['c']] for r in ctx['by_year']]),
            chart('图4  年报记录年度变化', 'line', labels=[str(r['year']) for r in ctx['by_year']],
                  series=[{'name': '年报记录数', 'data': [r['c'] for r in ctx['by_year']]}], unit='条'),
        ],
        '工作建议': [bullets('决策参考要点', [
            f"对 {risks.get('high', 0)} 户高风险主体落实「一户一档」与差异化抽查频次。",
            f"围绕 {ctx['by_industry'][0]['industry'] if ctx['by_industry'] else '重点行业'} 开展专项数据核验与政策匹配。",
            '将核查结论回流信用评价，形成「发现—提醒—整改—校验」闭环。',
        ])],
    }
    sections = [section(i, name, content, blocks.get(name)) for i, (name, content) in enumerate(pairs, 1)]
    return _wrap(sections, payload)


def build_supervision(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    names = _names(template, ['年报申报情况', '分级分类结果', '异常分布与归因', '整改完成情况', '下阶段重点'])
    pairs = rs._supervision_sections(conn, names, payload, ctx['snapshot'])
    snap, risks, statuses = ctx['snapshot'], risk_counts(ctx), annual_status(ctx)
    status_cn = {'published': '已公示', 'filling': '填报中', 'pending': '待审核', 'draft': '草稿'}
    tasks_by_status = {}
    for t in ctx['tasks']:
        tasks_by_status[t.get('status') or '未开始'] = tasks_by_status.get(t.get('status') or '未开始', 0) + 1
    blocks = {
        '年报申报情况': [
            table('表1  年报申报状态分布', ['状态', '记录数', '占比'],
                  [[status_cn.get(k, k), v, f'{pct(v, snap["annual_total"])}%'] for k, v in statuses.items()]),
            chart('图1  年报申报状态', 'donut',
                  [{'name': status_cn.get(k, k), 'value': v} for k, v in statuses.items()],
                  centerValue=snap['annual_total'], centerLabel='年报记录', unit='条'),
        ],
        '分级分类结果': [
            table('表2  监管等级分布', ['等级', '户数', '占比', '监管策略'],
                  [[RISK_CN.get(k, k), v, f'{pct(v, len(ctx["subjects"]))}%',
                    {'high': '重点监管', 'medium': '常规监管', 'low': '宽松监管'}.get(k, '—')]
                   for k, v in risks.items()]),
            chart('图2  监管等级构成', 'bar', pair_data(risks, RISK_CN), unit='户'),
        ],
        '异常分布与归因': [
            table('表3  异常标签分布', ['异常标签', '命中主体数'],
                  [[name, n] for name, n in tag_counter(ctx)]),
            chart('图3  异常标签 Top 8', 'bar',
                  [{'name': n, 'value': v} for n, v in tag_counter(ctx)], unit='户'),
        ],
        '整改完成情况': [
            table('表4  核查任务状态', ['状态', '任务数', '占比'],
                  [[k, v, f'{pct(v, len(ctx["tasks"]))}%'] for k, v in sorted(tasks_by_status.items())]),
            chart('图4  核查任务进度', 'donut',
                  [{'name': k, 'value': v} for k, v in sorted(tasks_by_status.items())],
                  centerValue=len(ctx['tasks']), centerLabel='任务总数', unit='条'),
        ],
        '下阶段重点': [bullets('工作建议', [
            f"{ctx['department'] or '各监管科室'}聚焦 {ctx['region'] or '辖区'} 高风险主体，落实提醒与实地核查。",
            f"对 {tag_counter(ctx)[0][0] if tag_counter(ctx) else '集中异常'} 等高频异常开展专项核验。",
            '按批次回写整改结果，对重新提交的年报自动启动二次稽核。',
        ])],
    }
    sections = [section(i, name, content, blocks.get(name)) for i, (name, content) in enumerate(pairs, 1)]
    return _wrap(sections, payload)


def build_enterprise(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    names = _names(template, ['企业基本情况', '经营指标', '变化趋势', '同业对标', '风险提示'])
    enterprise, series, matched = rs.resolve_enterprise(conn, user_id)
    pairs = rs._enterprise_sections(conn, names, payload, enterprise, series)
    if not matched and enterprise.get('display_name'):
        pairs[0] = (pairs[0][0],
                    f'当前账号未形成完整年报数据，本报告以主体「{enterprise["display_name"]}」为样本生成。' + pairs[0][1])
    latest_year = rs.latest_revenue_year(series)
    latest = series.get(latest_year, {}) if latest_year else {}
    benchmark = rs.peer_benchmark(conn, enterprise, series)
    years = sorted(series)
    blocks = {
        '企业基本情况': [table('表1  主体基本信息', ['项目', '内容'], [
            ['主体名称', enterprise.get('display_name') or '—'],
            ['统一社会信用代码', enterprise.get('unified_credit_code') or '—'],
            ['主体类型', enterprise.get('company_type') or '—'],
            ['成立日期', enterprise.get('established_date') or '—'],
            ['注册资本', enterprise.get('registered_capital') or '—'],
            ['法定代表人', enterprise.get('legal_person') or '—'],
        ])],
        '经营指标': [
            table('表2  主要经营指标', ['指标', f'{latest_year or "—"} 年度', '单位'],
                  [[label, fmt(latest.get(code)), unit] for code, label, unit in rs.ENTERPRISE_METRICS]),
            chart('图1  主要经营指标结构', 'bar',
                  [{'name': label, 'value': latest.get(code) or 0} for code, label, _ in rs.ENTERPRISE_METRICS]),
        ],
        '变化趋势': [
            chart('图2  历年经营指标走势', 'line', labels=[str(y) for y in years],
                  series=[{'name': label, 'data': [series[y].get(code) or 0 for y in years]}
                          for code, label in (('VENDINC', '营业总收入'), ('NETINC', '净利润'), ('RATGRO', '纳税总额'))],
                  unit='万元'),
            table('表3  历年营业总收入', ['年度', '营业总收入（万元）'],
                  [[y, fmt(series[y].get('VENDINC'))] for y in years]),
        ],
        '同业对标': [
            table('表4  同业样本营业总收入', ['主体', '营业总收入（万元）', '年度'],
                  [[name, fmt(value), y] for name, value, y in benchmark['samples']] +
                  [['本企业', fmt(benchmark['own_value']), benchmark['own_year']]]),
            chart('图3  同业对标', 'bar',
                  [{'name': name, 'value': value} for name, value, _ in benchmark['samples']] +
                  [{'name': '本企业', 'value': benchmark['own_value'] or 0}], unit='万元'),
        ],
        '风险提示': [bullets('风险提示与建议', [
            rs._risk_hints(latest, latest_year),
            '建议按季度核对财务指标与年报填报口径，发现差异及时更正。',
            '持续关注资产负债率与税负率变化，保持经营数据可追溯。',
        ])],
    }
    sections = [section(i, name, content, blocks.get(name)) for i, (name, content) in enumerate(pairs, 1)]
    return _wrap(sections, payload)


def build_industry(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    inds = ctx['by_industry']
    risks = risk_counts(ctx)
    total = len(ctx['subjects']) or 1
    key_rows = [dict(r) for r in conn.execute(
        "SELECT name, industry, credit_level, risk_score FROM supervision_subjects "
        "WHERE credit_level IN ('A','B') ORDER BY risk_score ASC, name LIMIT 8")]
    tags = tag_counter(ctx)
    top_ind = inds[0]['industry'] if inds else '主导产业'
    partner_ind = inds[-1]['industry'] if inds else '配套行业'
    dims = ctx['snapshot']
    sections = [
        section(1, '产业链概况',
                f"{ctx['period']}纳入监测的主体 {len(ctx['subjects'])} 户，覆盖 {len(inds)} 个行业门类，"
                f"重点分布于 {'、'.join(f'{r["industry"]}（{r["c"]} 户）' for r in inds[:5]) or '—'}，"
                f"构成区域产业链的主要环节。{ctx['department'] or '相关监管科室'}可按管辖区域调整分析口径。",
                [chart('图1  产业链行业主体分布', 'bar',
                       [{'name': r['industry'], 'value': r['c']} for r in inds[:8]], unit='户')]),
        section(2, '产业链数据',
                f"按行业归集主体数量、信用等级与风险分，形成产业链基础数据台账；"
                f"跨部门数据接口 {dims['sources']} 个，在用校验规则 {dims['rules']} 条。",
                [table('表1  产业链主要行业数据', ['行业', '主体数', '占比', 'A/B 级主体', '高风险主体'],
                       [[r['industry'], r['c'], f'{pct(r["c"], total)}%',
                         sum(1 for s in ctx['subjects'] if s.get('industry') == r['industry'] and s.get('credit_level') in ('A', 'B')),
                         sum(1 for s in ctx['subjects'] if s.get('industry') == r['industry'] and s.get('risk_level') == 'high')]
                        for r in inds[:8]]),
                 chart('图2  产业链信用等级构成', 'donut', pair_data(credit_counts(ctx), CREDIT_CN),
                       centerValue=len(ctx['subjects']), centerLabel='主体总数', unit='户')]),
        section(3, '重点企业',
                '重点企业按「信用等级 + 风险分」筛选，优先纳入政策匹配与链式招商服务。',
                [table('表2  重点企业清单', ['企业名称', '所属行业', '信用等级', '风险分'],
                       [[r['name'], r['industry'], r['credit_level'], r['risk_score']] for r in key_rows]),
                 chart('图3  重点企业风险分', 'bar',
                       [{'name': r['name'], 'value': r['risk_score']} for r in key_rows], unit='分')]),
        section(4, '上下游结构',
                f"依据经营范围与协同数据归类，{top_ind}为上游供给与制造环节，{partner_ind}为下游配套环节，"
                '产业链整体呈现「制造 + 服务」协同格局。',
                [table('表3  产业链环节归集', ['环节', '代表行业', '主体数'],
                       [['上游供给', inds[0]['industry'] if inds else '—', inds[0]['c'] if inds else 0],
                        ['中游制造', inds[len(inds) // 2]['industry'] if inds else '—', inds[len(inds) // 2]['c'] if inds else 0],
                        ['下游配套', partner_ind, inds[-1]['c'] if inds else 0]])]),
        section(5, '问题分析',
                f"高风险主体 {risks.get('high', 0)} 户，集中异常标签为 {'、'.join(n for n, _ in tags[:3]) or '暂无'}；"
                '需关注数据口径不一致、关键字段缺失与跨部门回传延迟三类问题。',
                [bullets('主要问题清单', [
                    f"异常标签集中：{'、'.join(f'{n}（{v} 户）' for n, v in tags[:4]) or '暂未发现集中异常'}。",
                    f"高风险主体 {risks.get('high', 0)} 户，需落实重点监管与链上风险传导排查。",
                    '跨部门字段口径差异影响产业链数据归集完整性。',
                ])]),
        section(6, '发展建议',
                f'建议围绕 {top_ind} 开展产业链协同与政策精准匹配，推动上下游主体协同填报与信用共创。',
                [bullets('决策建议', [
                    f"对 {sum(1 for s in ctx['subjects'] if s.get('credit_level') in ('A', 'B'))} 户信用良好主体减少核查频次、优先推送惠企政策。",
                    f"对 {risks.get('high', 0)} 户高风险主体实施重点监管，建立链上风险预警清单。",
                    '建议按月或季度滚动更新产业链台账，并向决策层推送趋势变化。',
                ])]),
    ]
    return _wrap(sections, payload)


# ───────────────────────── 新增模板 ─────────────────────────

def build_inspection_doc(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    target = ctx['target'] or {}
    risks = risk_counts(ctx)
    tags = tag_counter(ctx)
    tag_text = '、'.join(n for n, _ in tags[:3]) or '年报数据逻辑异常'
    name = target.get('name') or '相关市场主体'
    code = target.get('credit_code') or '—'
    region = ctx['region'] or target.get('region') or '北湖区'
    period = ctx['period']
    dept = ctx['department'] or '信用监管科'
    doc_no = f"市监核查〔2026〕第{len(ctx['tasks']) + 1:03d}号"
    abnormal = _loads(target.get('risk_types'), []) or []
    abnormal_text = '、'.join(abnormal) if abnormal else (tag_text or '年报数据异常')
    sections = [
        section(1, '核查依据与对象',
                f"依据《企业信息公示暂行条例》《企业公示信息抽查暂行办法》，{dept}根据年报数据校验与跨部门比对结果，"
                f"对 {name} 开展 {period} 年度年报公示信息核查。核查文号 {doc_no}。",
                [table('表1  核查对象基本信息', ['项目', '内容'], [
                    ['市场主体名称', name], ['统一社会信用代码', code],
                    ['法定代表人（负责人）', target.get('owner_name') or '—'],
                    ['住所（经营场所）', target.get('address') or '—'],
                    ['年报联络员及电话', target.get('phone') or '—'],
                    ['风险等级', RISK_CN.get(target.get('risk_level'), '—')],
                    ['异常情形', abnormal_text],
                ])]),
        section(2, '核查通知书',
                f"{name}（统一社会信用代码 {code}）：根据《企业信息公示暂行条例》《企业公示信息抽查暂行办法》的规定，"
                f"本局决定对你单位 {period} 年度年报公示信息开展监督检查。核查时间由 {dept} 另行通知，"
                f"核查地点为登记住所（经营场所）或本局办公场所，并可采取线上书面核查方式。",
                [bullets('核查通知要点', [
                    '核查人员应不少于两名，并出示行政执法证件。',
                    '请法定代表人（负责人）、财务负责人和年报联络员按时到场并如实提供材料。',
                    '不予配合检查情节严重的，将依法列入经营异常名录并向社会公示。',
                ])]),
        section(3, '核查事项清单',
                f"本次核查围绕 {abnormal_text} 开展，重点核对年报公示信息的真实性与完整性。",
                [table('表2  核查事项与判定标准', ['序号', '核查事项', '判定要点', '异常线索'], [
                    [1, '年报报送与公示', '是否按期报送并通过公示系统公示', '逾期/未报'],
                    [2, '存续状态与联系方式', '登记住所可否联系、联络员信息是否有效', '地址异常 / 联系方式失效'],
                    [3, '资产状况与纳税信息', '营收、资产、负债与税务申报是否一致', '营收差异 / 纳税差异'],
                    [4, '股东及出资信息', '股东名册、出资证明与变更材料是否齐备', '出资信息缺失'],
                    [5, '即时信息公示', '行政许可、行政处罚等是否按规定公示', '即时信息未公示'],
                ])]),
        section(4, '实地核查记录要点',
                '实地核查应逐项记录现场情况，由执法人员与当事人共同签字确认；情况不明的应注明原因。',
                [table('表3  实地核查记录表（节选）', ['项目', '填写内容'], [
                    ['核查日期', '按实际核查时间填写'],
                    ['核查地点', '登记住所 / 经营场所'],
                    ['核查人员及执法证号', '两名以上执法人员'],
                    ['现场经营情况', '是否正常经营、是否与登记一致'],
                    ['当事人签字', '签名或盖章'],
                ])]),
        section(5, '询问笔录要点',
                '询问应围绕年报填报主体、填报方式、数据来源与差异原因展开，并记录陈述申辩情况。',
                [bullets('询问提纲', [
                    '年报是否由本人负责填报，填报时间与方式是什么？',
                    '年报中资产状况、从业人数、联系方式等内容是否真实，有无材料佐证？',
                    '登记住所是否实际使用，与登记信息不一致的原因是什么？',
                    '是否清楚隐瞒真实情况、弄虚作假以及不配合核查的法律后果？',
                ])]),
        section(6, '责令改正与结果告知',
                f"经核查，如存在未依法履行公示义务或公示信息不真实、不完整的情形，"
                f"由本局责令限期改正；逾期不改正的，依法列入经营异常名录并向社会公示。"
                f"核查结果以《年报核查结果告知书》书面告知，并载明陈述申辩期限。",
                [bullets('结果处理分支', [
                    '未发现问题：核查通过，继续依法履行公示义务。',
                    '信息不真实或不完整：责令限期更正，按期限复核。',
                    '通过登记住所无法取得联系：依法列入经营异常名录。',
                    '隐瞒真实情况、弄虚作假：依法列入经营异常名录并向社会公示。',
                ])]),
        section(7, '送达与归档',
                f"本套文书一式两份，一份交当事人，一份归入监管档案；核查结果按规定通过公示系统公示。"
                f"送达可采用直接送达、留置送达、邮寄送达或电子送达，并留存送达凭证。",
                [table('表4  送达回证要点', ['项目', '内容'], [
                    ['送达文书名称', f'{doc_no} 核查通知书及相关文书'],
                    ['送达方式', '□直接送达 □留置送达 □邮寄送达 □电子送达'],
                    ['收件人签名及日期', '签名或盖章'],
                    ['拒收或留置情况', '注明事由并由见证人签名'],
                ])]),
    ]
    return _wrap(sections, payload)


def build_brief(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    risks = risk_counts(ctx)
    statuses = annual_status(ctx)
    tags = tag_counter(ctx)
    snap = ctx['snapshot']
    tasks_by_status = {}
    for t in ctx['tasks']:
        tasks_by_status[t.get('status') or '未开始'] = tasks_by_status.get(t.get('status') or '未开始', 0) + 1
    published = statuses.get('published', 0)
    dept = ctx['department'] or '信用监管科'
    sections = [
        section(1, '本期概览',
                f"{ctx['period']}，{ctx['region'] or '辖区'}纳入监测主体 {len(ctx['subjects'])} 户，"
                f"年报记录 {snap['annual_total']} 条，已公示 {published} 条（申报完成率 {pct(published, snap['annual_total'])}%），"
                f"核查任务 {len(ctx['tasks'])} 条，跨部门接口 {snap['sources']} 个。本简报由 {dept} 生成。",
                [table('表1  本期核心指标', ['指标', '数值', '说明'], [
                    ['监测主体', f"{len(ctx['subjects'])} 户", '监管主体台账'],
                    ['年报记录', f"{snap['annual_total']} 条", '年报库'],
                    ['已公示年报', f"{published} 条", f"完成率 {pct(published, snap['annual_total'])}%"],
                    ['核查任务', f"{len(ctx['tasks'])} 条", '含已完成/核查中/待派发'],
                    ['高风险主体', f"{risks.get('high', 0)} 户", '重点监管对象'],
                ])]),
        section(2, '年报申报进度',
                '年报申报状态按公示、填报中、待审核、草稿归集，可结合管辖区域与监管科室筛选。',
                [table('表2  年报申报状态', ['状态', '记录数', '占比'],
                       [[{'published': '已公示', 'filling': '填报中', 'pending': '待审核', 'draft': '草稿'}.get(k, k),
                         v, f'{pct(v, snap["annual_total"])}%'] for k, v in statuses.items()]),
                 chart('图1  申报状态构成', 'donut',
                       [{'name': {'published': '已公示', 'filling': '填报中', 'pending': '待审核', 'draft': '草稿'}.get(k, k), 'value': v}
                        for k, v in statuses.items()], centerValue=snap['annual_total'], centerLabel='年报记录', unit='条')]),
        section(3, '分级分类与异常分布',
                f"监管等级分布为高风险 {risks.get('high', 0)} 户、中风险 {risks.get('medium', 0)} 户、低风险 {risks.get('low', 0)} 户；"
                f"异常标签集中于 {'、'.join(f'{n}（{v} 户）' for n, v in tags[:3]) or '暂无'}。",
                [chart('图2  监管等级构成', 'bar', pair_data(risks, RISK_CN), unit='户'),
                 table('表3  异常标签分布', ['异常标签', '命中主体数'], [[n, v] for n, v in tags])]),
        section(4, '核查处置情况',
                f"本期核查任务共 {len(ctx['tasks'])} 条，已完成 {tasks_by_status.get('已完成', 0)} 条，"
                f"完成率 {pct(tasks_by_status.get('已完成', 0), len(ctx['tasks']))}%。",
                [table('表4  核查任务状态', ['状态', '任务数', '占比'],
                       [[k, v, f'{pct(v, len(ctx["tasks"]))}%'] for k, v in sorted(tasks_by_status.items())]),
                 chart('图3  核查任务进度', 'donut',
                       [{'name': k, 'value': v} for k, v in sorted(tasks_by_status.items())],
                       centerValue=len(ctx['tasks']), centerLabel='任务总数', unit='条')]),
        section(5, '风险提示与工作建议',
                f'{dept}应聚焦 {ctx["region"] or "辖区"} 高风险主体与高频异常标签，落实差异化监管。',
                [bullets('工作建议', [
                    f"对 {risks.get('high', 0)} 户高风险主体加密提醒与属地催报。",
                    f"对 {'、'.join(n for n, _ in tags[:2]) or '高频异常'} 开展专项数据核验。",
                    '按月或季度滚动生成简报，异常结论同步至信用评估与校验稽核。',
                ])]),
    ]
    return _wrap(sections, payload)


def build_warning(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    risks = risk_counts(ctx)
    ranked = sorted(ctx['subjects'], key=lambda s: (-(s.get('risk_score') or 0), s.get('name') or ''))[:8]
    dept = ctx['department'] or '信用监管科'
    sections = [
        section(1, '预警依据与范围',
                f"依据分级分类监管规则与年报数据校验结果，{dept}对 {ctx['region'] or '辖区'} "
                f"{ctx['period']} 异常主体发布预警。本期纳入监测主体 {len(ctx['subjects'])} 户，"
                f"其中高风险 {risks.get('high', 0)} 户、中风险 {risks.get('medium', 0)} 户。",
                [table('表1  预警等级与触发条件', ['预警等级', '触发条件', '响应措施'], [
                    ['红色（紧急）', '风险分 ≥ 85 且存在跨部门数据重大差异', '立即核查、限期改正'],
                    ['橙色（较重）', '风险分 70—84 或异常标签 ≥ 2 项', '重点提醒、专项核验'],
                    ['黄色（一般）', '风险分 60—69 或单项字段异常', '书面提醒、跟踪整改'],
                ])]),
        section(2, '预警对象清单',
                '预警对象按风险分降序排列，可按监管科室与管辖区域个性化调整。',
                [table('表2  预警对象明细', ['主体名称', '区域', '信用等级', '风险分', '异常标签'],
                       [[s.get('name'), s.get('region'), s.get('credit_level'), s.get('risk_score'),
                         '、'.join(_loads(s.get('tags_json'), []) or []) or '—'] for s in ranked]),
                 chart('图1  预警对象风险分', 'bar',
                       [{'name': s.get('name'), 'value': s.get('risk_score') or 0} for s in ranked], unit='分')]),
        section(3, '预警等级分布',
                f"本期红色预警 {sum(1 for s in ctx['subjects'] if (s.get('risk_score') or 0) >= 85)} 户，"
                f"橙色预警 {sum(1 for s in ctx['subjects'] if 70 <= (s.get('risk_score') or 0) < 85)} 户，"
                f"黄色预警 {sum(1 for s in ctx['subjects'] if 60 <= (s.get('risk_score') or 0) < 70)} 户。",
                [chart('图2  预警等级分布', 'donut', [
                    {'name': '红色（紧急）', 'value': sum(1 for s in ctx['subjects'] if (s.get('risk_score') or 0) >= 85)},
                    {'name': '橙色（较重）', 'value': sum(1 for s in ctx['subjects'] if 70 <= (s.get('risk_score') or 0) < 85)},
                    {'name': '黄色（一般）', 'value': sum(1 for s in ctx['subjects'] if 60 <= (s.get('risk_score') or 0) < 70)},
                ], centerValue=len(ctx['subjects']), centerLabel='监测主体', unit='户')]),
        section(4, '预警通知正文',
                f"各相关主体：经 {ctx['period']} 年报数据校验与跨部门比对，你单位存在需要核实的风险情形。"
                f"请在收到本通知后规定期限内登录国家企业信用信息公示系统核对年报信息，"
                f"对不真实、不完整的公示信息及时更正，并向 {dept} 反馈整改情况。",
                [bullets('通知要点', [
                    '核对年报公示信息与实际情况是否一致。',
                    '补充上传佐证材料，说明异常数据项形成原因。',
                    '逾期未整改或拒不配合的，依法开展核查并列入经营异常名录。',
                ])]),
        section(5, '处置与反馈要求',
                '预警处置实行「提醒—核查—整改—复核」闭环，处置结果纳入主体信用档案。',
                [table('表3  处置时限与责任分工', ['环节', '责任科室', '时限'], [
                    ['预警推送', dept, '发现后 1 个工作日内'],
                    ['书面提醒', '属地监管所', '预警后 3 个工作日内'],
                    ['实地核查', '执法检查科', '提醒后 10 个工作日内'],
                    ['整改复核', dept, '整改提交后 5 个工作日内'],
                ])]),
    ]
    return _wrap(sections, payload)


def build_credit(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    subject = ctx['target'] or {}
    dims, total, level = credit_dimensions(subject)
    name = subject.get('name') or '评价对象'
    sources = [s for s in ctx['sources'] if s.get('enabled')]
    checks = sum(1 for s in ctx['subjects'] if s.get('check_count'))
    findings = [f for f in ctx['findings'] if subject.get('name') and subject['name'] in (f.get('description') or '')]
    sections = [
        section(1, '评估对象与方法',
                f"本报告对 {name}（统一社会信用代码 {subject.get('credit_code') or '—'}）开展信用评估。"
                f"评估整合企业年报数据、经营异常记录、行政处罚记录与跨部门信用数据，"
                f"接入 {len(sources)} 个部门接口、{len(ctx['rules'])} 条在用规则，采用五维动态评分模型。",
                [table('表1  评估数据来源', ['序号', '数据类别', '来源系统', '更新频率'],
                       [[i + 1, s.get('name') or '—', s.get('department') or '—', s.get('frequency') or '—']
                        for i, s in enumerate(sources[:10])])]),
        section(2, '多维评分结果',
                f"综合得分 {total} 分，判定信用等级为 {level} 级（{CREDIT_CN.get(level, '—')}）。"
                f"评分由基础合规、年报质量、经营稳健、纳税履约、跨部门一致五个维度加权生成。",
                [chart('图1  五维信用评分雷达图', 'radar', dims, max=100),
                 chart('图2  各维度得分', 'bar', dims, unit='分')]),
        section(3, '指标明细与依据',
                f"主体风险分 {subject.get('risk_score') or 0} 分，数据异常率 {subject.get('anomaly_rate') or 0}%，"
                f"规则命中 {subject.get('rule_hits') or 0} 次，累计核查 {subject.get('check_count') or 0} 次，"
                f"年报状态为 {subject.get('annual_status') or '未申报'}。",
                [table('表2  评分指标明细', ['维度', '得分', '主要依据'],
                       [[d['name'], d['value'],
                         {'基础合规': f"风险分 {subject.get('risk_score') or 0}、规则命中 {subject.get('rule_hits') or 0} 次",
                          '年报质量': f"异常率 {subject.get('anomaly_rate') or 0}%、年报状态 {subject.get('annual_status') or '未申报'}",
                          '经营稳健': f"注册资本 {subject.get('reg_capital') or 0} 万元、从业 {subject.get('employee_cnt') or 0} 人",
                          '纳税履约': f"异常率 {subject.get('anomaly_rate') or 0}%、跨部门比对结果",
                          '跨部门一致': f"{len(sources)} 个接口归集数据比对"}.get(d['name'], '—')]
                        for d in dims])]),
        section(4, '信用等级判定',
                f"依据信用风险分类管理要求，按得分划分为 A（优秀，≥85）、B（良好，70—84）、"
                f"C（合格，60—69）、D（不合格/失信，<60）四类。本对象为 {level} 级。",
                [table('表3  信用等级与监管措施', ['等级', '得分区间', '抽查比例', '监管措施'],
                       [['A', '≥85', '低', '无事不扰、优先推送惠企政策'],
                        ['B', '70—84', '常规', '按常规频次抽查'],
                        ['C', '60—69', '较高', '增加提醒与核验频次'],
                        ['D', '<60', '高', '重点监管、依法列入经营异常名录']]),
                 chart('图3  辖区信用等级分布', 'donut', pair_data(credit_counts(ctx), CREDIT_CN),
                       centerValue=len(ctx['subjects']), centerLabel='主体总数', unit='户')]),
        section(5, '风险提示与增信建议',
                f"本期辖区共 {checks} 户主体接受过核查，形成核查结论 {len(findings)} 条。"
                f"建议 {name} 持续保持年报信息真实完整。",
                [bullets('增信建议', [
                    '按季度核对年报与税务、社保等跨部门数据口径，发现差异及时更正。',
                    '保持登记住所与联系方式有效，避免因无法联系产生异常标签。',
                    '对已发现的异常数据项形成整改闭环，整改结果回流信用评分。',
                ])]),
    ]
    return _wrap(sections, payload)


def build_audit(conn, template, payload, user_id=None):
    ctx = context(conn, payload, user_id)
    anomalies = anomaly_counts(conn)
    rules = ctx['rules']
    subjects = ctx['subjects']
    tag_list = tag_counter(ctx)
    target = ctx['target'] or {}
    dept = ctx['department'] or '信用监管科'
    rule_rows = []
    for r in rules:
        category = r.get('category') or ''
        hits = sum(1 for s in subjects if category in ((s.get('tags_json') or '') + (s.get('risk_types') or '')))
        if not hits:
            hits = sum(1 for s in subjects if (s.get('rule_hits') or 0) >= (r.get('weight') or 25) // 5)
        rule_rows.append([r.get('name'), category, r.get('weight'), r.get('version'), hits])
    abnormal_rows = []
    for s in subjects:
        items = _loads(s.get('tags_json'), []) or []
        types = _loads(s.get('risk_types'), []) or []
        if not items and not types:
            continue
        abnormal_rows.append([
            s.get('name'), '、'.join(items + types) or '—',
            f"异常率 {s.get('anomaly_rate') or 0}%、规则命中 {s.get('rule_hits') or 0} 次",
            '核实并更正年报数据，补充佐证材料', s.get('status') or '待核查',
        ])
    sections = [
        section(1, '稽核概况',
                f"{ctx['period']}，{dept}对 {ctx['region'] or '辖区'} 年报填报数据开展多维度、全流程校验稽核，"
                f"覆盖主体 {len(subjects)} 户、年报记录 {ctx['snapshot']['annual_total']} 条，"
                f"启用校验规则 {len(rules)} 条、跨部门接口 {len(ctx['sources'])} 个。"
                f"本期聚焦对象：{target.get('name') or '辖区全部主体'}。",
                [table('表1  稽核范围与结果概览', ['项目', '数值'], [
                    ['稽核主体', f'{len(subjects)} 户'],
                    ['年报记录', f"{ctx['snapshot']['annual_total']} 条"],
                    ['启用规则', f'{len(rules)} 条'],
                    ['异常主体', f'{len(abnormal_rows)} 户'],
                ])]),
        section(2, '校验规则执行情况',
                '规则引擎校验数据内部逻辑一致性，按规则类别统计命中主体数量。',
                [table('表2  校验规则执行情况', ['规则名称', '类别', '权重', '版本', '命中主体数'], rule_rows),
                 chart('图1  规则命中主体数', 'bar',
                       [{'name': r[0], 'value': r[4]} for r in rule_rows], unit='户')]),
        section(3, '异常数据项定位',
                f"共定位 {len(abnormal_rows)} 户主体的异常数据项，集中异常标签为 "
                f"{'、'.join(f'{n}（{v} 户）' for n, v in tag_list[:3]) or '暂无'}。",
                [table('表3  异常数据项与整改建议', ['主体', '异常项', '异常原因', '整改建议', '状态'], abnormal_rows[:12]),
                 chart('图2  异常标签分布', 'bar',
                       [{'name': n, 'value': v} for n, v in tag_list], unit='户')]),
        section(4, '跨部门真实性比对',
                '通过市级共享交换平台对接税务、人社、市监等数据，对年报营收、纳税、参保人数等字段进行真实性比对。',
                [table('表4  六类年报经营异常情形', ['异常情形', '命中填报记录数', '监管关注点'],
                       [[k, v, '重点核查' if v else '暂未发现'] for k, v in anomalies.items()]),
                 chart('图3  六类异常情形分布', 'bar',
                       [{'name': k, 'value': v} for k, v in anomalies.items()], unit='条')]),
        section(5, '整改建议与跟踪',
                '异常数据项自动生成整改任务并同步至企业端整改台账；企业重新提交年报后触发二次稽核。',
                [bullets('整改跟踪要求', [
                    '异常主体在规定期限内更正年报并上传佐证材料。',
                    '监管端复核更正结果，未通过则退回并说明原因。',
                    '复核通过后关闭异常项，结论回流信用评估模型。',
                ])]),
        section(6, '批量导出说明',
                '稽核结果支持按批次导出，异常清单可发送给企业联络员，并支持按整改状态跟踪。',
                [table('表5  导出字段说明', ['字段', '说明'], [
                    ['主体名称 / 统一社会信用代码', '定位稽核对象'],
                    ['异常数据项 / 异常原因', '精确定位问题字段'],
                    ['整改建议 / 整改期限', '指导企业整改'],
                    ['整改状态 / 复核结果', '跟踪闭环'],
                ])]),
    ]
    return _wrap(sections, payload)


def build_annual_analysis(conn, template, payload, user_id=None):
    """参照《湖南省2021年度市场主体年报分析报告》体例生成。"""
    ctx = context(conn, payload, user_id)
    reports = ctx['reports']
    subjects = ctx['subjects']
    snap = ctx['snapshot']
    year = payload.get('year') or (reports[0]['year'] if reports else 2026)
    risks = risk_counts(ctx)
    credits = credit_counts(ctx)
    anomalies = anomaly_counts(conn)
    tags = tag_counter(ctx)
    industries = ctx['by_industry']
    regions = ctx['by_region']

    published = [r for r in reports if r.get('status') == 'published']
    filling = [r for r in reports if r.get('status') in ('filling', 'pending', 'draft')]
    by_type = {}
    for r in reports:
        kind = '个体工商户' if r.get('user_type') == 'personal' else '企业'
        entry = by_type.setdefault(kind, {'should': 0, 'done': 0})
        entry['should'] += 1
        if r.get('status') == 'published':
            entry['done'] += 1
    total_should = sum(v['should'] for v in by_type.values()) or 1
    total_done = sum(v['done'] for v in by_type.values())
    year_rows = [{'year': r['year'], 'c': r['c']} for r in ctx['by_year']]

    sections = [
        section(1, '导论与核心观点',
                f"《{year}年度市场主体年报分析报告》依据年报库、监管主体台账与跨部门归集数据编制，"
                f"采用「总体情况—分类型分析—专题分析—风险分析—对策建议」的框架。"
                f"报告涵盖主体年报率、地区与行业分布、存续经营状况、异常数据与信用风险等核心内容。",
                [bullets('核心观点', [
                    f"纳入监测主体 {len(subjects)} 户，年报记录 {len(reports)} 条，已公示 {len(published)} 条。",
                    f"高风险主体 {risks.get('high', 0)} 户，占监测主体 {pct(risks.get('high', 0), len(subjects))}%。",
                    f"异常标签集中于 {'、'.join(n for n, _ in tags[:3]) or '暂无'}，信用等级 A/B 级合计 {credits.get('A', 0) + credits.get('B', 0)} 户。",
                    f"六类年报经营异常中，{'成立一年以上无收益' if anomalies.get('成立一年以上无收益', 0) else '有收入无纳税'} 命中记录数最多。",
                ])]),
        section(2, '市场主体年报总体情况',
                f"{year}年度纳入统计的市场主体 {total_should} 户次，已年报公示 {total_done} 户次，"
                f"总体年报率 {pct(total_done, total_should)}%。监管主体台账共 {len(subjects)} 户，"
                f"覆盖 {len(regions)} 个区县（园区）。",
                [table('表1  市场主体年报总体情况统计表（单位：户）', ['主体类型', '应年报数', '已年报数', '年报率'],
                       [[k, v['should'], v['done'], f'{pct(v["done"], v["should"])}%'] for k, v in by_type.items()] +
                       [['合计', total_should, total_done, f'{pct(total_done, total_should)}%']]),
                 chart('图1  各类型主体年报情况', 'bar',
                       [{'name': k, 'value': v['done']} for k, v in by_type.items()], unit='户')]),
        section(3, '地区与行业分布',
                f"主体按区域分布为 {'、'.join(f'{r["region"]} {r["c"]} 户' for r in regions[:5]) or '—'}；"
                f"行业分布前五位为 {'、'.join(f'{r["industry"]} {r["c"]} 户' for r in industries[:5]) or '—'}。",
                [table('表2  各区域主体与风险情况', ['区域', '主体数', '高风险', '中风险', '低风险', '风险分均值'],
                       [[r['region'],
                         sum(1 for s in subjects if s.get('region') == r['region']),
                         sum(1 for s in subjects if s.get('region') == r['region'] and s.get('risk_level') == 'high'),
                         sum(1 for s in subjects if s.get('region') == r['region'] and s.get('risk_level') == 'medium'),
                         sum(1 for s in subjects if s.get('region') == r['region'] and s.get('risk_level') == 'low'),
                         round(sum((s.get('risk_score') or 0) for s in subjects if s.get('region') == r['region']) /
                               max(1, sum(1 for s in subjects if s.get('region') == r['region'])), 1)]
                        for r in regions[:10]]),
                 chart('图2  区域主体分布', 'bar',
                       [{'name': r['region'], 'value': r['c']} for r in regions[:8]], unit='户'),
                 chart('图3  行业主体分布', 'bar',
                       [{'name': r['industry'], 'value': r['c']} for r in industries[:8]], unit='户')]),
        section(4, '主体类型与组织形式',
                f"按信用等级划分：A 级 {credits.get('A', 0)} 户、B 级 {credits.get('B', 0)} 户、"
                f"C 级 {credits.get('C', 0)} 户、D 级 {credits.get('D', 0)} 户；"
                f"按监管等级划分：高风险 {risks.get('high', 0)} 户、中风险 {risks.get('medium', 0)} 户、低风险 {risks.get('low', 0)} 户。",
                [table('表3  主体信用等级与组织形式分布', ['分类维度', '类别', '户数', '占比'],
                       [['信用等级', CREDIT_CN.get(k, k), v, f'{pct(v, len(subjects))}%'] for k, v in credits.items()] +
                       [['监管等级', RISK_CN.get(k, k), v, f'{pct(v, len(subjects))}%'] for k, v in risks.items()]),
                 chart('图4  信用等级构成', 'donut', pair_data(credits, CREDIT_CN),
                       centerValue=len(subjects), centerLabel='主体总数', unit='户')]),
        section(5, '年报企业存续与经营',
                f"年报记录状态分布为已公示 {len(published)} 条、填报中及待审核等 {len(filling)} 条；"
                f"跨部门接口 {snap['sources']} 个，在用校验规则 {snap['rules']} 条。",
                [table('表4  年报记录状态与年度分布', ['年度', '年报记录数', '已公示数'],
                       [[r['year'], r['c'], sum(1 for p in published if p.get('year') == r['year'])] for r in year_rows]),
                 chart('图5  年报记录年度变化', 'line', labels=[str(r['year']) for r in year_rows],
                       series=[{'name': '年报记录数', 'data': [r['c'] for r in year_rows]},
                               {'name': '已公示数', 'data': [sum(1 for p in published if p.get('year') == r['year']) for r in year_rows]}],
                       unit='条')]),
        section(6, '未年报与连续未年报',
                f"本期未形成公示年报的记录 {len(filling)} 条，按主体类型与行业归集如下，"
                f"应重点落实属地催报与分类提醒。",
                [table('表5  未年报记录分布', ['维度', '类别', '记录数'],
                       [['申报状态', k, sum(1 for r in filling if (r.get('status') or 'draft') == k)]
                        for k in sorted({r.get('status') or 'draft' for r in filling})] +
                       [['主体类型', '个体工商户', sum(1 for r in filling if r.get('user_type') == 'personal')],
                        ['主体类型', '企业', sum(1 for r in filling if r.get('user_type') != 'personal')]]),
                 chart('图6  未年报记录主体类型', 'donut', [
                     {'name': '个体工商户', 'value': sum(1 for r in filling if r.get('user_type') == 'personal')},
                     {'name': '企业', 'value': sum(1 for r in filling if r.get('user_type') != 'personal')},
                 ], centerValue=len(filling), centerLabel='未年报记录', unit='条')]),
        section(7, '个体工商户与农专',
                f"个体工商户年报记录 {sum(1 for r in reports if r.get('user_type') == 'personal')} 条，"
                f"农民专业合作社年报记录按主体登记口径归集。两类主体以属地催报和简化填报服务为重点。",
                [table('表6  分类型主体年报情况', ['主体类型', '年报记录数', '已公示数', '年报率'],
                       [[k, v['should'], v['done'], f'{pct(v["done"], v["should"])}%'] for k, v in by_type.items()])]),
        section(8, '重点主体专题',
                f"重点主体按信用等级与风险分筛选，覆盖 {'、'.join(r['industry'] for r in industries[:3]) or '重点行业'} 等领域；"
                f"核查任务 {len(ctx['tasks'])} 条、核查结论 {len(ctx['findings'])} 条。",
                [table('表7  重点主体清单', ['主体名称', '区域', '行业', '信用等级', '风险分'],
                       [[s.get('name'), s.get('region'), s.get('industry'), s.get('credit_level'), s.get('risk_score')]
                        for s in sorted(subjects, key=lambda x: -(x.get('risk_score') or 0))[:10]]),
                 chart('图7  重点主体风险分', 'bar',
                       [{'name': s.get('name'), 'value': s.get('risk_score') or 0}
                        for s in sorted(subjects, key=lambda x: -(x.get('risk_score') or 0))[:8]], unit='分')]),
        section(9, '年报异常与信用风险',
                f"参照样例报告的六类年报异常口径，本期统计结果为："
                f"{'；'.join(f'{k} {v} 条' for k, v in anomalies.items())}。"
                f"信用风险分类为 A 类 {credits.get('A', 0)} 户、B 类 {credits.get('B', 0)} 户、"
                f"C 类 {credits.get('C', 0)} 户、D 类 {credits.get('D', 0)} 户。",
                [table('表8  六类年报异常情形统计', ['异常情形', '命中记录数', '监管关注点'],
                       [[k, v, '需重点核查' if v else '暂未发现'] for k, v in anomalies.items()]),
                 chart('图8  六类异常情形分布', 'bar',
                       [{'name': k, 'value': v} for k, v in anomalies.items()], unit='条'),
                 chart('图9  信用风险分类', 'donut', pair_data(credits, CREDIT_CN),
                       centerValue=len(subjects), centerLabel='主体总数', unit='户')]),
        section(10, '对策建议',
                '建议围绕年报率提升、异常数据治理、信用分级分类监管与跨部门协同四方面持续发力。',
                [bullets('对策建议', [
                    f"对 {len(filling)} 条未完成公示的年报记录落实属地催报与提醒服务。",
                    f"针对 {'、'.join(n for n, _ in tags[:3]) or '高频异常'} 开展专项校验与实地核查。",
                    f"对 {risks.get('high', 0)} 户高风险主体实行差异化监管，对 A/B 级主体落实「无事不扰」。",
                    '持续扩充跨部门归集字段，提升真实性比对与风险预警精度。',
                ])]),
    ]
    return _wrap(sections, payload)


# ───────────────────────── 调度 ─────────────────────────

BUILDERS = {
    '全市市场主体发展报告': build_city,
    '辖区年报监管报告': build_supervision,
    '年度经营分析报告': build_enterprise,
    '重点产业链发展报告': build_industry,
    '核查工作文书': build_inspection_doc,
    '监管分析简报': build_brief,
    '预警通知文案': build_warning,
    '企业信用评估报告': build_credit,
    '企业年报校验稽核报告': build_audit,
    '年度市场主体年报分析报告': build_annual_analysis,
}


def build(conn, template, payload, user_id=None):
    name = template.get('name') or ''
    builder = BUILDERS.get(name)
    if not builder:
        return None
    return builder(conn, template, payload, user_id=user_id)
