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
    """根据填报记录取当前表单版本，返回 (fields, version)。"""
    version = get_version_by_template(record['template_id']) if record else None
    fields = version.get('fields', []) if version else []
    return fields, (version or {})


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
    """按已填信息项数量计算填写进度百分比。"""
    total = len(fields) or 1
    return min(100, int(len(collect_field_codes(fields, data)) / total * 100))


def get_existing_data(record: dict) -> dict:
    """返回记录中已填写的字段值（dict）。"""
    data = record.get('data', {}) if record else {}
    if isinstance(data, str):
        data = json.loads(data or '{}')
    return data


def build_filling_user_prompt(question: str, history: list,
                              file_name: str = '', file_text: str = '',
                              fields: list = None, data: dict = None) -> str:
    """组装自动填报的用户提示词（含表单字段、已有值与对话历史）。"""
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

    system = FILLING_AUTO_FILL_SYSTEM_PROMPT.format(fields_json=fields_json)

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
    """解析 LLM 输出为 {answer, field_fills}；解析失败时把原文作为 answer。"""
    raw = (raw or '').strip()
    if not raw:
        return {'answer': '抱歉，这次没有生成有效回答，请再试一次。', 'field_fills': []}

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
                return {
                    'answer': str(obj.get('answer') or '').strip(),
                    'field_fills': fills,
                }
        except Exception:
            pass

    # 解析失败降级：原文作为回答
    return {'answer': raw, 'field_fills': []}
