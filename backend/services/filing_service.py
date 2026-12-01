"""
Filling service - smart filling (聊天自动填报)
"""
import json
import os
from typing import Optional

from database import get_connection
from file_parsers import read_file_text
from constants import (
    FILLING_AUTO_FILL_SYSTEM_PROMPT,
    FILLING_TOOL_SYSTEM_PROMPT,
    QA_REPORTS_SYSTEM_PROMPT,
)
from services.form_service import get_version_by_template


# ==================== 表单上下文 / 提示词构造 ====================

def build_form_context(record: dict) -> tuple:
    """根据填报记录取当前表单版本，返回 (fields, version, steps, current_idx)。

    steps   - [{'code': str, 'name': str}]，仅含 field_type == 'step' 的字段
    current_idx - int，从 record.data.step 提取，缺省为 0
    """
    version = get_version_by_template(record['template_id']) if record else None
    fields = version.get('fields', []) if version else []
    steps = [
        {'code': f.get('code', ''), 'name': f.get('name', '')}
        for f in fields
        if (f.get('field_type') or f.get('type') or '') in ('step', 'Step')
    ]
    current_idx = 0
    data = record.get('data', {}) if record else {}
    if isinstance(data, str):
        try:
            data = json.loads(data or '{}')
        except Exception:
            data = {}
    if isinstance(data, dict):
        saved_step = str(data.get('step') or '').strip()
        for i, s in enumerate(steps):
            if saved_step == s['code']:
                current_idx = i
                break
    return fields, (version or {}), steps, current_idx


def collect_field_codes(fields: list, data: dict) -> set:
    """统计已填写（非空值）的字段 code 集合。"""
    codes = set()
    for f in fields:
        code = f.get('code', '')
        if not code:
            continue
        v = (data or {}).get(code)
        if isinstance(v, str) and not v.strip():
            continue
        if v is not None and v != '':
            codes.add(code)
    return codes


def get_existing_data(record: dict) -> dict:
    """返回记录中已填写的字段值（dict）。"""
    data = record.get('data', {}) if record else {}
    if isinstance(data, str):
        data = json.loads(data or '{}')
    return data


def build_filling_user_prompt(question: str, history: list,
                              file_name: str = '', file_text: str = '',
                              fields: list = None, data: dict = None,
                              step_name: str = '', steps: list = None,
                              current_idx: int = 0,
                              tools_payload: dict = None) -> str:
    """组装自动填报的用户提示词（含表单字段、已有值、步骤与对话历史）。"""
    codes = collect_field_codes(fields or [], data or {})
    fields_desc = []
    for f in (fields or []):
        code = f.get('code', '')
        item = {
            "code": code,
            "name": f.get('name', code),
            "type": f.get('type') or f.get('field_type') or 'input',
            "required": bool(f.get('required')),
            "options": f.get('options', []) or [],
        }
        if code in codes:
            item['filled'] = True
        fields_desc.append(item)
    fields_json = json.dumps(fields_desc, ensure_ascii=False)

    # 当前步骤 / 下一步 描述
    if steps:
        try:
            ci = int(current_idx or 0)
        except Exception:
            ci = 0
        if 0 <= ci < len(steps):
            cur = steps[ci]
            nxt = steps[ci + 1].get('name', '') if ci + 1 < len(steps) else '提交'
            current_step = (
                f"第 {ci + 1}/{len(steps)} 步：{cur.get('name', '')}"
                f"（下一步：{nxt}；当前步骤必填项全 filled 后 next_step 返回\"{nxt}\"）"
            )
        else:
            current_step = step_name or f"第 {ci + 1} 步"
    else:
        current_step = step_name or "当前步骤：汇总数据（无分步）"

    system = FILLING_AUTO_FILL_SYSTEM_PROMPT.format(
        current_step=current_step,
        fields_json=fields_json,
    )

    parts = [system]
    # 严格服务范围：只围绕当前报告填报提供帮助，拒绝无关问题
    parts.append(
        "【严格服务范围】你是当前这份年度报告的填报助手，只能回答与当前报告的信息项、"
        "填报值、填报规则、进度和下一步操作相关的问题。"
        "对于生活常识、闲聊、娱乐、其他无关业务或无法从当前表单信息项和已填数据判断的问题，"
        "必须礼貌拒绝并引导用户回到当前报告填报，禁止编造表单中没有的信息项或数值。"
        "推荐填写值时，只能引用本提示词提供的表单字段、用户信息、历史数据和上传文件内容，"
        "并明确写出对应的信息项名称与建议值。"
    )

    # tools 提示词 + 服务端已组装的数据（供大模型直接引用）
    if tools_payload:
        from constants import FILLING_TOOL_SYSTEM_PROMPT
        parts.append(FILLING_TOOL_SYSTEM_PROMPT)
        parts.append(
            "## 工具返回数据\n"
            + json.dumps(tools_payload, ensure_ascii=False, separators=(',', ':'))
        )

    if history:
        turns = []
        for m in history[-6:]:
            text = (m.get('content') or '').strip()
            if not text:
                continue
            turns.append(('用户：' if m.get('role') == 'user' else '助手：') + text[:800])
        if turns:
            parts.append("## 对话历史\n" + "\n".join(turns))

    if file_text:
        parts.append(f"## 用户上传的文件（{file_name}）正文\n{file_text}")

    parts.append(f"## 用户本次问题\n{question}")
    return "\n\n".join(parts)


def file_to_text(file_id: str) -> tuple:
    """按 file_id 读取解析上传文件文本，返回 (filename, text)；失败返回 ('', '')。"""
    if not file_id:
        return '', ''
    try:
        from database import PROJECT_ROOT
        path = file_id
        if not os.path.isabs(path):
            path = os.path.join(PROJECT_ROOT, path)
        if not os.path.exists(path):
            return os.path.basename(file_id), ''
        with open(path, 'rb') as f:
            data = f.read()
        text = (read_file_text(data, os.path.basename(path)) or '').strip()
        return os.path.basename(file_id), text[:20000]
    except Exception:
        return os.path.basename(file_id), ''


def upload_meta_path(filepath: str) -> str:
    """上传文件对应的 sidecar 元数据路径（保存用户上传时的原始文件名）。"""
    return filepath + '.meta.json'


def safe_upload_path(file_id: str) -> tuple:
    """把 file_id 解析为 DATA_DIR 内的绝对路径，越权返回 (None, 原因)。"""
    from database import PROJECT_ROOT, DATA_DIR

    if not file_id:
        return None, '未提供文件标识'
    try:
        path = file_id if os.path.isabs(file_id) else os.path.join(PROJECT_ROOT, file_id)
        path = os.path.abspath(path)
        data_root = os.path.abspath(DATA_DIR)
        if os.path.commonpath([path, data_root]) != data_root:
            return None, '文件路径不在允许的数据目录内，已拒绝访问。'
        return path, ''
    except (ValueError, TypeError, OSError):
        return None, '文件路径无效，已拒绝访问。'


def read_upload_meta(path: str) -> dict:
    """读取上传时的 sidecar 元数据（原始文件名 / 上传者 / 上传时间）。"""
    try:
        with open(upload_meta_path(path), 'r', encoding='utf-8') as mf:
            meta = json.load(mf) or {}
    except Exception:
        return {}
    return meta if isinstance(meta, dict) else {}


def describe_uploaded_file(file_id: str) -> dict:
    """轻量描述已上传文件（不解析正文），供消息记录展示与下载校验。

    返回 ``{file_id, display_name, exists, size, uploaded_by, uploaded_at,
    note, path}``；path 仅服务端内部使用，不应对外下发。
    """
    info = {
        'file_id': file_id or '',
        'display_name': os.path.basename(file_id or ''),
        'exists': False, 'size': 0, 'uploaded_by': None,
        'uploaded_at': '', 'note': '', 'path': '',
    }
    path, err = safe_upload_path(file_id)
    if err:
        info['note'] = err
        return info
    if not os.path.isfile(path):
        info['note'] = '文件不存在或已被清理，请重新上传。'
        return info
    meta = read_upload_meta(path)
    info.update({
        'display_name': str(meta.get('filename') or info['display_name']),
        'exists': True,
        'size': os.path.getsize(path),
        'uploaded_by': meta.get('uploaded_by'),
        'uploaded_at': str(meta.get('uploaded_at') or ''),
        'path': path,
    })
    return info


def resolve_uploaded_file(file_id: str, max_chars: int = 20000) -> dict:
    """结构化解析智能问答上传的文件。

    返回 ``{display_name, text, parsed, note, file_id}``：
    - 只允许读取 DATA_DIR 内的文件，防止借 file_id 做任意文件读取；
    - 优先从 sidecar 元数据还原原始文件名（磁盘上是 uuid 文件名）；
    - 解析不出正文时给出明确 note，调用方据此提示用户而不是静默丢弃。
    """
    from database import PROJECT_ROOT, DATA_DIR

    info = {
        'display_name': os.path.basename(file_id or ''),
        'text': '', 'parsed': False, 'note': '', 'file_id': file_id or '',
    }
    if not file_id:
        return info
    try:
        path = file_id if os.path.isabs(file_id) else os.path.join(PROJECT_ROOT, file_id)
        path = os.path.abspath(path)
        data_root = os.path.abspath(DATA_DIR)
        try:
            inside = os.path.commonpath([path, data_root]) == data_root
        except ValueError:
            inside = False
        if not inside:
            info['note'] = '文件路径不在允许的数据目录内，已拒绝读取。'
            return info
        if not os.path.isfile(path):
            info['note'] = '文件不存在或已被清理，请重新上传。'
            return info

        meta = upload_meta_path(path)
        if os.path.isfile(meta):
            try:
                with open(meta, 'r', encoding='utf-8') as mf:
                    original = (json.load(mf) or {}).get('filename')
                if original:
                    info['display_name'] = str(original)
            except Exception:
                pass

        with open(path, 'rb') as f:
            data = f.read()
        # 按磁盘文件扩展名选择解析器，展示名只用于回显
        text = (read_file_text(data, os.path.basename(path)) or '').strip()
        if text:
            info['text'] = text[:max_chars]
            info['parsed'] = True
            if len(text) > max_chars:
                info['note'] = f'文件正文较长，已截取前 {max_chars} 字符。'
        else:
            info['note'] = '文件未提取到文本内容（可能是空文件、图片或扫描件）。'
    except ValueError as exc:
        info['note'] = (f'服务端无法解析该文件：{exc}。'
                        '建议改传 PDF / Word / Excel / TXT 等可解析格式。')
    except Exception as exc:  # noqa: BLE001
        info['note'] = f'读取文件失败：{exc}'
    return info


# ==================== 填报 tools 数据（user_profile / history_submissions）============
def build_fill_tools_payload(user: dict, template_id: int, limit: int = 5) -> dict:
    """组装「闲聊触发 tools」数据，返回：
    ``{
      user_profile:   {username, display_name, company_name, phone, ...},
      history:        [{id, user, template_id, template_name, data, progress, status, updated_at}],
    }``
    历史填报取同模板 (template_id) 下 status != 'draft' 且 progress >= 1 的记录，
    按 updated_at 倒序，最多 limit 条。
    """
    user_profile = {}
    if isinstance(user, dict):
        for k in ('username', 'display_name', 'company_name', 'phone', 'email',
                  'unified_credit_code', 'registered_capital', 'established_date',
                  'company_type', 'business_scope', 'business_address',
                  'business_phone', 'legal_person'):
            v = user.get(k)
            if v not in (None, ''):
                user_profile[k] = v

    history: list = []
    try:
        is_admin = (user.get('role') or '').strip().lower() == 'admin' if isinstance(user, dict) else False
        conn = get_connection()
        if is_admin:
            sql = ("SELECT fr.id, fr.user_id, fr.template_id, ft.name AS template_name, "
                   "fr.data_json, fr.status, fr.progress, fr.updated_at, "
                   "u.display_name, u.username "
                   "FROM form_records fr "
                   "LEFT JOIN form_templates ft ON ft.id = fr.template_id "
                   "LEFT JOIN users u ON u.id = fr.user_id "
                   "WHERE fr.template_id = ? AND COALESCE(fr.progress, 0) >= 1 "
                   "ORDER BY fr.updated_at DESC LIMIT ?")
            args = [int(template_id), int(limit)]
        else:
            sql = ("SELECT fr.id, fr.user_id, fr.template_id, ft.name AS template_name, "
                   "fr.data_json, fr.status, fr.progress, fr.updated_at, "
                   "u.display_name, u.username "
                   "FROM form_records fr "
                   "LEFT JOIN form_templates ft ON ft.id = fr.template_id "
                   "LEFT JOIN users u ON u.id = fr.user_id "
                   "WHERE fr.user_id = ? AND fr.template_id = ? AND COALESCE(fr.progress, 0) >= 1 "
                   "ORDER BY fr.updated_at DESC LIMIT ?")
            args = [int(user.get('id') or 0), int(template_id), int(limit)]
        rows = conn.execute(sql, args).fetchall()
        for r in rows:
            d = dict(r)
            try:
                data = json.loads(d.pop('data_json') or '{}')
            except Exception:
                data = {}
            d['data'] = data
            dn = (d.get('display_name') or '').strip()
            un = (d.get('username') or '').strip()
            d['user'] = dn or un
            d.pop('display_name', None)
            d.pop('username', None)
            history.append(d)
    except Exception:
        pass

    # 接口取数建议作为第三类工具数据，供助手推荐填写值并标注来源
    interface_suggestions = []
    try:
        from api.routes_integration import build_suggestions
        interface_suggestions = build_suggestions(user)
    except Exception:
        pass
    return {'user_profile': user_profile, 'history': history,
            'interface_suggestions': interface_suggestions}


# ==================== 智能问答：全部报告上下文注入 ====================
def build_qa_reports_system_prompt(user_id: int, user: dict = None,
                                   focus_report_id: int = None) -> str:
    """组装 hermes 的 system message：当前用户全部年报 + 表单信息项 + 已填值。

    智能问答页可以询问任意一份报告；system message 中把所有报告按年度倒序
    注入，并标记 focus_report_id（若前端选择了具体报告）。模型在用户给出
    明确字段值时，按 QA_REPORTS_SYSTEM_PROMPT 约定输出 FIELD_FILLS_JSON。
    """
    from services import form_service as _form_service

    reports = []
    try:
        conn = get_connection()
        rows = conn.execute(
            "SELECT id, name, year, status, progress, template_id, template_name, "
            "template_version, record_id, created_at, updated_at "
            "FROM annual_reports WHERE user_id = ? ORDER BY year DESC, id DESC",
            (int(user_id),),
        ).fetchall()
    except Exception:
        rows = []

    for row in rows or []:
        rep = dict(row)
        record = None
        if rep.get('record_id'):
            try:
                record = _form_service.get_record(int(rep['record_id']))
            except Exception:
                record = None
        version = None
        if record:
            try:
                version = get_version_by_template(record.get('template_id') or rep.get('template_id'))
            except Exception:
                version = None
        fields = (version or {}).get('fields', []) or []
        data = get_existing_data(record or {})

        compact_fields = []
        unfilled_required = []
        for f in fields:
            code = f.get('code')
            if not code or (f.get('field_type') or f.get('type')) == 'step':
                continue
            value = data.get(code, '')
            item = {
                'code': code,
                'name': f.get('name') or code,
                'type': f.get('field_type') or f.get('type') or 'text',
                'required': bool(f.get('required')),
                'value': value,
            }
            opts = f.get('options') or []
            if opts:
                item['options'] = opts[:12]
            compact_fields.append(item)
            if item['required'] and (value is None or value == ''):
                unfilled_required.append(item['name'])

        reports.append({
            'report_id': rep.get('id'),
            'report_name': rep.get('name'),
            'year': rep.get('year'),
            'status': rep.get('status'),
            'progress': rep.get('progress'),
            'template_name': rep.get('template_name'),
            'template_version': rep.get('template_version'),
            'record_id': rep.get('record_id'),
            'fields_count': len(compact_fields),
            'unfilled_required': unfilled_required[:30],
            'fields': compact_fields,
        })

    if focus_report_id:
        try:
            fid = int(focus_report_id)
            reports.sort(key=lambda x: 0 if x.get('report_id') == fid else 1)
        except Exception:
            pass

    profile = {}
    if isinstance(user, dict):
        for k in ('username', 'display_name', 'company_name', 'phone', 'email',
                  'unified_credit_code', 'company_type', 'legal_person',
                  'registered_capital', 'business_scope', 'business_address'):
            v = user.get(k)
            if v not in (None, ''):
                profile[k] = v
        custom = user.get('custom_fields')
        if isinstance(custom, str):
            try:
                custom = json.loads(custom or '{}')
            except Exception:
                custom = {}
        if isinstance(custom, dict):
            profile.update({k: v for k, v in custom.items() if v not in (None, '')})

    payload = {
        'focus_report_id': int(focus_report_id) if focus_report_id else None,
        'user_profile': profile,
        'report_count': len(reports),
        'reports': reports,
    }
    return QA_REPORTS_SYSTEM_PROMPT + json.dumps(payload, ensure_ascii=False, separators=(',', ':'))


def get_qa_reports_stats(user_id: int, focus_report_id: int = None) -> dict:
    """统计注入 Hermes 的报告规模，用于聊天界面展示真实的上下文加载步骤。"""
    try:
        conn = get_connection()
        rows = conn.execute(
            "SELECT id, template_id FROM annual_reports WHERE user_id = ? "
            "ORDER BY year DESC, id DESC", (int(user_id),),
        ).fetchall()
    except Exception:
        rows = []
    fields_count = 0
    for row in rows or []:
        r = dict(row)
        try:
            version = get_version_by_template(r.get('template_id'))
            fields_count += sum(
                1 for f in (version or {}).get('fields', []) or []
                if (f.get('field_type') or f.get('type')) != 'step'
            )
        except Exception:
            pass
    return {
        'report_count': len(rows or []),
        'fields_count': fields_count,
        'focus_report_id': int(focus_report_id) if focus_report_id else None,
    }


# ==================== LLM 响应解析 ====================

def parse_filling_response(raw: str) -> dict:
    """解析 LLM 输出为 {answer, follow_up_options, field_fills, field_options, next_step}。"""
    raw = (raw or '').strip()
    if not raw:
        return {'answer': '抱歉，这次没有生成有效回答，请再试一次。',
                'follow_up_options': [], 'field_fills': [], 'field_options': [], 'next_step': ''}

    text = raw
    # 去掉 markdown 代码围栏
    if '```' in text:
        import re
        m = re.search(r'```(?:json)?\s*(.*?)```', text, re.S)
        if m:
            text = m.group(1).strip()

    start = text.find('{')
    if start >= 0:
        try:
            obj = json.loads(text[start:])
            if isinstance(obj, dict):
                fills = []
                for item in obj.get('field_fills') or []:
                    if not isinstance(item, dict):
                        continue
                    code = (item.get('code') or '').strip()
                    value = item.get('value')
                    if code and value not in (None, ''):
                        fill = {
                            'code': code,
                            'value': value,
                            'field_name': item.get('field_name', ''),
                        }
                        # 接口取数建议必须把来源透传到前端展示
                        for key in ('source_label', 'source'):
                            if item.get(key):
                                fill[key] = item[key]
                        fills.append(fill)
                # 枚举候选项（前端以 chips 方式渲染，可点选填表）
                # 兼容三种格式:
                #   [{"label": "企业法人", "value": "2"}]   新版
                #   ["企业法人"]                            旧版降级
                #   {"label": "企业法人", "value": "2"} 不带 type
                options = []
                for item in (obj.get('field_options') or []):
                    if not isinstance(item, dict):
                        continue
                    code = (item.get('code') or '').strip()
                    opts_in = item.get('options') or []
                    if not isinstance(opts_in, list):
                        continue
                    out = []
                    for o in opts_in[:8]:
                        if isinstance(o, dict):
                            label = str(o.get('label') or o.get('name') or '').strip()
                            value = o.get('value', '')
                            value = '' if value is None else str(value).strip()
                            if label or value:
                                out.append({'label': label, 'value': value})
                        elif isinstance(o, (str, int, float)):
                            s = str(o).strip()
                            if s:
                                out.append({'label': s, 'value': s})
                    if not code or not out:
                        continue
                    options.append({
                        'code': code,
                        'field_name': (item.get('field_name') or '').strip(),
                        'options': out,
                    })
                next_step = str(obj.get('next_step') or '').strip()
                follow_ups = []
                for item in (obj.get('follow_up_options') or []):
                    if isinstance(item, str) and item.strip():
                        follow_ups.append(item.strip())
                    elif isinstance(item, dict):
                        label = str(item.get('label') or item.get('text') or '').strip()
                        if label:
                            follow_ups.append(label)
                # 兼容旧模型输出：仅有 next_action 时作为唯一候选项
                if not follow_ups:
                    legacy = str(obj.get('next_action') or '').strip()
                    if legacy:
                        follow_ups = [legacy]
                return {
                    'answer': str(obj.get('answer') or '').strip(),
                    'follow_up_options': follow_ups[:4],
                    'field_fills': fills,
                    'field_options': options,
                    'next_step': next_step,
                }
        except Exception:
            pass

    # 解析失败降级：原文作为回答
    return {'answer': raw, 'follow_up_options': [],
            'field_fills': [], 'field_options': [], 'next_step': ''}
