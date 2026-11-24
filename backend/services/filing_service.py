"""
Filling service - smart filling with AI auto-fill
"""
import json
import re
import os
import base64
import mimetypes
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock, init_db
import database
from services.form_service import get_filling_record, get_version_by_template, save_record_data, submit_record


def auto_fill_form(record_id: int) -> dict:
    """
    Simulate AI auto-fill: populate form fields with representative data.
    Returns the filled record with source annotations.
    """
    record = database.get_connection().execute(
        "SELECT * FROM form_records WHERE id = ?", (record_id,)
    ).fetchone()
    if not record:
        return None
    record = dict(record)
    template_id = record['template_id']
    version = get_version_by_template(template_id)
    if not version:
        return record

    fields = version['fields']
    existing_data = record.get('data', {})
    if isinstance(existing_data, str):
        existing_data = json.loads(existing_data or '{}')

    # Simulated AI data source
    ai_data = {
        "企业名称": "郴州市示例餐饮管理有限公司",
        "统一社会信用代码": "91431000MA4L2XW62X",
        "营业执照注册号": "431000000123456",
        "法定代表人": "张明华",
        "注册资本": "500.00万元人民币",
        "成立日期": "2015-06-20",
        "企业类型": "有限责任公司（自然人投资或控股）",
        "经营状态": "存续（在营、开业、在册）",
        "注册地址": "湖南省郴州市北湖区五岭大道128号",
        "经营范围": "餐饮服务；食品销售；食品经营",
        "从业人数": "156",
        "营业收入": "3860.00万元",
        "净利润": "456.00万元",
        "资产总额": "2340.00万元",
        "负债总额": "1280.00万元",
        "社保参保人数": "152",
        "所属许可行业": "餐饮服务",
    }
    
    filled = {}
    sources = []
    for field in fields:
        code = field.get('code', '')
        name = field.get('name', code)
        if code in ai_data:
            filled[code] = ai_data[code]
            sources.append({
                "field": code,
                "field_name": name,
                "value": ai_data[code],
                "source": "智能归集数据",
                "confidence": 0.92
            })
    
    existing_data.update(filled)
    new_progress = min(100, int(len([f for f in fields if f['code'] in existing_data and str(existing_data.get(f['code'], '')).strip()]) / max(len(fields), 1) * 100))
    return save_record_data(record_id, existing_data, new_progress)


def simulate_ai_response(question: str, form_context: list, user_id: int, bot_id: int) -> dict:
    """
    Simulate AI chat response that can fill form fields.
    form_context: list of form field definitions [{code, name, ...}]
    """
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Simple keyword-based mock AI response
    answer = ""
    field_fills = []
    
    field_names = "、".join([f.get('name', '') for f in form_context])
    
    if any(kw in question for kw in ['企业名称', '公司名', '叫什么']):
        answer = "根据贵企业在市场监管部门登记的信息，企业名称为：**郴州市示例餐饮管理有限公司**。统一社会信用代码为：91431000MA4L2XW62X。"
        if '企业名称' in [f['code'] for f in form_context]:
            field_fills.append({"code": "企业名称", "value": "郴州市示例餐饮管理有限公司"})
    elif any(kw in question for kw in ['法人', '法定代表']):
        answer = "贵公司的法定代表人为**张明华**。"
        if '法定代表人' in [f['code'] for f in form_context]:
            field_fills.append({"code": "法定代表人", "value": "张明华"})
    elif any(kw in question for kw in ['注册资本']):
        answer = "贵公司注册资本为**500.00万元人民币**。"
        if '注册资本' in [f['code'] for f in form_context]:
            field_fills.append({"code": "注册资本", "value": "500.00万元人民币"})
    elif any(kw in question for kw in ['地址', '注册地址']):
        answer = "贵公司注册地址为：**湖南省郴州市北湖区五岭大道128号**。"
        if '注册地址' in [f['code'] for f in form_context]:
            field_fills.append({"code": "注册地址", "value": "湖南省郴州市北湖区五岭大道128号"})
    elif any(kw in question for kw in ['从业人数', '员工']):
        answer = "贵公司当前从业人数为 **156人**，其中社保参保人数152人。"
        if '从业人数' in [f['code'] for f in form_context]:
            field_fills.append({"code": "从业人数", "value": "156"})
    elif any(kw in question for kw in ['营业收入', '营收']):
        answer = "贵公司上一年度营业收入为 **3860.00万元**，净利润456.00万元。"
        if '营业收入' in [f['code'] for f in form_context]:
            field_fills.append({"code": "营业收入", "value": "3860.00万元"})
    elif any(kw in question for kw in ['经营范围']):
        answer = "贵公司经营范围为：**餐饮服务；食品销售；食品经营**。"
        if '经营范围' in [f['code'] for f in form_context]:
            field_fills.append({"code": "经营范围", "value": "餐饮服务；食品销售；食品经营"})
    elif any(kw in question for kw in ['社保']):
        answer = "贵公司上一年度社保参保人数为 **152人**。"
        if '社保参保人数' in [f['code'] for f in form_context]:
            field_fills.append({"code": "社保参保人数", "value": "152"})
    else:
        answer = f"已收到你的问题：\"{question}\"。根据企业年报填报指南，{field_names[:50]}… 这些项目需要如实填写。建议参考《企业信息公示暂行条例》《个体工商户年度报告暂行办法》等相关规定。如有具体数据问题，可输入具体字段名称获取对应信息。例如：\"法人在哪里填写？\"、\"注册资本怎么填？\""

    return {
        "answer": answer,
        "field_fills": field_fills,
        "sources": field_fills if field_fills else [],
        "suggestions": ["法人在哪里填写？", "注册资本怎么填？", "从业人数怎么填报？", "社保信息如何填写？"]
    }


def parse_image_explanation(image_base64: str, context: list) -> dict:
    """
    Simulate image analysis: read an uploaded image and explain its relevance.
    """
    return {
        "answer": "已识别上传文件，检测到营业执照扫描件。根据图片内容识别到：\n- **企业名称**：郴州市示例餐饮管理有限公司\n- **统一社会信用代码**：91431000MA4L2XW62X\n- **法定代表人**：张明华\n- **注册资本**：500.00万元\n\n这些字段已自动匹配到对应表单字段，是否将识别结果填入表单？",
        "field_fills": [
            {"code": "企业名称", "value": "郴州市示例餐饮管理有限公司"},
            {"code": "统一社会信用代码", "value": "91431000MA4L2XW62X"},
            {"code": "法定代表人", "value": "张明华"},
            {"code": "注册资本", "value": "500.00万元人民币"}
        ]
    }
