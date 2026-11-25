"""
Filling service - smart filling (聊天自动填报)
"""
import json
import os
from typing import Optional

from database import get_connection
from file_parsers import read_file_text
from constants import FILLING_AUTO_FILL_SYSTEM_PROMPT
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


def calc_progress(fields: list, data: dict) -> int:
    """按已填信息项数量计算填写进度百分比（step 占位行不计入）。"""
    items = [f for f in (fields or [])
             if (f.get('field_type') or f.get('type') or '') != 'step']
    total = len(items) or 1
    return min(100, int(len(collect_field_codes(items, data)) / total * 100))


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
                              current_idx: int = 0) -> str:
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


# ==================== LLM 响应解析 ====================

def parse_filling_response(raw: str) -> dict:
    """解析 LLM 输出为 {answer, next_action, field_fills, field_options, next_step}。"""
    raw = (raw or '').strip()
    if not raw:
        return {'answer': '抱歉，这次没有生成有效回答，请再试一次。',
                'next_action': '', 'field_fills': [], 'field_options': [], 'next_step': ''}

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
                        fills.append({
                            'code': code,
                            'value': value,
                            'field_name': item.get('field_name', ''),
                        })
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
                next_action = str(obj.get('next_action') or '').strip()
                return {
                    'answer': str(obj.get('answer') or '').strip(),
                    'next_action': next_action,
                    'field_fills': fills,
                    'field_options': options,
                    'next_step': next_step,
                }
        except Exception:
            pass

    # 解析失败降级：原文作为回答
    return {'answer': raw, 'next_action': '',
            'field_fills': [], 'field_options': [], 'next_step': ''}
