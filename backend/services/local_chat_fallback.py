"""模型不可用时的本地确定性对话降级。

保持 Hermes 为首选链路；仅当模型不可达或调用失败时，用平台快照生成
可执行的业务答复，保证演示环境问答与填报永不中断。
"""
import json
import re

PROFILE_LABELS = {
    'company_name': '企业名称',
    'unified_credit_code': '统一社会信用代码',
    'legal_person': '法定代表人',
    'registered_capital': '注册资本',
    'business_scope': '经营范围',
    'phone': '联系电话',
    'business_address': '经营地址',
}


def _profile(snapshot):
    return (snapshot or {}).get('enterprise_profile') or {}


def _current(snapshot):
    return (snapshot or {}).get('current') or {}


def _fields(snapshot):
    return _current(snapshot).get('fields') or []


STATUS_LABELS = {
    'published': '已公示', 'submitted': '已提交', 'pending': '待提交',
    'filling': '填报中', 'draft': '未开始', 'rejected': '已退回',
}


def _reports(snapshot):
    return (snapshot or {}).get('reports') or []


def _report_line(item):
    status = str(item.get('status') or '')
    label = STATUS_LABELS.get(status, status or '未开始')
    progress = item.get('progress')
    tail = f"，进度 {progress}%" if progress not in (None, '') else ''
    return f"{item.get('year')} 年度（{label}{tail}）"


def _find_field(snapshot, text):
    for f in _fields(snapshot):
        name = str(f.get('name') or '')
        code = str(f.get('code') or '')
        if name and name in text:
            return f
        if code and code in text:
            return f
    return None


def _explicit_fills(snapshot, question):
    """识别「营业总收入=1200」「把从业人数填28」等明确赋值。"""
    fills = []
    text = str(question or '')
    for f in _fields(snapshot):
        name = str(f.get('name') or f.get('code') or '')
        code = f.get('code')
        if not code or name not in text:
            continue
        m = re.search(re.escape(name) + r'\s*(?:填|为|=|是|:|：)\s*([0-9]+(?:\.[0-9]+)?|[^，。；\s]+)', text)
        if not m:
            m = re.search(r'把\s*' + re.escape(name) + r'\s*填(?:为|成)?\s*([0-9]+(?:\.[0-9]+)?|[^，。；\s]+)', text)
        if m:
            fills.append({'code': code, 'value': m.group(1), 'field_name': name})
    return fills


def qa_answer(snapshot, question):
    """问答场景的确定性答复（纯文本）。"""
    q = str(question or '')
    profile = _profile(snapshot)
    current = _current(snapshot)
    fields = _fields(snapshot)

    fills = _explicit_fills(snapshot, q)
    if fills:
        items = '、'.join(f"{x['field_name']}={x['value']}" for x in fills)
        directive = json.dumps({'current_filling': {'data': {x['code']: x['value'] for x in fills}}}, ensure_ascii=False)
        return f"已识别到您提供的新值：{items}。我会同步到当前填报记录。\nPLATFORM_SYNC_JSON:{directive}"

    reports = _reports(snapshot)
    if any(k in q for k in ('没填完', '未填完', '没填', '未完成', '待填', '哪些年度', '哪些报告', '待办', '还有几')):
        if not reports:
            return '当前账号下暂无年度报告任务，可在「年报填写」中新建年度报告。'
        pending = [r for r in reports if str(r.get('status') or '') not in ('published', 'submitted')]
        done = [r for r in reports if str(r.get('status') or '') in ('published', 'submitted')]
        lines = []
        if pending:
            lines.append(f"待填报 {len(pending)} 个：" + '；'.join(_report_line(r) for r in pending) + '。')
        else:
            lines.append('所有年度报告均已提交，当前没有待填报的年度。')
        if done:
            years = '、'.join(f"{r.get('year')}" for r in sorted(done, key=lambda x: str(x.get('year'))))
            lines.append(f"已完成 {len(done)} 个：{years} 年度，均可在「年度报告」中查看与下载。")
        lines.append('建议优先完成最近年度：进入「年报填写」会按企业类型自动加载必填分组，'
                     '画像字段已自动带入，历史同模板数据可一键复制。')
        return '\n'.join(lines)

    if any(k in q for k in ('截止', '什么时候', '期限', '年报时间')):
        return ('年报填报期为每年 1 月 1 日至 6 月 30 日，报送上一年度年度报告。'
                '若个体工商户按当地公告可延至 9 月 30 日，请以主管部门最新公告为准。'
                '第一步：进入年报列表；第二步：选择对应年度；第三步：按分组填写并提交。')
    if any(k in q for k in ('从业人数', '社保人数', '社保')):
        return ('从业人数按报告期内实际用工人数填写，社保参保人数仅作参考，不应直接等同。'
                '两者差异超过 30% 时建议备注原因并核实。该口径需以主管部门最新解释为准。')
    if any(k in q for k in ('营业总收入', '营收', '税务差异', '差异')):
        return ('营业总收入通常以不含税销售额为主，其他业务收入取财务报表指标。'
                '若与税务数据差异超过 ±5%，应先核实含税/不含税口径后再确认，不要直接覆盖。'
                '来源：税务 T1 / T2（演示数据）。')
    if any(k in q for k in ('企业', '画像', '名称', '信用代码', '法定代表人', '注册资本')):
        lines = [f'{PROFILE_LABELS.get(k, k)}：{v}' for k, v in profile.items()
                 if k in PROFILE_LABELS and v not in (None, '')]
        return '当前企业画像如下（演示数据）。\n' + ('\n'.join(lines[:8]) if lines else '画像信息暂未采集。')
    if any(k in q for k in ('进度', '状态', '还差', '完成')):
        report = current.get('report') or {}
        status = str(current.get('status') or '')
        return (f"当前报告：{report.get('name') or '未选择'}；"
                f"进度：{current.get('progress') if current.get('progress') is not None else 0}%；"
                f"状态：{STATUS_LABELS.get(status, status or '未开始')}。"
                '按企业类型已自动加载应填分组，画像字段自动带入，'
                '建议先核对必填项，再补充选填项后提交。')
    if any(k in q for k in ('怎么填', '字段', '口径')):
        f = _find_field(snapshot, q)
        if f:
            return (f"字段「{f.get('name') or f.get('code')}」当前值：{f.get('value') or '未填写'}。"
                    f"类型：{f.get('type') or 'input'}；{'必填。' if f.get('required') else '选填。'}"
                    '请依据企业实际经营数据填写，金额单位为万元。')
        names = '、'.join(str(x.get('name') or x.get('code')) for x in fields[:8])
        return f'当前表单可填字段包括：{names}。请告诉我具体字段名，我可以给出逐项口径说明。'
    report = current.get('report') or {}
    if reports:
        pending = [r for r in reports if str(r.get('status') or '') not in ('published', 'submitted')]
        tip = ('当前待填报：' + '、'.join(_report_line(r) for r in pending) + '。') if pending \
            else '当前年度报告均已提交。'
    else:
        tip = '暂无年度报告任务。'
    return ('我已读取当前企业画像、历年填报与填报状态（本次答复由平台业务规则引擎生成）。'
            f"{tip}当前报告：{report.get('name') or '未选择'}，进度 {current.get('progress') or 0}%。\n"
            '可以这样问我：如何填写某个字段、从业人数与社保人数口径、营收与税务数据差异、'
            '哪些年度还没填完、报告如何生成与导出。法规口径请以主管部门最新公告为准。')


def filling_answer(snapshot, question):
    """填报场景的确定性答复：返回与 parse_filling_response 兼容的 JSON 字符串。"""
    fills = _explicit_fills(snapshot, question)
    text = qa_answer(snapshot, question)
    clean_text = text.split('\nPLATFORM_SYNC_JSON:')[0]
    return json.dumps({
        'answer': clean_text,
        'field_fills': fills,
        'field_options': [],
        'next_step': '',
        'follow_up_options': ['继续填写必填项', '查看当前进度', '说明字段口径'],
    }, ensure_ascii=False)
