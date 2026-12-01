"""
Seed data - create initial demo data on first run
"""
import json
from datetime import datetime

from database import get_connection, write_lock, init_db
from services import form_service


SAMPLE_LLM_MODELS = [
    {
        "name": "qwen-max",
        "display_name": "通义千问-Max",
        "model_type": "text",
        "version": "qwen3",
        "provider": "alibaba",
        "model_id": "qwen-max",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": "sk-demo-123456789",
        "params": {"temperature": 0.7, "max_tokens": 4096, "top_p": 0.9, "context_length": 32768},
        "support_image": 1,
        "enable_deep_thinking": 1,
        "is_default": 1,
        "description": "阿里云百炼通义千问旗舰模型，支持智能问答与年报智能填报"
    },
    {
        "name": "glm-4-plus",
        "display_name": "智谱-GLM-4-Plus",
        "model_type": "text",
        "version": "glm-4",
        "provider": "zhipu",
        "model_id": "glm-4-plus",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "api_key": "sk-demo-glm-2025",
        "params": {"temperature": 0.5, "max_tokens": 8192, "top_p": 0.9, "context_length": 32768},
        "support_image": 0,
        "enable_deep_thinking": 1,
        "is_default": 0,
        "description": "智谱GLM-4-Plus大模型，适用于智能填报与年报问答"
    },
    {
        "name": "qwen-vl-max",
        "display_name": "通义千问-VL-Max",
        "model_type": "vision",
        "version": "qwen3",
        "provider": "alibaba",
        "model_id": "qwen-vl-max",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": "sk-demo-123456789",
        "params": {"temperature": 0.3, "max_tokens": 8192, "top_p": 0.9, "context_length": 32768},
        "support_image": 1,
        "enable_deep_thinking": 0,
        "is_default": 0,
        "description": "通义千问视觉多模态模型，支持营业执照图片识别"
    },
]

SAMPLE_AGENTS = [
    {
        "name": "年报智能填报助手",
        "model_id": 1,
        "system_prompt": "你是郴州市经营主体AI年报服务平台的智能填报助手。你熟悉企业年报相关政策法规，能够根据用户问题自动提取表单字段信息并填充。请使用简洁专业的语气回答，并主动给出填报建议。",
        "description": "用于智能填报场景的AI助手，支持边问边填",
        "tools": ["search", "calculate", "lookup_db", "fill_form"],
        "config": {"max_iterations": 5}
    },
    {
        "name": "年报问答专家",
        "model_id": 2,
        "system_prompt": "你是郴州市经营主体AI年报服务平台的智能问答机器人。你精通年报填报相关政策法规、业务操作指南，支持文字、图片等多模态提问。请用通俗易懂的方式回答问题，在回答中引用具体的法规条款。",
        "description": "用于智能问答场景的AI专家",
        "tools": ["kb_search", "vision_analyze", "regulation_lookup"],
        "config": {"vision_enabled": True}
    },
]
SAMPLE_BOTS = [
    {
        "name": "智能填报助手",
        "agent_id": "default",
        "model_id": 1,
        "config": {"welcome_message": "欢迎使用智能填报助手，我可以帮你解答年报填报问题并自动填充表单。", "max_history": 50},
        "greeting": "你好！我是智能填报助手，请告诉我你想询问哪个字段的问题，或上传营业执照图片进行智能填报。点击右侧面板左右可以选择不同的表单模板。"
    },
    {
        "name": "年报问答专家",
        "agent_id": "default",
        "model_id": 2,
        "config": {"welcome_message": "欢迎使用年报问答服务", "max_history": 100},
        "greeting": "你好！我是年报问答专家，可以回答你关于企业年报填报的任何问题，支持文字、图片和文件等多种提问方式。"
    },
]

SAMPLE_FORM_ITEMS = [
    # 基础信息
    {"name": "企业名称", "code": "企业名称", "field_type": "text", "required": True, "category": "基础信息", "description": "申请人/登记企业名称", "sort_order": 1, "verification": "与营业执照一致"},
    {"name": "统一社会信用代码", "code": "统一社会信用代码", "field_type": "text", "required": True, "category": "基础信息", "description": "18位统一社会信用代码", "sort_order": 2, "verification": "18位数字/字母"},
    {"name": "营业执照注册号", "code": "营业执照注册号", "field_type": "text", "required": True, "category": "基础信息", "description": "营业执照上的注册号", "sort_order": 3},
    {"name": "法定代表人", "code": "法定代表人", "field_type": "text", "required": True, "category": "基础信息", "description": "法定代表人姓名", "sort_order": 4, "verification": "与工商登记一致"},
    {"name": "注册资本", "code": "注册资本", "field_type": "text", "required": True, "category": "基础信息", "description": "注册资本金额及单位", "sort_order": 5, "verification": "格式：XXX.XX万"},
    {"name": "成立日期", "code": "成立日期", "field_type": "date", "required": True, "category": "基础信息", "description": "企业成立日期", "sort_order": 6, "verification": "格式：YYYY-MM-DD"},
    {"name": "企业类型", "code": "企业类型", "field_type": "select", "required": True, "category": "基础信息", "description": "企业类型", "sort_order": 7, "options": ["有限责任公司", "股份有限公司", "个人独资企业", "合伙企业", "个体工商户", "农民专业合作社"]},
    {"name": "经营状态", "code": "经营状态", "field_type": "select", "required": True, "category": "基础信息", "description": "企业当前经营状态", "sort_order": 8, "options": ["存续（在营、开业、在册）", "注销", "吊销", "迁出", "其它"]},
    {"name": "注册地址", "code": "注册地址", "field_type": "textarea", "required": True, "category": "基础信息", "description": "住所详细地址", "sort_order": 9},
    {"name": "经营范围", "code": "经营范围", "field_type": "textarea", "required": True, "category": "基础信息", "description": "经营范围内容", "sort_order": 10},
    {"name": "联系方式", "code": "联系方式", "field_type": "text", "required": False, "category": "基础信息", "description": "手机号码或座机号", "sort_order": 11, "verification": "11位手机或座机"},
    # 财务信息
    {"name": "从业人数", "code": "从业人数", "field_type": "number", "required": True, "category": "财务信息", "description": "企业上一年度从业总人数", "sort_order": 20},
    {"name": "营业收入", "code": "营业收入", "field_type": "text", "required": True, "category": "财务信息", "description": "上一年度营业总收入（万元）", "sort_order": 21, "verification": "格式：XXX.XX万"},
    {"name": "净利润", "code": "净利润", "field_type": "text", "required": True, "category": "财务信息", "description": "上一年度净利润（万元）", "sort_order": 22, "verification": "格式：XXX.XX万"},
    {"name": "资产总额", "code": "资产总额", "field_type": "text", "required": True, "category": "财务信息", "description": "上一年度资产总额（万元）", "sort_order": 23, "verification": "格式：XXX.XX万"},
    {"name": "负债总额", "code": "负债总额", "field_type": "text", "required": True, "category": "财务信息", "description": "上一年度负债总额（万元）", "sort_order": 24, "verification": "格式：XXX.XX万"},
    # 社保信息
    {"name": "社保参保人数", "code": "社保参保人数", "field_type": "number", "required": True, "category": "社保信息", "description": "上一年度社保参保人数", "sort_order": 30},
    {"name": "所属许可行业", "code": "所属许可行业", "field_type": "select", "required": True, "category": "社保信息", "description": "所属行业类型", "sort_order": 31, "options": ["餐饮服务", "食品销售", "住宿业", "零售业", "建筑业", "批发业", "信息技术", "教育培训", "医疗", "交通运输", "其他"]},
]

SAMPLE_FORM_TEMPLATES = [
    {
        "name": "有限责任公司年报模板",
        "category": "年度报告",
        "entity_type": "私营公司",
        "description": "适用于私营公司的年度填报表单",
        "current_version": "v1.0",
        "fields": [
            {"code": "企业名称", "name": "企业名称", "type": "input", "required": True, "col": 12},
            {"code": "统一社会信用代码", "name": "统一社会信用代码", "type": "input", "required": True, "col": 12},
            {"code": "营业执照注册号", "name": "营业执照注册号", "type": "input", "required": True, "col": 12},
            {"code": "法定代表人", "name": "法定代表人", "type": "input", "required": True, "col": 6},
            {"code": "注册资本", "name": "注册资本", "type": "input", "required": True, "col": 6},
            {"code": "成立日期", "name": "成立日期", "type": "date", "required": True, "col": 6},
            {"code": "企业类型", "name": "企业类型", "type": "select", "required": True, "col": 6},
            {"code": "经营状态", "name": "经营状态", "type": "select", "required": True, "col": 6},
            {"code": "注册地址", "name": "注册地址", "type": "textarea", "required": True, "col": 12},
            {"code": "经营范围", "name": "经营范围", "type": "textarea", "required": True, "col": 12},
            {"code": "联系方式", "name": "联系方式", "type": "input", "required": False, "col": 6},
            {"code": "从业人数", "name": "从业人数", "type": "number", "required": True, "col": 4},
            {"code": "营业收入", "name": "营业收入", "type": "input", "required": True, "col": 4},
            {"code": "净利润", "name": "净利润", "type": "input", "required": True, "col": 4},
            {"code": "资产总额", "name": "资产总额", "type": "input", "required": True, "col": 6},
            {"code": "负债总额", "name": "负债总额", "type": "input", "required": True, "col": 6},
            {"code": "社保参保人数", "name": "社保参保人数", "type": "number", "required": True, "col": 6},
            {"code": "所属许可行业", "name": "所属许可行业", "type": "select", "required": True, "col": 6},
        ],
        "layout": {"columns": 12, "spacing": 16},
        "linkage": [
            {"source": "企业类型", "target": "营业执照注册号", "type": "visible", "when": "!=个体工商户"},
            {"source": "经营状态", "target": "从业人数", "type": "required", "when": "存续（在营、开业、在册）"}
        ],
        "is_published": 1
    },
    {
        "name": "个体工商户年报模板",
        "category": "年度报告",
        "entity_type": "个体工商户",
        "description": "适用于个体工商户的年度填报表单",
        "current_version": "v1.0",
        "fields": [
            {"code": "企业名称", "name": "个体工商户名称", "type": "input", "required": True, "col": 12},
            {"code": "统一社会信用代码", "name": "统一社会信用代码", "type": "input", "required": True, "col": 12},
            {"code": "法定代表人", "name": "经营者姓名", "type": "input", "required": True, "col": 6},
            {"code": "成立日期", "name": "登记日期", "type": "date", "required": True, "col": 6},
            {"code": "注册地址", "name": "经营场所地址", "type": "textarea", "required": True, "col": 12},
            {"code": "经营范围", "name": "经营范围", "type": "textarea", "required": True, "col": 12},
            {"code": "从业人数", "name": "从业人数", "type": "number", "required": True, "col": 6},
            {"code": "所属许可行业", "name": "所属许可行业", "type": "select", "required": True, "col": 6},
        ],
        "layout": {"columns": 12, "spacing": 16},
        "linkage": [],
        "is_published": 1
    },
]

SAMPLE_KB_DOCS = [
    {
        "name": "企业信息公示暂行条例（2014年修订版）",
        "file_type": "pdf",
        "category": "法规政策",
        "content_preview": "第一条 为了规范企业信息公示行为……"
    },
    {
        "name": "个体工商户年度报告暂行办法（2014年）",
        "file_type": "pdf",
        "category": "法规政策",
        "content_preview": "第一条 为了规范个体工商户年度报告……"
    },
    {
        "name": "年报填报常见问题解答FAQ v3.0",
        "file_type": "doc",
        "category": "填报指南",
        "content_preview": "Q1: 营业执照已经遗失，如何完成年报填报？A: 应先办理执照补发或换发……"
    },
    {
        "name": "郴州市经营主体年报填报操作指南",
        "file_type": "pdf",
        "category": "填报指南",
        "content_preview": "本指南适用于各类经营主体年报填报操作……"
    },
]


# ==================== 企业数据填报一件事：五部门表单信息项 ====================
# 每步形如 [{"code":"step_x","name":"x","field_type":"step"},
#           {"code":"...","name":"...","field_type":"text","required":true,"parent":"step_x"}]
# parent 用 step 的 code 引用（generate_layout 按 name 匹配）。

DEPT_FORMS = [
    {
        "name": "市监部门-年报（年报+清算+备案）",
        "category": "年度报告",
        "entity_type": "企业",
        "description": "依据《国家企业信用信息公示系统》年报要求，覆盖基础信息、信用状况、经营状况、许可信息、财务信息、归档提交全流程。",
        "linkage": [
            {"trigger_field": "NS_7", "trigger_value": "注销", "target_field": "QCS_3_1", "action": "show"},
            {"trigger_field": "XP_2_10", "trigger_value": "1", "target_field": "XP_2_11", "action": "show"},
            {"trigger_field": "JY_2_19", "trigger_value": "是", "target_field": "TB_1_25", "action": "show"},
            {"trigger_field": "QD_2_8", "trigger_value": "1", "target_field": "QD_2_9", "action": "show"},
        ],
        "fields": [
            {"code": "step_basic", "name": "基础信息", "field_type": "step"},
            {"code": "NS_no", "name": "统一社会信用代码", "field_type": "text", "required": True, "parent": "step_basic", "verification": "18位"},
            {"code": "NS_1", "name": "企业名称", "field_type": "text", "required": True, "parent": "step_basic"},
            {"code": "NS_2", "name": "法定代表人", "field_type": "text", "required": True, "parent": "step_basic"},
            {"code": "NS_3", "name": "注册资本（万元）", "field_type": "amount", "required": True, "parent": "step_basic"},
            {"code": "NS_4", "name": "成立日期", "field_type": "date", "required": True, "parent": "step_basic"},
            {"code": "NS_5", "name": "注册地址", "field_type": "text", "required": True, "parent": "step_basic"},
            {"code": "NS_6", "name": "经营范围", "field_type": "text", "required": True, "parent": "step_basic"},
            {"code": "NS_7", "name": "登记状态", "field_type": "select", "required": True, "parent": "step_basic", "options": ["存续（在营、开业、在册）", "注销", "吊销", "迁出"]},
            {"code": "NS_8", "name": "所属行业", "field_type": "select", "required": True, "parent": "step_basic", "options": ["制造业", "零售业", "批发业", "住宿业", "餐饮业", "建筑业", "交通运输", "信息技术", "金融业", "教育培训", "医疗卫生", "其他"]},
            {"code": "NS_9", "name": "从业人数（人）", "field_type": "number", "required": True, "parent": "step_basic"},
            {"code": "NS_10", "name": "联系人", "field_type": "text", "required": True, "parent": "step_basic"},
            {"code": "NS_11", "name": "联系电话", "field_type": "text", "required": True, "parent": "step_basic", "verification": "11位手机或座机"},
            {"code": "NS_12", "name": "电子邮箱", "field_type": "text", "required": False, "parent": "step_basic", "verification": "邮箱格式"},

            {"code": "step_credit", "name": "信用状况", "field_type": "step"},
            {"code": "NC_1_1", "name": "企业有无未结清的动产抵押登记？", "field_type": "boolean", "required": True, "parent": "step_credit", "options": ["是", "否"]},
            {"code": "NC_1_2", "name": "企业有无股权出质登记？", "field_type": "boolean", "required": True, "parent": "step_credit", "options": ["是", "否"]},
            {"code": "NC_1_3", "name": "股东认缴出资额（万元）", "field_type": "amount", "required": False, "parent": "step_credit"},
            {"code": "XP_2_10", "name": "是否有行政处罚信息", "field_type": "boolean", "required": True, "parent": "step_credit", "options": ["是", "否"]},
            {"code": "XP_2_11", "name": "处罚详情", "field_type": "text", "required": False, "parent": "step_credit"},
            {"code": "WYBD_2_12", "name": "是否正常经营", "field_type": "select", "required": True, "parent": "step_credit", "options": ["正常（主要开展经营活动）", "迁入", "迁出", "因突发事件停止经营", "自建自用厂房"]},

            {"code": "step_biz", "name": "经营状况", "field_type": "step"},
            {"code": "JY_1_13", "name": "我确认信息（签字）", "field_type": "text", "required": True, "parent": "step_biz"},
            {"code": "JY_1_15", "name": "是否利用网站经营（展示）？", "field_type": "boolean", "required": True, "parent": "step_biz", "options": ["是", "否"]},
            {"code": "JY_2_17", "name": "互联网网站（小程序）名称链接", "field_type": "text", "required": False, "parent": "step_biz"},
            {"code": "JY_2_18", "name": "人员名称/职务/联系方式", "field_type": "text", "required": False, "parent": "step_biz"},
            {"code": "JY_2_19", "name": "商标变更情况", "field_type": "select", "required": False, "parent": "step_biz", "options": ["无", "有", "未填写"]},
            {"code": "SB_2_20", "name": "是否列入经营异常名录？", "field_type": "boolean", "required": True, "parent": "step_biz", "options": ["是", "否"]},
            {"code": "QJ_2_24", "name": "企业有无对外担保？", "field_type": "boolean", "required": True, "parent": "step_biz", "options": ["是", "否"]},
            {"code": "TB_1_25", "name": "商标", "field_type": "boolean", "required": False, "parent": "step_biz", "options": ["有", "无"]},
            {"code": "TB_2_26", "name": "商标使用许可备案情况", "field_type": "text", "required": False, "parent": "step_biz"},
            {"code": "SQ_2_28", "name": "软件著作权", "field_type": "boolean", "required": False, "parent": "step_biz", "options": ["有", "无"]},

            {"code": "step_license", "name": "许可信息", "field_type": "step"},
            {"code": "XK_2_14", "name": "是否有行政许可信息", "field_type": "boolean", "required": True, "parent": "step_license", "options": ["是", "否"]},
            {"code": "XK_2_15", "name": "许可事项", "field_type": "text", "required": False, "parent": "step_license"},
            {"code": "XK_2_16", "name": "许可批准文号", "field_type": "text", "required": False, "parent": "step_license"},

            {"code": "step_finance", "name": "财务信息", "field_type": "step"},
            {"code": "CW_1_29", "name": "净利润（万元）", "field_type": "amount", "required": True, "parent": "step_finance"},
            {"code": "CW_1_30", "name": "营业总收入（万元）", "field_type": "amount", "required": True, "parent": "step_finance"},
            {"code": "CW_1_31", "name": "资产总额（万元）", "field_type": "amount", "required": True, "parent": "step_finance"},
            {"code": "CW_1_32", "name": "负债总额（万元）", "field_type": "amount", "required": True, "parent": "step_finance"},
            {"code": "CW_1_33", "name": "所有者权益合计（万元）", "field_type": "amount", "required": True, "parent": "step_finance"},
            {"code": "CW_2_35", "name": "资产保值增值率（%）", "field_type": "number", "required": False, "parent": "step_finance"},
            {"code": "CW_2_36", "name": "纳税额（万元）", "field_type": "amount", "required": False, "parent": "step_finance"},
            {"code": "CW_2_37", "name": "税费（万元）", "field_type": "amount", "required": False, "parent": "step_finance"},

            {"code": "step_archive", "name": "归档与提交", "field_type": "step"},
            {"code": "QCS_3_1", "name": "是否涉及注销/吊销清算？", "field_type": "boolean", "required": True, "parent": "step_archive", "options": ["是", "否"]},
            {"code": "QCS_2_2", "name": "清算组负责人", "field_type": "text", "required": False, "parent": "step_archive"},
            {"code": "QCS_2_3", "name": "出具清算报告的日期", "field_type": "date", "required": False, "parent": "step_archive"},
            {"code": "QCS_2_4", "name": "清算原因", "field_type": "select", "required": False, "parent": "step_archive", "options": ["经营到期", "股东会决议解散", "人民法院依法解散", "行政机关依法吊销许可", "企业破产", "其他"]},
            {"code": "archive_uploader", "name": "请签字盖章（上传PDF）", "field_type": "file", "required": True, "parent": "step_archive"},
        ],
    },
    {
        "name": "人社厅-毕业生就业与入职登记表",
        "category": "年度报告",
        "entity_type": "企业",
        "description": "毕业生个人服务信息填报 + 入职登记信息（知识产权、学籍编号、健康状况、监护人、就业地区、专业类等）。",
        "linkage": [
            {"trigger_field": "zn005", "trigger_value": "残疾", "target_field": "zn006", "action": "show"},
            {"trigger_field": "zn005", "trigger_value": "失能", "target_field": "zn016", "action": "show"},
        ],
        "fields": [
            {"code": "step_grad_base", "name": "毕业生基本信息", "field_type": "step"},
            {"code": "bj001", "name": "毕业生姓名", "field_type": "text", "required": True, "parent": "step_grad_base"},
            {"code": "bj002", "name": "手机号", "field_type": "text", "required": True, "parent": "step_grad_base", "verification": "11位手机号"},
            {"code": "bj003", "name": "身份证号", "field_type": "text", "required": True, "parent": "step_grad_base", "verification": "18位身份证号"},
            {"code": "bj004", "name": "文凭（学历）", "field_type": "select", "required": True, "parent": "step_grad_base", "options": ["博士", "硕士", "本科", "大专", "中技及以上", "中技以下"]},
            {"code": "bj005", "name": "毕业院校", "field_type": "text", "required": True, "parent": "step_grad_base"},
            {"code": "bj006", "name": "毕业时间", "field_type": "date", "required": True, "parent": "step_grad_base"},
            {"code": "bj007", "name": "专业", "field_type": "text", "required": True, "parent": "step_grad_base"},

            {"code": "step_grad_reg", "name": "入职登记信息", "field_type": "step"},
            {"code": "zn001", "name": "身份证号", "field_type": "text", "required": True, "parent": "step_grad_reg"},
            {"code": "zn002", "name": "毕业生学籍编号", "field_type": "text", "required": False, "parent": "step_grad_reg"},
            {"code": "zn003", "name": "所属区/县", "field_type": "select", "required": True, "parent": "step_grad_reg", "options": ["北湖区", "苏仙区", "桂东县", "桂阳县", "嘉禾县", "宜章县", "安仁县", "临武县", "汝城县", "资兴市"]},
            {"code": "zn004", "name": "主城区/非主城区", "field_type": "select", "required": True, "parent": "step_grad_reg", "options": ["主城区", "非主城区"]},
            {"code": "zn005", "name": "健康状况", "field_type": "select", "required": True, "parent": "step_grad_reg", "options": ["健康", "残疾", "严重疾病", "失能"]},
            {"code": "zn006", "name": "残疾证等级", "field_type": "select", "required": False, "parent": "step_grad_reg", "options": ["一级", "二级", "三级", "四级"]},
            {"code": "zn007", "name": "监护人", "field_type": "text", "required": False, "parent": "step_grad_reg"},
            {"code": "zn008", "name": "监护人电话", "field_type": "text", "required": False, "parent": "step_grad_reg"},
            {"code": "zn009", "name": "就业地区", "field_type": "select", "required": True, "parent": "step_grad_reg", "options": ["郴州市区", "县市（含县级市）", "县域外（省内）", "省外"]},
            {"code": "zn010", "name": "专业类别", "field_type": "select", "required": True, "parent": "step_grad_reg", "options": ["人工智能与电子信息", "先进制造", "现代物流", "生物医药", "新材料", "新能源", "文旅康养", "现代农业", "现代服务业", "其他"]},
            {"code": "zn011", "name": "用人单位", "field_type": "text", "required": True, "parent": "step_grad_reg"},
            {"code": "zn012", "name": "电话", "field_type": "text", "required": True, "parent": "step_grad_reg"},
            {"code": "zn013", "name": "岗位", "field_type": "text", "required": True, "parent": "step_grad_reg"},
            {"code": "zn014", "name": "工作年限（月）", "field_type": "number", "required": False, "parent": "step_grad_reg"},
            {"code": "zn015", "name": "是否签劳动合同", "field_type": "boolean", "required": True, "parent": "step_grad_reg", "options": ["是", "否"]},
            {"code": "zn016", "name": "是否申请老年津贴", "field_type": "boolean", "required": False, "parent": "step_grad_reg", "options": ["是", "否"]},
        ],
    },
    {
        "name": "医保局-待遇认证与申请登记表",
        "category": "年度报告",
        "entity_type": "企业",
        "description": "覆盖生存认证、待遇申请、困境加上项、资产状况（不动产/机动车/证券/银行存款/商业保险/理财）、银行卡绑定等多类型信息项。",
        "linkage": [
            {"trigger_field": "is_anjing", "trigger_value": "1", "target_field": "asset_group", "action": "show"},
            {"trigger_field": "bind_status", "trigger_value": "未绑定", "target_field": "bank_card_no", "action": "show"},
        ],
        "fields": [
            {"code": "step_yb_base", "name": "基础信息", "field_type": "step"},
            {"code": "ybj_idcard", "name": "身份证号", "field_type": "text", "required": True, "parent": "step_yb_base"},
            {"code": "ybj_name", "name": "姓名", "field_type": "text", "required": True, "parent": "step_yb_base"},
            {"code": "ybj_type", "name": "认证类型", "field_type": "select", "required": True, "parent": "step_yb_base", "options": ["生存认证", "待遇申请", "复购认证", "其他人发起认证"]},
            {"code": "ybj_action", "name": "认证方式", "field_type": "select", "required": True, "parent": "step_yb_base", "options": ["人脸识别", "人工审核", "视频复核"]},

            {"code": "step_yb_apply", "name": "待遇申请", "field_type": "step"},
            {"code": "YD_1_2", "name": "待遇申请类型", "field_type": "select", "required": True, "parent": "step_yb_apply", "options": ["门诊", "住院", "大病/慢病", "生育/生育津贴", "其他"]},
            {"code": "YD_2_3", "name": "病情描述", "field_type": "text", "required": False, "parent": "step_yb_apply"},
            {"code": "YD_3_4", "name": "医院名称", "field_type": "text", "required": True, "parent": "step_yb_apply"},
            {"code": "YD_4_5", "name": "就诊日期", "field_type": "date", "required": True, "parent": "step_yb_apply"},

            {"code": "step_yb_anjing", "name": "困境加上（一户一档）", "field_type": "step"},
            {"code": "is_anjing", "name": "是否申请困境救助", "field_type": "boolean", "required": True, "parent": "step_yb_anjing", "options": ["是", "否"]},
            {"code": "BJC_1_6", "name": "困境类型", "field_type": "select", "required": False, "parent": "step_yb_anjing", "options": ["孤儿、事实无人抚养儿童", "困境重度残疾", "低可亲供养对象", "碳忧 userid 对象", "罕见病/重大疾病", "违法违规对象"]},
            {"code": "BJC_2_7", "name": "监护人姓名", "field_type": "text", "required": False, "parent": "step_yb_anjing"},
            {"code": "BJC_3_8", "name": "监护人电话", "field_type": "text", "required": False, "parent": "step_yb_anjing"},

            {"code": "step_yb_asset", "name": "资产状况", "field_type": "step"},
            {"code": "zscq_1_1", "name": "不动产数量（处）", "field_type": "number", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_1_2", "name": "不动产可变现价值（万元）", "field_type": "amount", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_2_1", "name": "机动车数量（辆）", "field_type": "number", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_2_2", "name": "机动车可变现价值（万元）", "field_type": "amount", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_3_1", "name": "证券/基金账户数量（个）", "field_type": "number", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_4_1", "name": "银行存款/现金（万元）", "field_type": "amount", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_5_1", "name": "商业保险品种（份）", "field_type": "number", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_5_2", "name": "商业保险年度缴纳金额（万元）", "field_type": "amount", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_6_1", "name": "金融理财/信托（份）", "field_type": "number", "required": False, "parent": "step_yb_asset"},
            {"code": "zscq_6_2", "name": "金融产品年度投入（万元）", "field_type": "amount", "required": False, "parent": "step_yb_asset"},

            {"code": "step_yb_bank", "name": "银行卡绑定", "field_type": "step"},
            {"code": "bind_status", "name": "绑定状态", "field_type": "select", "required": True, "parent": "step_yb_bank", "options": ["已绑定", "未绑定"]},
            {"code": "bank_card_no", "name": "银行卡号", "field_type": "text", "required": False, "parent": "step_yb_bank"},
            {"code": "bank_name", "name": "银行名称", "field_type": "text", "required": False, "parent": "step_yb_bank"},
        ],
    },
    {
        "name": "商务厅-专业技术人员等级认定表",
        "category": "年度报告",
        "entity_type": "企业",
        "description": "专业技术人员基本信息、取得证书情况、工作经历 + 中老年就业登记（姓名/身份证号/工作单位/联系电话）。",
        "linkage": [
            {"trigger_field": "sw_1_2", "trigger_value": "高级", "target_field": "sw_3_18", "action": "show"},
        ],
        "fields": [
            {"code": "step_sw_base", "name": "基本信息", "field_type": "step"},
            {"code": "sw_1_1", "name": "姓名", "field_type": "text", "required": True, "parent": "step_sw_base"},
            {"code": "sw_1_2", "name": "岗位层级", "field_type": "select", "required": True, "parent": "step_sw_base", "options": ["初级", "中级", "高级", "正高"]},
            {"code": "sw_1_3", "name": "编制类型", "field_type": "select", "required": True, "parent": "step_sw_base", "options": ["专业技术岗", "管理岗", "工勤岗", "其他"]},
            {"code": "sw_1_4", "name": "退休业务知识培训时间", "field_type": "date", "required": False, "parent": "step_sw_base"},

            {"code": "step_sw_work", "name": "工作经历", "field_type": "step"},
            {"code": "sw_2_5", "name": "取得证书时间", "field_type": "date", "required": False, "parent": "step_sw_work"},
            {"code": "sw_2_6", "name": "工作单位", "field_type": "text", "required": True, "parent": "step_sw_work"},
            {"code": "sw_2_7", "name": "本单位岗位", "field_type": "text", "required": False, "parent": "step_sw_work"},
            {"code": "sw_2_8", "name": "户籍地区", "field_type": "select", "required": False, "parent": "step_sw_work", "options": ["湖南省", "广东省", "湖北省", "江西省", "其他"]},
            {"code": "sw_2_9", "name": "出生日期", "field_type": "date", "required": False, "parent": "step_sw_work"},
            {"code": "sw_2_10", "name": "联系电话", "field_type": "text", "required": True, "parent": "step_sw_work", "verification": "11位手机号"},
            {"code": "sw_2_14", "name": "电子邮箱", "field_type": "text", "required": False, "parent": "step_sw_work"},
            {"code": "sw_2_16", "name": "联系地址", "field_type": "text", "required": False, "parent": "step_sw_work"},

            {"code": "step_sw_cert", "name": "取得证书情况", "field_type": "step"},
            {"code": "sw_3_18", "name": "证书编号", "field_type": "text", "required": False, "parent": "step_sw_cert"},
            {"code": "sw_3_19", "name": "颁发机构", "field_type": "text", "required": False, "parent": "step_sw_cert"},
            {"code": "sw_3_20", "name": "有效期", "field_type": "date", "required": False, "parent": "step_sw_cert"},
        ],
    },
    {
        "name": "省海关-进出口企业填报表",
        "category": "年度报告",
        "entity_type": "企业",
        "description": "依据长沙海关业务系统梳理的进口业绩、企业备案、海关信息项与进出口明细（按商品编号分组），支持电子化单据归档与上传。",
        "linkage": [
            {"trigger_field": "h_isbonded", "trigger_value": "1", "target_field": "h_海关编码", "action": "show"},
            {"trigger_field": "hg_1_1", "trigger_value": "0 正式报关", "target_field": "bj_11_24", "action": "show"},
        ],
        "fields": [
            {"code": "step_hg_qual", "name": "企业资质", "field_type": "step"},
            {"code": "hg_1_1", "name": "报关企业标识", "field_type": "select", "required": True, "parent": "step_hg_qual", "options": ["0 正式报关", "1 报关代理"]},
            {"code": "hg_1_2", "name": "是否进口贴息", "field_type": "select", "required": True, "parent": "step_hg_qual", "options": [{"label": "否", "value": "0"}, {"label": "是", "value": "1"}]},
            {"code": "hg_1_3", "name": "海关备案", "field_type": "select", "required": True, "parent": "step_hg_qual", "options": ["0 无", "1 有"]},
            {"code": "hg_1_4", "name": "岗位状态", "field_type": "select", "required": True, "parent": "step_hg_qual", "options": ["在岗", "离岗"]},

            {"code": "step_hg_head", "name": "总部信息", "field_type": "step"},
            {"code": "hg_2_5", "name": "信用代码", "field_type": "text", "required": True, "parent": "step_hg_head"},
            {"code": "hg_4_5", "name": "备案企业A公司名", "field_type": "text", "required": False, "parent": "step_hg_head"},
            {"code": "hg_4_6", "name": "备案企业B公司名", "field_type": "text", "required": False, "parent": "step_hg_head"},
            {"code": "hg_4_7", "name": "备案企业A海关代码", "field_type": "text", "required": False, "parent": "step_hg_head"},
            {"code": "hg_4_8", "name": "备案企业B海关代码", "field_type": "text", "required": False, "parent": "step_hg_head"},
            {"code": "hg_4_9", "name": "主管海关", "field_type": "select", "required": False, "parent": "step_hg_head", "options": ["长沙海关", "岳阳海关", "常德海关", "衡阳海关"]},

            {"code": "step_hg_kpi", "name": "年度业绩", "field_type": "step"},
            {"code": "hj_3_16", "name": "南山区销售额（万元）", "field_type": "amount", "required": False, "parent": "step_hg_kpi"},
            {"code": "hj_3_17", "name": "湖南省销售额（万元）", "field_type": "amount", "required": False, "parent": "step_hg_kpi"},
            {"code": "hj_3_18", "name": "北美地区销售额（万元）", "field_type": "amount", "required": False, "parent": "step_hg_kpi"},
            {"code": "bj_10_23", "name": "重大促销活动", "field_type": "text", "required": False, "parent": "step_hg_kpi"},
            {"code": "bj_11_24", "name": "企业销售因素", "field_type": "text", "required": False, "parent": "step_hg_kpi"},

            {"code": "step_hg_detail", "name": "进出口明细（按商品编号分组）", "field_type": "step"},
            {"code": "h_海关编码", "name": "海关编码", "field_type": "text", "required": True, "parent": "step_hg_detail"},
            {"code": "h_risk", "name": "风险度", "field_type": "select", "required": True, "parent": "step_hg_detail", "options": ["低", "中", "高"]},
            {"code": "h_isbonded", "name": "是否保税", "field_type": "boolean", "required": False, "parent": "step_hg_detail", "options": ["是", "否"]},
            {"code": "h_申报商品编号", "name": "申报商品编号", "field_type": "text", "required": True, "parent": "step_hg_detail"},
            {"code": "h_商品名称", "name": "商品名称", "field_type": "text", "required": True, "parent": "step_hg_detail"},
            {"code": "h_申报计量单位", "name": "申报计量单位", "field_type": "select", "required": True, "parent": "step_hg_detail", "options": ["台", "件", "千克", "升", "套", "卷", "米", "个"]},
            {"code": "h_申报数量", "name": "申报数量", "field_type": "number", "required": True, "parent": "step_hg_detail"},
            {"code": "h_国别", "name": "国别", "field_type": "select", "required": True, "parent": "step_hg_detail", "options": ["中国大陆", "美国", "日本", "欧盟", "韩国", "其他"]},
            {"code": "hj_7_24", "name": "境内目的地", "field_type": "select", "required": True, "parent": "step_hg_detail", "options": ["湖南省", "广东省", "湖南省外", "其他"]},
            {"code": "hg_8_25", "name": "品种数", "field_type": "number", "required": False, "parent": "step_hg_detail"},
        ],
    },
]


def _upsert_form_item_raw(db, data):
    """直接 SQL upsert form_items，返回 id。"""
    from datetime import datetime as _dt
    now = _dt.now().isoformat()
    options_json = json.dumps(data.get('options', []) or [], ensure_ascii=False)
    # 兼容旧库：form_items.code 未必有唯一约束，不能用 ON CONFLICT(code)
    row = db.execute("SELECT id FROM form_items WHERE code = ? ORDER BY id LIMIT 1", (data['code'],)).fetchone()
    if row:
        db.execute(
            "UPDATE form_items SET name=?, field_type=?, required=?, placeholder=?, "
            "default_value=?, options_json=?, category=?, verification=?, updated_at=? WHERE id=?",
            (
                data['name'], data.get('field_type', 'text'),
                1 if data.get('required') else 0,
                data.get('placeholder', ''), data.get('default_value', ''),
                options_json, data.get('category', '基础信息'),
                data.get('verification', ''), now, row['id'],
            ),
        )
        return row['id']
    cur = db.execute(
        """
        INSERT INTO form_items (name, code, field_type, required, placeholder, default_value,
                                options_json, category, verification, description, is_active, sort_order,
                                created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)
        """,
        (
            data['name'], data['code'], data.get('field_type', 'text'),
            1 if data.get('required') else 0,
            data.get('placeholder', ''), data.get('default_value', ''),
            options_json, data.get('category', '基础信息'),
            data.get('verification', ''), data.get('description', ''),
            now, now,
        ),
    )
    return cur.lastrowid


def _upsert_dept_forms(db):
    """从 DEPT_FORMS 生成 5 个填报表单：信息项入库 → 模板入库 → 生成布局 → 发布 v1.0。"""
    from services.form_service import generate_layout_from_items

    now = datetime.now().isoformat()
    for spec in DEPT_FORMS:
        # 0. 仅首启空库时全量入库。后续启动仅少量：发布 current_version='v1.0'，
        #    不再 upsert form_items / form_template_versions，避免重复起冒泡。
        already_seed_items = db.execute(
            "SELECT COUNT(*) AS c FROM form_items WHERE category = ?", (spec['category'],)
        ).fetchone()['c']
        if already_seed_items > 0:
            db.execute(
                "UPDATE form_templates SET is_published = 1, current_version = 'v1.0', updated_at = ? WHERE id = (SELECT id FROM form_templates WHERE name = ?)",
                (now, spec['name']),
            )
            db.execute(
                "UPDATE form_template_versions SET is_published = 0 WHERE template_id = (SELECT id FROM form_templates WHERE name = ?)",
                (spec['name'],),
            )
            db.execute(
                "UPDATE form_template_versions SET is_published = 1 "
                "WHERE template_id = (SELECT id FROM form_templates WHERE name = ?) AND version = 'v1.0'",
                (spec['name'],),
            )
            print(f"[seed] 填报表单元数据已存在, 仅刷新已发布标志: {spec['name']}")
            continue

        # 1. 信息项入库（upsert 避免重复）
        item_id_by_code = {}
        for f in spec['fields']:
            item_id_by_code[f['code']] = _upsert_form_item_raw(db, {
                'name': f['name'],
                'code': f['code'],
                'field_type': f.get('field_type', 'text'),
                'required': f.get('required'),
                'placeholder': f.get('placeholder', ''),
                'default_value': f.get('default_value', ''),
                'options': f.get('options', []),
                'verification': f.get('verification', ''),
                'category': spec['category'],
            })

        # 2. 模板入库（存在则更新，不存在则新建）
        existing = db.execute(
            "SELECT id FROM form_templates WHERE name = ?", (spec['name'],)
        ).fetchone()
        if existing:
            tpl_id = existing['id']
            db.execute("UPDATE form_templates SET description = ?, entity_type = '企业', is_published = 1 WHERE id = ?",
                       (spec['description'], tpl_id))
        else:
            cur = db.execute(
                "INSERT INTO form_templates (name, category, entity_type, description, is_published, current_version, created_at, updated_at) "
                "VALUES (?, ?, '企业', ?, 1, 'v1.0', ?, ?)",
                (spec['name'], spec['category'], spec['description'], now, now)
            )
            tpl_id = cur.lastrowid

        # 3. 字段快照（step + 子字段，parent_id 指向 step 的 item id）
        fields_snapshot = []
        for f in spec['fields']:
            parent_code = f.get('parent') or ''
            parent_item_id = item_id_by_code.get(parent_code)
            snapshot = dict(f)
            snapshot.pop('parent', None)
            snapshot['id'] = item_id_by_code[f['code']]
            snapshot['parent_id'] = parent_item_id
            fields_snapshot.append(snapshot)

        # 4. 生成布局
        html = generate_layout_from_items(fields_snapshot, title=spec['name'], linkage=spec.get('linkage', []))

        # 5. 入库版 v1.0：存在则更新，不存在则新建
        ver_row = db.execute(
            "SELECT id FROM form_template_versions WHERE template_id = ? AND version = 'v1.0'", (tpl_id,)
        ).fetchone()
        fields_json = json.dumps(fields_snapshot, ensure_ascii=False)
        layout_json = json.dumps({'html': html}, ensure_ascii=False)
        linkage_json = json.dumps(spec.get('linkage', []), ensure_ascii=False)
        if ver_row:
            db.execute(
                "UPDATE form_template_versions SET fields_json = ?, layout_json = ?, linkage_json = ? WHERE id = ?",
                (fields_json, layout_json, linkage_json, ver_row['id'])
            )
        else:
            db.execute(
                "INSERT INTO form_template_versions (template_id, version, fields_json, layout_json, linkage_json, is_published, created_at) "
                "VALUES (?, 'v1.0', ?, ?, ?, 1, ?)",
                (tpl_id, fields_json, layout_json, linkage_json, now)
            )

        # 6. 发布：先把该模板其他版本 is_published=0，再设置 v1.0 is_published=1，更新模板 current_version
        db.execute("UPDATE form_template_versions SET is_published = 0 WHERE template_id = ?", (tpl_id,))
        db.execute("UPDATE form_template_versions SET is_published = 1 WHERE template_id = ? AND version = 'v1.0'", (tpl_id,))
        db.execute("UPDATE form_templates SET current_version = 'v1.0', is_published = 1, updated_at = ? WHERE id = ?",
                   (now, tpl_id))
        print(f"[seed] 填报表单元数据: {spec['name']} (tpl_id={tpl_id}, fields={len(fields_snapshot)})")


def _clean_legacy_form_items(db):
    """一次性清理：旧代码 generate_layout_from_items 在无空库时生成过含 '年度报告'
    category 的 153 条重复信息项，加上之前多次 upsert 残留的 7 组重名项。

    规则：
    - 删除 category='年度报告' 中不属于 DEPT_FORMS code 集合 / 不属于
      SAMPLE_DEPT-form 引用的 code 的「孤儿」记录
    - 删除 sample_code 集合外的 'other' category 项中：name 与
      DEPT_FORMS code 名称重复的「遗留旧记录」（按归一化 name + field_type 匹配，
      保留 sort_order 最小一条）"""
    # 1. 收集合法 code 集合（DEPT_FORMS 全量 + SAMPLE_FORM_ITEMS 全量）
    legal_codes = set()
    for spec in DEPT_FORMS:
        for f in spec['fields']:
            legal_codes.add(f['code'])
    for it in SAMPLE_FORM_ITEMS:
        legal_codes.add(it['code'])

    # 2. 删除 category='年度报告' 中 code 不在合法集合的记录
    ph = ','.join(['?'] * len(legal_codes))
    rows = db.execute(
        f"SELECT id, code FROM form_items WHERE category = '年度报告' AND code NOT IN ({ph})",
        list(legal_codes),
    ).fetchall()
    for r in rows:
        db.execute("DELETE FROM form_items WHERE id = ?", (r['id'],))
    orphan_count = len(rows)

    # 3. 删除 7 组重名中保留 sort_order 最小的一条
    #    按 name+field_type 归一化分组，仅保留 sort_order 最小一条
    from seed_demo_entities import MARKET_CATEGORY
    seen = {}
    for r in db.execute("SELECT id, name, field_type, category, sort_order FROM form_items ORDER BY id").fetchall():
        # 市监年报一件事表单字段按英文编码区分，同名不同义，不参与按名称去重
        if r['category'] == MARKET_CATEGORY:
            continue
        key = (r['name'].strip(), r['field_type'])
        if key not in seen:
            seen[key] = r
        else:
            keep = seen[key]
            # 如果当前 sort_order 更小则换保留项
            if r['sort_order'] < keep['sort_order']:
                db.execute("DELETE FROM form_items WHERE id = ?", (keep['id'],))
                seen[key] = r
            else:
                db.execute("DELETE FROM form_items WHERE id = ?", (r['id'],))
    db.commit()
    return orphan_count


def seed_data():
    """Seed initial demo data. Called on app startup if DB is empty."""
    init_db()
    conn = get_connection()

    # Check if data already seeded (admin user already created by ensure_default_admin)
    from services.auth import hash_password, generate_api_key
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    with write_lock():
        with conn:
            # No need to create admin here, it's done in ensure_default_admin
            models = conn.execute("SELECT COUNT(*) AS cnt FROM llm_models").fetchone()['cnt']
            if models == 0:
                # Create LLM models
                conn.execute("DELETE FROM llm_models")
                for m in SAMPLE_LLM_MODELS:
                    params_json = json.dumps(m['params'], ensure_ascii=False)
                    conn.execute(
                        "INSERT INTO llm_models "
                        "(name, display_name, model_type, version, provider, model_id, base_url, api_key, "
                        " params_json, description, support_image, enable_deep_thinking, connection_status, is_default, "
                        " is_active, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1, ?, ?)",
                        (m['name'], m.get('display_name', m['name']), m.get('model_type', 'text'),
                         m['version'], m['provider'], m['model_id'],
                         m['base_url'], m['api_key'], params_json, m['description'],
                         m.get('support_image', 0), m.get('enable_deep_thinking', 0),
                         m.get('is_default', 0), now, now)
                    )
                # Get created IDs
                model_ids = [r['id'] for r in conn.execute("SELECT id FROM llm_models ORDER BY id").fetchall()]

                # Create agents
                agent_ids = []
                for a in SAMPLE_AGENTS:
                    cur = conn.execute(
                        "INSERT INTO agents (name, model_id, system_prompt, description, tools_json, config_json, status, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)",
                        (a['name'], model_ids[a['model_id'] - 1] if a['model_id'] <= len(model_ids) else model_ids[0],
                         a['system_prompt'], a['description'],
                         json.dumps(a['tools'], ensure_ascii=False),
                         json.dumps(a['config'], ensure_ascii=False),
                         now, now)
                    )
                    agent_ids.append(cur.lastrowid)

                # Create bots
                for b in SAMPLE_BOTS:
                    raw_agent = b.get('agent_id', 'default')
                    if isinstance(raw_agent, int):
                        agent_id = agent_ids[raw_agent - 1] if 0 < raw_agent <= len(agent_ids) else agent_ids[0]
                    else:
                        agent_id = str(raw_agent or 'default')
                    model_id = model_ids[b['model_id'] - 1] if b['model_id'] <= len(model_ids) else model_ids[0]
                    conn.execute(
                        "INSERT INTO bots (name, agent_id, model_id, config_json, greeting, is_published, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                        (b['name'], agent_id, model_id,
                         json.dumps(b['config'], ensure_ascii=False),
                         b['greeting'], now, now)
                    )

                # 表单关联信息项：仅首启空库时插入（否则代码会自行
                # _make_legacy_form_items 生成只读结构，跳过可避免重复提高性能）
                form_items_count = conn.execute("SELECT COUNT(*) AS c FROM form_items").fetchone()['c']
                form_templates_count = conn.execute("SELECT COUNT(*) AS c FROM form_templates").fetchone()['c']
                if form_items_count == 0 and form_templates_count == 0:
                    for item in SAMPLE_FORM_ITEMS:
                        options = json.dumps(item.get('options', []), ensure_ascii=False) if 'options' in item else '[]'
                        conn.execute(
                            "INSERT INTO form_items (name, code, field_type, required, placeholder, options_json, "
                            "category, verification, description, is_active, sort_order, created_at, updated_at) "
                            "VALUES (?, ?, ?, 1, '', ?, ?, ?, ?, 1, ?, ?, ?)",
                            (item['name'], item['code'], item['field_type'],
                             options, item['category'], item.get('verification', ''),
                             item.get('description', ''), item.get('sort_order', 0), now, now)
                        )

                # Create form templates
                for t in SAMPLE_FORM_TEMPLATES:
                    cur = conn.execute(
                        "INSERT INTO form_templates (name, category, entity_type, description, is_published, current_version, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, 1, ?, ?, ?)",
                        (t['name'], t['category'], t['entity_type'], t['description'],
                         t['current_version'], now, now)
                    )
                    template_id = cur.lastrowid
                    layout = t.get('layout') or {}
                    # 旧数据未生成渲染 HTML 时，按 version 的 fields 自动生成
                    if not layout.get('html'):
                        layout['html'] = form_service.generate_layout_from_items(
                            t['fields'], t['name'], t.get('linkage', []))
                    conn.execute(
                        "INSERT INTO form_template_versions (template_id, version, fields_json, layout_json, linkage_json, is_published, created_at) "
                        "VALUES (?, ?, ?, ?, ?, 1, ?)",
                        (template_id, 'v1.0',
                         json.dumps(t['fields'], ensure_ascii=False),
                         json.dumps(layout, ensure_ascii=False),
                         json.dumps(t.get('linkage', []), ensure_ascii=False), now)
                    )

                # Create KB documents
                for doc in SAMPLE_KB_DOCS:
                    conn.execute(
                        "INSERT INTO kb_documents (name, file_path, file_type, category, content_preview, created_at) "
                        "VALUES (?, '', ?, ?, ?, ?)",
                        (doc['name'], doc['file_type'], doc['category'],
                         doc['content_preview'], now)
                    )

    # 企业数据填报一件事：5 部门填报表单入库并发布 v1.0（每次都执行，幂等设计避免重复）
    _upsert_dept_forms(conn)

    # 兜底补偿：确保 sample 数据 is_published=1，避免 SQLite 锁竞态导致前端列表为空
    # 注意：llm_models 表无 is_published 列，跳过
    with write_lock():
        with conn:
            try:
                bcols = {r[1] for r in conn.execute("PRAGMA table_info(bots)").fetchall()}
                if 'is_published' in bcols:
                    conn.execute("UPDATE bots SET is_published = 1")
            except Exception as e:
                print(f"[seed] bots is_published 补偿失败: {e}")
            try:
                tcols = {r[1] for r in conn.execute("PRAGMA table_info(form_templates)").fetchall()}
                if 'is_published' in tcols:
                    conn.execute("UPDATE form_templates SET is_published = 1")
            except Exception as e:
                print(f"[seed] form_templates is_published 补偿失败: {e}")
            try:
                vcols = {r[1] for r in conn.execute("PRAGMA table_info(form_template_versions)").fetchall()}
                if 'is_published' in vcols:
                    conn.execute("UPDATE form_template_versions SET is_published = 1")
            except Exception as e:
                print(f"[seed] form_template_versions is_published 补偿失败: {e}")

    # 企业用户账号 + 历史填报信息项数据（mock，幂等：按 username 判重，按 template_id+record 判重）
    _upsert_corp_users_and_records(conn)

    # 对外示例数据：8 类经营主体账号 + 市监年报表单（含 201 信息项）入库
    try:
        from seed_demo_entities import seed_demo_entities
        seed_demo_entities(conn)
    except Exception as e:
        import traceback
        print(f"[seed] 演示实体入库失败: {e}")
        traceback.print_exc()

    # 一次性清理历史重复信息项（幂等：每次启动都跑，但只对重复名/孤儿记录动手）
    try:
        removed = _clean_legacy_form_items(conn)
        if removed:
            print(f"[seed] 清理遗留重复/孤儿 form_items: {removed} 条")
    except Exception as e:
        print(f"[seed] form_items 清理失败（忽略，继续启动）: {e}")

    print("[INIT] Demo data seeded successfully.")


# ==================== 企业 + 个人用户 + 历史填报记录 mock ====================
# 模拟 4 家企业账号 + 2 个个人账号的登录账号，便于"账号类型 + 字段扩展"演示
# 密码在文档中已泄露，仅为 mock 数据，请勿用于生产
CORP_USERS = [
    {
        'username': 'chenzhou_xinsheng',
        'display_name': '郴州鑫盛电子（张三）',
        'email': 'zhangsan@xinsheng.com',
        'phone': '13873520001',
        'role': 'user',
        'password': 'xinsheng123',
        'user_type': 'enterprise',
        'unified_credit_code': '91431000MA4L1ABC2K',
        'legal_person': '张三',
        'registered_capital': '500.00 万元',
        'company_type': '有限责任公司',
        'business_scope': '电子产品制造；电子元器件销售；技术服务与进出口',
        'established_date': '2018-06-12',
        'business_phone': '0735-2888888',
        'business_address': '湖南省郴州市北湖区解放路 188 号',
    },
    {
        'username': 'chenzhou_yongyuan',
        'display_name': '湖南永源食品（李四）',
        'email': 'lisi@yongyuan.com',
        'phone': '13873520002',
        'role': 'user',
        'password': 'yongyuan123',
        'user_type': 'enterprise',
        'unified_credit_code': '91431315MA4L29AB7F',
        'legal_person': '李四',
        'registered_capital': '200.00 万元',
        'company_type': '个人独资企业',
        'business_scope': '食品生产；预包装食品销售',
        'established_date': '2019-03-21',
        'business_phone': '0735-6265123',
        'business_address': '湖南省资兴市康王大道 36 号',
    },
    {
        'username': 'chenzhou_jiashi',
        'display_name': '郴州家和餐饮店（王五）',
        'email': 'wangwu@jiashi.com',
        'phone': '13873520003',
        'role': 'user',
        'password': 'jiashi123',
        'user_type': 'enterprise',
        'unified_credit_code': '92431002MA4L7C9D2K',
        'legal_person': '王五',
        'registered_capital': '30.00 万元',
        'company_type': '个体工商户',
        'business_scope': '热食类食品制售；预包装食品销售',
        'established_date': '2021-10-08',
        'business_phone': '13873520003',
        'business_address': '湖南省郴州市苏仙区人民路 36 号',
    },
    {
        'username': 'chenzhou_qiangci',
        'display_name': '郴州强磁磁材（赵六）',
        'email': 'zhaoliu@qiangci.com',
        'phone': '13873520004',
        'role': 'user',
        'password': 'qiangci123',
        'user_type': 'enterprise',
        'unified_credit_code': '91431002MA4L9D1E3F',
        'legal_person': '赵六',
        'registered_capital': '1200.00 万元',
        'company_type': '有限责任公司',
        'business_scope': '磁性材料研发、生产与销售；电子设备制造',
        'established_date': '2015-11-08',
        'business_phone': '0735-2299666',
        'business_address': '湖南省郴州市苏仙区郴州高新区月湖路 9 号',
    },
    {
        # 湖南省市场监督管理局（监管单位，演示使用）
        'username': 'hdysjxkzj',
        'display_name': '湖南省市场监督管理局（王局）',
        'email': 'zhaoliu@amr.hunan.gov.cn',
        'phone': '13974150001',
        'role': 'user',
        'password': 'hdysjxkzj123',
        'user_type': 'enterprise',
        'unified_credit_code': '114300000062294531',
        'legal_person': '王局',
        'registered_capital': '—（机关）',
        'company_type': '其他',
        'business_scope': '市场监督管理、登记注册、信用监管、年报监管',
        'established_date': '2018-12-28',
        'business_phone': '0731-84395000',
        'business_address': '湖南省长沙市岳麓区劳动西路 400 号',
    },
]

# 个人账号：2 个 mock，便于演示"个人账号" 字段集
PERSONAL_USERS = [
    {
        'username': 'li_ming',
        'display_name': '李明',
        'email': 'liming@163.com',
        'phone': '13873550009',
        'role': 'user',
        'password': 'liming123',
        'user_type': 'personal',
        'gender': '男',
        'company_name': '郴州强磁磁材有限公司',
        'address': '湖南省郴州市苏仙区香雪路 1215 号',
        'id_card_no': '431002199506101234',
        'occupation': '软件工程师',
    },
    {
        'username': 'chen_xiaoyu',
        'display_name': '陈小雨',
        'email': 'chenxy@qq.com',
        'phone': '13873550010',
        'role': 'user',
        'password': 'chenxy123',
        'user_type': 'personal',
        'gender': '女',
        'company_name': '湖南工业大学（在校生）',
        'address': '湖南省郴州市北湖区青年大道 2 号',
        'id_card_no': '431002200010101234',
        'occupation': '应届毕业生',
    },
]

# 与模板模板"市监部门-年报（年报+清算+备案）"对应的基础信息预填数据
# 字段 code 与 form_items 表中保存的 code 一致
CORP_HISTORICAL_RECORDS = [
    {
        'username': 'chenzhou_xinsheng',
        'template_match': '市监部门-年报（年报+清算+备案）',
        'status': 'submitted',
        'progress': 100,
        'data': {
            'step_1': '基础信息',
            '公司名称': '郴州鑫盛电子有限公司',
            '统一社会信用代码': '91431000MA4L1ABC2K',
            '法定代表人': '张三',
            '注册资本': '500.00万',
            '成立日期': '2018-06-12',
            '营业期限': '长期',
            '注册地址': '湖南省郴州市北湖区解放路 188 号',
            '经营范围': '电子产品制造；电子元器件销售；技术服务',
            '联系电话': '0735-2888888',
            'step_2': '信用状况',
            '是否列入经营异常': '答复：否',
            '是否列入严重违法': '答复：否',
            '有无行政处罚': '答复：否',
            '是否具有股权冻结': '答复：否',
            'step_3': '经营状况',
            '主营业务': '电子产品制造与出口',
            '从业人数': '38人',
            '社保参保人数': '38',
            'step_4': '财务信息',
            '资产总额': '1250.30万',
            '负债总额': '380.60万',
            '净资产': '869.70万',
            '营业总收入': '800.00万',
            '净利润': '45.20万',
            'step_5': '许可信息',
            '是否取得许可': '答复：是',
            '许可证编号': 'JX2024188321',
            '许可颁发机构': '郴州市市场监督管理局',
            '许可有效期': '2026-06-30',
            '许可经营范围': '电子产品制造与销售',
            'step_6': '归档提交',
            '提交声明': '确认已阅读《企业年报公示声明》',
            '法定代表人签字': '张三',
            '提交日期': '2026-01-25',
        },
    },
    {
        'username': 'chenzhou_yongyuan',
        'template_match': '市监部门-年报（年报+清算+备案）',
        'status': 'submitted',
        'progress': 100,
        'data': {
            'step_1': '基础信息',
            '公司名称': '湖南永源食品有限分厂',
            '统一社会信用代码': '91431315MA4L29AB7F',
            '法定代表人': '李四',
            '注册资本': '200.00万',
            '成立日期': '2019-03-21',
            '营业期限': '20 年',
            '注册地址': '湖南省资兴市康王大道 36 号',
            '经营范围': '食品生产；预包装食品销售',
            '联系电话': '0735-6265123',
            '主营业务': '饮用水与休闲食品',
            '从业人数': '22人',
            '社保参保人数': '22',
            '资产总额': '420.00万',
            '负债总额': '180.50万',
            '净资产': '239.50万',
            '营业总收入': '320.00万',
            '净利润': '18.40万',
        },
    },
    {
        'username': 'chenzhou_jiashi',
        'template_match': '市监部门-年报（年报+清算+备案）',
        'status': 'draft',
        'progress': 60,
        'data': {
            'step_1': '基础信息',
            '公司名称': '郴州市家和餐饮店',
            '统一社会信用代码': '92431002MA4L7C9D2K',
            '法定代表人': '王五',
            '成立日期': '2021-10-08',
            '注册地址': '湖南省郴州市苏仙区 dto73 dto74 36 号',
            '经营范围': '热食类食品制售；预包装食品销售',
            '联系电话': '13873520003',
            '主营业务': '餐饮堂食与外卖',
        },
    },
    {
        'username': 'chenzhou_qiangci',
        'template_match': '人社厅-毕业生就业与入职登记表',
        'status': 'draft',
        'progress': 80,
        'data': {
            'step_1': '毕业生基本信息',
            '姓名': '陈小明',
            '身份证号': '431002200010101234',
            '毕业院校': '湖南工业大学',
            '专业': '电子信息工程',
            '毕业时间': '2024-06-30',
            '联系电话': '13873550001',
            'step_2': '入职登记信息',
            '入职企业': '郴州强磁磁材有限公司',
            '统一社会信用代码': '91431002MA4L9D1E3F',
            '入职岗位': '电子工程师',
            '入职时间': '2024-07-15',
            '合同期限': '3 年',
        },
    },
]


def _upsert_corp_users_and_records(db) -> None:
    """Seed corporate + personal users, upsert their extending fields,
    and historical filling records (idempotent)."""
    import secrets as _s
    from services.auth import hash_password

    if db is None:
        return
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    def _ensure_user(u: dict) -> int:
        """按 username 创建或复用 user，并把扩展字段补齐。"""
        row = db.execute("SELECT id, api_key FROM users WHERE username = ?",
                         (u['username'],)).fetchone()
        if row:
            user_id = row['id']
            # 补齐扩展字段：只补空字段，不覆盖已有
            profile_fields = [
                'user_type', 'gender', 'company_name', 'address', 'id_card_no',
                'occupation', 'unified_credit_code', 'legal_person',
                'registered_capital', 'company_type', 'business_scope',
                'established_date', 'business_phone', 'business_address',
            ]
            updates, vals = [], []
            for f in profile_fields:
                if f in u:
                    updates.append(f"{f} = COALESCE(NULLIF({f}, ''), ?)")
                    vals.append(str(u[f]))
            if updates:
                vals.append(user_id)
                db.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", vals)
            # 保持显示名同步（新格式显示了"企业(法人)"）
            db.execute(
                "UPDATE users SET display_name = ?, email = ?, phone = ?, updated_at = ? WHERE id = ?",
                (u['display_name'], u['email'], u['phone'], now, user_id)
            )
            return user_id

        api_key = _s.token_urlsafe(32)
        with write_lock():
            with db:
                cur = db.execute(
                    "INSERT INTO users (username, display_name, role, password_hash, email, phone, "
                    " api_key, status, user_type, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)",
                    (u['username'], u['display_name'], u['role'], hash_password(u['password']),
                     u['email'], u['phone'], api_key,
                     u.get('user_type', 'enterprise'), now, now)
                )
                new_id = cur.lastrowid
                db.execute(
                    "INSERT INTO api_keys (user_id, key_name, api_key, created_at) VALUES (?, 'initial', ?, ?)",
                    (new_id, api_key, now)
                )
                # 写企业/个人扩展字段
                profile_fields = [
                    'gender', 'company_name', 'address', 'id_card_no', 'occupation',
                    'unified_credit_code', 'legal_person', 'registered_capital',
                    'company_type', 'business_scope', 'established_date',
                    'business_phone', 'business_address',
                ]
                updates, vals = [], []
                for f in profile_fields:
                    if f in u:
                        updates.append(f"{f} = ?")
                        vals.append(str(u[f]))
                if updates:
                    vals.append(new_id)
                    db.execute(
                        f"UPDATE users SET {', '.join(updates)} WHERE id = ?",
                        vals
                    )
        print(f"[seed] 用户: {u['username']} (id={new_id}, type={u.get('user_type', 'enterprise')})")
        return new_id

    user_ids = {}
    for u in CORP_USERS:
        user_ids[u['username']] = _ensure_user(u)
    for u in PERSONAL_USERS:
        user_ids[u['username']] = _ensure_user(u)

    tpl_by_name = {}
    for t in db.execute("SELECT id, name FROM form_templates").fetchall():
        tpl_by_name[t['name']] = t['id']

    # 每个 username 已有记录数
    seen = {}
    for rec in CORP_HISTORICAL_RECORDS:
        uname = rec['username']
        tpl_name = rec['template_match']
        tpl_id = tpl_by_name.get(tpl_name)
        if not tpl_id:
            print(f"[seed] 历史填报跳过: 未找到模板 {tpl_name}")
            continue
        if not user_ids.get(uname):
            continue
        uid = user_ids[uname]
        cnt = db.execute(
            "SELECT COUNT(*) AS c FROM form_records WHERE user_id = ? AND template_id = ?",
            (uid, tpl_id)
        ).fetchone()['c']
        if cnt >= 1:
            continue
        data_json = json.dumps(rec['data'], ensure_ascii=False)
        with write_lock():
            with db:
                db.execute(
                    "INSERT INTO form_records (user_id, template_id, data_json, status, progress, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (uid, tpl_id, data_json, rec['status'], rec['progress'], now, now)
                )
        print(f"[seed] 历史填报: {uname} × {tpl_name} ({len(rec['data'])} 项)")


if __name__ == "__main__":
    seed_data()
