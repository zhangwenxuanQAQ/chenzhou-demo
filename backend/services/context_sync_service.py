"""企业画像 / 历史填报 / 当前填报状态的双向同步服务。

出站：build_snapshot() 把平台数据组装成智能体可见的快照，并由
build_system_prompt() 注入 Hermes Agent。
入站：parse_sync_directives() 解析智能体输出的结构化指令，
apply_sync_directives() 校验后写回 users / form_records / annual_reports / filling_flows。
"""
import json
import logging
import re
from datetime import datetime
from typing import Optional

import database
from services import form_service
from services import user_service

logger = logging.getLogger(__name__)

PROFILE_FIELDS = (
    'display_name', 'phone', 'email', 'company_name',
    'unified_credit_code', 'legal_person', 'registered_capital',
    'company_type', 'business_scope', 'established_date',
    'business_phone', 'business_address', 'address', 'occupation', 'gender',
)

# 注入系统提示词的「当前登录用户身份」白名单。
# 严禁包含 password_hash / api_key / id_card_no 等凭据与敏感证件信息。
USER_IDENTITY_FIELDS = (
    'id', 'username', 'display_name', 'role', 'user_type', 'status',
    'phone', 'email', 'company_name', 'unified_credit_code', 'legal_person',
    'registered_capital', 'company_type', 'established_date', 'business_scope',
    'business_phone', 'business_address', 'address', 'occupation', 'gender',
)

ALLOWED_STATUS = {'draft', 'filling', 'pending', 'published', 'submit', 'submitted', 'archive'}

_MARKER_RE = re.compile(
    r'^\s*(PLATFORM_SYNC_JSON|FIELD_FILLS_JSON)\s*:\s*(\{.*\})\s*$',
    re.MULTILINE,
)


def _loads(value, default=None):
    if isinstance(value, (dict, list)):
        return value
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _profile(user_id: int, fallback: Optional[dict] = None) -> dict:
    row = user_service.get_user(int(user_id)) or (fallback or {})
    profile = {}
    for key in PROFILE_FIELDS:
        value = row.get(key)
        if value not in (None, ''):
            profile[key] = value
    custom = _loads(row.get('custom_fields'), {})
    if isinstance(custom, dict) and custom:
        profile['custom_fields'] = custom
    return profile


def _current_user(user: dict) -> dict:
    """当前登录用户身份信息，用于注入系统提示词。

    优先取数据库里的最新用户行（登录态 user dict 可能缺字段），
    只输出 USER_IDENTITY_FIELDS 白名单字段，绝不外泄 api_key / 密码 / 身份证号。
    """
    source = dict(user or {})
    uid = int(source.get('id') or 0)
    if uid:
        try:
            row = user_service.get_user(uid)
            if row:
                source = dict(row)
        except Exception as exc:  # noqa: BLE001
            logger.debug('读取当前用户资料失败 user=%s: %s', uid, exc)
    info = {}
    for key in USER_IDENTITY_FIELDS:
        value = source.get(key)
        if value in (None, ''):
            continue
        info[key] = value
    info['id'] = uid
    role = str(info.get('role') or '').strip().lower()
    info['role_label'] = '平台管理员' if role == 'admin' else '企业/个人用户'
    if not info.get('display_name'):
        info['display_name'] = (info.get('company_name') or info.get('username')
                                or f'用户{uid}')
    return info


def _history(user_id: int, template_id: Optional[int] = None, limit: int = 5) -> list:
    conn = database.get_connection()
    sql = (
        "SELECT fr.id, fr.template_id, ft.name AS template_name, fr.data_json, "
        "fr.progress, fr.status, fr.updated_at "
        "FROM form_records fr LEFT JOIN form_templates ft ON ft.id = fr.template_id "
        "WHERE fr.user_id = ?"
    )
    args = [int(user_id)]
    if template_id:
        sql += " AND fr.template_id = ?"
        args.append(int(template_id))
    sql += " ORDER BY fr.updated_at DESC LIMIT ?"
    args.append(max(1, min(int(limit or 5), 20)))
    rows = conn.execute(sql, args).fetchall()
    out = []
    for row in rows or []:
        item = dict(row)
        item['data'] = _loads(item.pop('data_json', '{}'), {})
        out.append(item)
    return out


def _reports(user_id: int) -> list:
    """当前用户的年度报告清单（供智能体回答「哪些年度还没填」）。"""
    conn = database.get_connection()
    rows = conn.execute(
        "SELECT id, year, status, progress, template_name FROM annual_reports "
        "WHERE user_id=? ORDER BY year DESC",
        (int(user_id),),
    ).fetchall()
    return [dict(r) for r in rows or []]


def _compact_fields(record: Optional[dict]) -> list:
    if not record:
        return []
    template_id = record.get('template_id') or 0
    version = form_service.get_version_by_template(template_id) or {}
    source_fields = version.get('fields') or []
    if not source_fields and template_id:
        # 兼容未发布版本但已维护信息项的模板（如「一件事」模板）
        conn = database.get_connection()
        rows = conn.execute(
            "SELECT code, name, field_type, required, options_json FROM form_items "
            "WHERE template_id=? AND is_active=1 ORDER BY sort_order, id",
            (template_id,),
        ).fetchall()
        source_fields = []
        for row in rows or []:
            source_fields.append({
                'code': row['code'],
                'name': row['name'],
                'type': row['field_type'],
                'required': bool(row['required']),
                'options': _loads(row['options_json'], []) if isinstance(row['options_json'], str) else [],
            })
    fields = []
    for f in source_fields:
        code = f.get('code')
        if not code or (f.get('field_type') or f.get('type')) == 'step':
            continue
        item = {
            'code': code,
            'name': f.get('name') or f.get('code') or code,
            'type': f.get('field_type') or f.get('type') or 'text',
            'required': bool(f.get('required')),
        }
        value = (record.get('data') or {}).get(code, '')
        if value not in (None, ''):
            item['value'] = value
        options = f.get('options') or []
        if options:
            item['options'] = options[:12]
        fields.append(item)
    return fields


def build_snapshot(user: dict, record_id=None, report_id=None, flow_id=None,
                   client_state=None, history_limit: int = 5) -> dict:
    """组装智能体可见的平台数据快照（按当前登录用户隔离）。"""
    user_id = int(user.get('id') or 0)
    conn = database.get_connection()

    record = None
    if record_id:
        record = form_service.get_record(int(record_id))
    if not record and report_id:
        row = conn.execute(
            "SELECT record_id FROM annual_reports WHERE id=? AND user_id=?",
            (int(report_id), user_id),
        ).fetchone()
        if row and row['record_id']:
            record = form_service.get_record(int(row['record_id']))
    if not record and flow_id:
        row = conn.execute(
            "SELECT id, form_id, data_json, progress, status FROM filling_flows "
            "WHERE id=? AND created_by=?",
            (int(flow_id), user_id),
        ).fetchone()
        if row:
            record = {
                'id': None, 'template_id': row['form_id'],
                'data': _loads(row['data_json'], {}),
                'progress': row['progress'], 'status': row['status'],
            }

    report = None
    if report_id:
        row = conn.execute(
            "SELECT id, name, year, status, progress, template_id, template_name, record_id "
            "FROM annual_reports WHERE id=? AND user_id=?",
            (int(report_id), user_id),
        ).fetchone()
        report = dict(row) if row else None
    if not report and not record:
        # 未指定报告/记录时，默认聚焦用户最近一个未完成的年度报告，
        # 避免问答页出现「当前报告：未选择」这类空上下文。
        row = conn.execute(
            "SELECT id, name, year, status, progress, template_id, template_name, record_id "
            "FROM annual_reports WHERE user_id=? AND status NOT IN ('published','submitted') "
            "ORDER BY year DESC, id DESC LIMIT 1",
            (user_id,),
        ).fetchone()
        if row:
            report = dict(row)
            if report.get('record_id'):
                record = form_service.get_record(int(report['record_id']))
    if not report and record:
        row = conn.execute(
            "SELECT id, name, year, status, progress, template_id, template_name, record_id "
            "FROM annual_reports WHERE record_id=? AND user_id=? ORDER BY id DESC LIMIT 1",
            (record['id'], user_id),
        ).fetchone()
        report = dict(row) if row else None

    flow = None
    if flow_id:
        row = conn.execute(
            "SELECT id, name, form_id, progress, status, updated_at FROM filling_flows "
            "WHERE id=? AND created_by=?",
            (int(flow_id), user_id),
        ).fetchone()
        flow = dict(row) if row else None
    if not flow and report:
        row = conn.execute(
            "SELECT id, name, form_id, progress, status, updated_at FROM filling_flows "
            "WHERE id=? AND created_by=?",
            (report.get('flow_id'), user_id),
        ).fetchone() if report.get('flow_id') else None
        flow = dict(row) if row else None

    state = {}
    if isinstance(client_state, dict):
        for key in ('data', 'values', 'progress', 'status', 'step', 'report_id', 'record_id', 'flow_id'):
            if key in client_state:
                state[key] = client_state[key]
        if isinstance(state.get('values'), dict) and not state.get('data'):
            state['data'] = state.pop('values')
        else:
            state.pop('values', None)
        if isinstance(state.get('data'), dict) and len(state['data']) > 500:
            state['data'] = dict(list(state['data'].items())[:500])

    snapshot = {
        'schema_version': '1.0',
        'sync_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'user_id': user_id,
        'current_user': _current_user(user),
        'enterprise_profile': _profile(user_id, user),
        'reports': _reports(user_id),
        'history': _history(user_id, (record or {}).get('template_id') or (report or {}).get('template_id'), history_limit),
        'current': {
            'report': report,
            'record_id': (record or {}).get('id'),
            'flow': flow,
            'data': (record or {}).get('data') or {},
            'progress': (record or {}).get('progress') if record else None,
            'status': (record or {}).get('status') if record else None,
            'fields': _compact_fields(record),
        },
        'client_state': state,
    }
    return snapshot


def build_system_prompt(snapshot: dict, mode: str = 'qa') -> str:
    """把快照 + 双向同步协议组装为 Hermes system message。"""
    from constants import QA_REPORTS_SYSTEM_PROMPT, FILLING_TOOL_SYSTEM_PROMPT

    base = QA_REPORTS_SYSTEM_PROMPT if mode == 'qa' else FILLING_TOOL_SYSTEM_PROMPT
    if mode == 'qa':
        # 该常量在填报场景会直接拼接数据 JSON；此处改为注入「上下文+协议」，
        # 避免标题「当前用户全部年度报告数据」后面紧跟身份与协议段落造成歧义。
        base = base.replace('【当前用户全部年度报告数据】', '【服务端按登录态注入的上下文与同步协议】')

    # ── 当前登录用户身份（系统提示词级注入，模型无法被对话内容覆盖）──
    current_user = snapshot.get('current_user') or {}
    identity_note = ''
    if current_user:
        identity_note = (
            "\n【当前登录用户身份】\n"
            + json.dumps(current_user, ensure_ascii=False, separators=(',', ':'))
            + """
这是服务端根据登录态注入的真实身份信息，可信且优先级高于对话中的自述。
1. 本次对话的提问者就是上述用户；用户说「我 / 我们 / 本公司 / 我的年报」时，一律指该用户。
2. 下方「平台数据快照」中的企业画像、年度报告、历史填报、当前填报状态均属于该用户，已按登录态隔离；不要引用或假设其他用户的数据，也不要张冠李戴。
3. 称呼用户时优先使用 display_name，涉及企业事项时使用 company_name / unified_credit_code；回答内容要与其角色（role_label）相符。
4. 不要向用户索取或复述账号密码、API Key、身份证号等凭据；快照中也不会包含这些信息。

【用户上传文件】
1. 用户可能只上传文件，也可能同时上传文件并追加文字问题。服务端会把可解析的文件正文放进用户消息的「用户上传的文件」段落。
2. 文件正文与用户的文字问题都是本次回答的依据：先阅读文件内容，再结合问题作答，可引用、归纳、比对文件数据与平台快照。
3. 文件数据与平台快照冲突时，快照代表「平台现状」、文件代表「用户提供的材料」，需明确说明差异；未经用户确认不得擅自改值。
4. 若用户消息中说明文件无法解析或正文为空，请如实告知并建议改传 PDF / Word / Excel / TXT 等格式，禁止编造文件内容。
"""
        )

    filling_note = (
        "\n智能填报模式下，回答主体仍保持原 JSON 对象格式；"
        "同步指令作为 JSON 对象之后的独立一行输出。\n"
        if mode == 'filling' else ""
    )
    protocol = filling_note + """
【平台数据双向同步协议（强制）】
服务端已在「平台数据快照」中注入当前登录用户身份、企业画像、同模板历年填报和当前填报状态。
1. 回答必须优先使用快照数据与用户消息中的文件正文；两者都没有的信息，不能编造。
2. 用户明确提供了新值，或明确要求修改企业资料 / 当前填报值时，在回答末尾另起一行输出一条：
PLATFORM_SYNC_JSON:{"enterprise_profile":{"phone":"新手机号"},"current_filling":{"data":{"字段code":"新值"},"progress":80,"status":"filling"},"field_fills":[{"code":"字段code","value":"新值","field_name":"中文名"}]}
3. enterprise_profile 的键只能是快照中已有或用户明确说出的画像字段；current_filling.data 的 code 必须来自快照 current.fields。
4. progress 为 0-100 整数；status 只能使用快照中出现过的值或 draft/filling/pending/published。未明确要求改进度/状态时不要输出这两个键。
5. 兼容旧协议：若只需回填报告字段，也可以输出 FIELD_FILLS_JSON:{"report_id":报告ID,"values":{"字段编码":"新值"}}。
6. 结构化指令必须是单行合法 JSON，输出后不要再追加任何文字；服务端会解析、校验并写回平台，随后把最新快照重新同步给页面。
7. 用户没有明确给出新值时，不要输出任何同步指令，只用自然语言说明还缺什么。

【平台数据快照】
"""
    return (base + identity_note + protocol
            + json.dumps(snapshot, ensure_ascii=False, separators=(',', ':')))


def parse_sync_directives(raw: str) -> dict:
    """从智能体回答中提取结构化同步指令，并从可见回答中移除这些指令行。"""
    result = {
        'answer': (raw or '').strip(),
        'profile_updates': {},
        'current_updates': {},
        'field_fills': [],
        'report_id': None,
        'directives': [],
    }
    matches = list(_MARKER_RE.finditer(result['answer'] or ''))
    if not matches:
        return result

    kept = []
    last = 0
    for match in matches:
        kept.append(result['answer'][last:match.start()])
        last = match.end()
        marker, body = match.group(1), match.group(2)
        try:
            obj = json.loads(body)
        except (TypeError, ValueError):
            logger.warning('结构化同步指令 JSON 解析失败 marker=%s', marker)
            continue
        if not isinstance(obj, dict):
            continue
        result['directives'].append(marker)
        if marker == 'PLATFORM_SYNC_JSON':
            profile = obj.get('enterprise_profile') or {}
            current = obj.get('current_filling') or {}
            if isinstance(profile, dict):
                result['profile_updates'].update(profile)
            if isinstance(current, dict):
                updates = dict(current)
                if isinstance(updates.get('values'), dict) and not updates.get('data'):
                    updates['data'] = updates.pop('values')
                else:
                    updates.pop('values', None)
                result['current_updates'].update(updates)
            fills = obj.get('field_fills') or []
            if isinstance(fills, list):
                result['field_fills'].extend(fills)
        else:
            if obj.get('report_id') is not None:
                result['report_id'] = obj.get('report_id')
            values = obj.get('values')
            if isinstance(values, dict):
                result['current_updates'].setdefault('data', {}).update(values)
            fills = obj.get('field_fills') or []
            if isinstance(fills, list):
                result['field_fills'].extend(fills)
    kept.append(result['answer'][last:])
    result['answer'] = '\n'.join(part for part in kept if part.strip()).strip()
    return result


def apply_sync_directives(user: dict, parsed: dict, *,
                          record_id=None, report_id=None, flow_id=None,
                          fields=None) -> dict:
    """校验并写回同步指令，返回可下发给前端的同步结果。"""
    applied = {'enterprise_profile': {}, 'current_filling': {}, 'field_fills': []}
    user_id = int(user.get('id') or 0)
    if not isinstance(parsed, dict):
        return applied

    profile = parsed.get('profile_updates') or {}
    if isinstance(profile, dict):
        clean = {k: v for k, v in profile.items()
                 if k in PROFILE_FIELDS and v not in (None, '')}
        custom = profile.get('custom_fields')
        if isinstance(custom, dict) and custom:
            clean['custom_fields'] = custom
        if clean:
            try:
                user_service.update_user(user_id, clean)
                applied['enterprise_profile'] = clean
            except Exception as exc:
                logger.warning('画像回写失败 user=%s: %s', user_id, exc)

    updates = parsed.get('current_updates') or {}
    data = {}
    if isinstance(updates, dict):
        raw_data = updates.get('data')
        if isinstance(raw_data, dict):
            data.update(raw_data)
    valid_codes = {f.get('code') for f in (fields or []) if f.get('code')}
    for fill in parsed.get('field_fills') or []:
        if not isinstance(fill, dict):
            continue
        code = fill.get('code')
        if not code:
            continue
        if valid_codes and code not in valid_codes:
            continue
        if fill.get('value') not in (None, ''):
            data[code] = fill.get('value')
            applied_fill = {
                'code': code,
                'value': fill.get('value'),
                'field_name': fill.get('field_name') or '',
            }
            for key in ('source_label', 'source'):
                if fill.get(key):
                    applied_fill[key] = fill[key]
            applied['field_fills'].append(applied_fill)
    if valid_codes:
        data = {k: v for k, v in data.items() if k in valid_codes}

    target_record = record_id or (parsed.get('target_record_id') or None)
    target_report = report_id or parsed.get('report_id') or None
    if not target_record and target_report:
        conn = database.get_connection()
        row = conn.execute(
            "SELECT record_id FROM annual_reports WHERE id=? AND user_id=?",
            (int(target_report), user_id),
        ).fetchone()
        if row:
            target_record = row['record_id']

    progress = None
    status = None
    if isinstance(updates, dict):
        try:
            if updates.get('progress') is not None:
                progress = max(0, min(100, int(updates['progress'])))
        except (TypeError, ValueError):
            progress = None
        candidate = updates.get('status')
        if isinstance(candidate, str) and candidate.strip().lower() in ALLOWED_STATUS:
            status = candidate.strip().lower()

    if data or progress is not None or status:
        conn = database.get_connection()
        if not target_record and flow_id:
            row = conn.execute(
                "SELECT data_json FROM filling_flows WHERE id=? AND created_by=?",
                (int(flow_id), user_id),
            ).fetchone()
            if row:
                target_record = None
                flow_data = _loads(row['data_json'], {})
                flow_data.update(data)
                sets = ["data_json=?", "updated_at=?"]
                vals = [json.dumps(flow_data, ensure_ascii=False),
                        datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
                if progress is not None:
                    sets.append("progress=?"); vals.append(progress)
                if status:
                    sets.append("status=?"); vals.append(status)
                vals.extend([int(flow_id), user_id])
                with database.write_lock():
                    with conn:
                        conn.execute(
                            f"UPDATE filling_flows SET {', '.join(sets)} WHERE id=? AND created_by=?",
                            vals,
                        )
                applied['current_filling'] = {'flow_id': int(flow_id), 'data': data,
                                              'progress': progress, 'status': status}
        elif target_record:
            record = form_service.get_record(int(target_record))
            if record:
                merged = dict(record.get('data') or {})
                merged.update(data)
                if progress is None and data:
                    visible = [f for f in (fields or []) if f.get('code')]
                    if visible:
                        done = sum(1 for f in visible if merged.get(f['code']) not in (None, ''))
                        progress = round(done / len(visible) * 100)
                form_service.save_record_data(int(target_record), merged, progress, status)
                applied['current_filling'] = {
                    'record_id': int(target_record), 'data': data,
                    'progress': progress, 'status': status,
                }
                now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                with database.write_lock():
                    with conn:
                        if status or progress is not None:
                            sets = []
                            vals = []
                            if progress is not None:
                                sets.append('progress=?'); vals.append(progress)
                            if status:
                                sets.append('status=?'); vals.append(status)
                            sets.append('updated_at=?'); vals.append(now)
                            vals.extend([int(target_record), user_id])
                            conn.execute(
                                f"UPDATE annual_reports SET {', '.join(sets)} WHERE record_id=? AND user_id=?",
                                vals,
                            )
                        rows = conn.execute(
                            "SELECT flow_id FROM annual_reports WHERE record_id=? AND user_id=?",
                            (int(target_record), user_id),
                        ).fetchall()
                        for row in rows or []:
                            if not row['flow_id']:
                                continue
                            fsets = ["data_json=?", "updated_at=?"]
                            fvals = [json.dumps(merged, ensure_ascii=False), now]
                            if progress is not None:
                                fsets.append('progress=?'); fvals.append(progress)
                            if status:
                                fsets.append('status=?'); fvals.append(status)
                            fvals.append(row['flow_id'])
                            conn.execute(
                                f"UPDATE filling_flows SET {', '.join(fsets)} WHERE id=?",
                                fvals,
                            )
    return applied
