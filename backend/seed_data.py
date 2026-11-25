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
    {
        "name": "监管分析助手",
        "model_id": 3,
        "system_prompt": "你是郴州市市场监管部门的智能分析助手，负责协助监管人员进行分级分类监管分析和报告生成。",
        "description": "用于监管场景的AI分析助手",
        "tools": ["data_query", "report_generate"],
        "config": {}
    },
]

SAMPLE_BOTS = [
    {
        "name": "智能填报助手",
        "agent_id": 1,
        "model_id": 1,
        "config": {"welcome_message": "欢迎使用智能填报助手，我可以帮你解答年报填报问题并自动填充表单。", "max_history": 50},
        "greeting": "你好！我是智能填报助手，请告诉我你想询问哪个字段的问题，或上传营业执照图片进行智能填报。点击右侧面板左右可以选择不同的表单模板。"
    },
    {
        "name": "年报问答专家",
        "agent_id": 2,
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

SAMPLE_SUPERVISION_TASKS = [
    {
        "name": "郴州市示例餐饮管理有限公司 - 未按时年报",
        "entity_type": "私营企业",
        "level": "high",
        "category": "分级分类",
        "status": "discovered",
        "assignee": "",
        "deadline": "2025-07-15",
        "description": "该企业2025年度年报已逾期15天未填报，系统自动升级为高风险处理。",
        "risk_score": 85.0
    },
    {
        "name": "郴州市北湖区某餐饮店 - 经营场所异常",
        "entity_type": "个体工商户",
        "level": "medium",
        "category": "双随机",
        "status": "assigned",
        "assignee": "李组长（北湖区市监所）",
        "deadline": "2025-08-01",
        "description": "双随机检查发现经营场所与注册地址不符。",
        "risk_score": 65.0
    },
    {
        "name": "郴州某某商贸有限责任公司 - 资本异常",
        "entity_type": "私营企业",
        "level": "high",
        "category": "分级分类",
        "status": "pending",
        "assignee": "",
        "deadline": "2025-08-10",
        "description": "注册资本1000万元，但年报申报营业收入为0，疑似注册资本虚高。",
        "risk_score": 80.0
    },
    {
        "name": "郴州市某建筑科技有限公司 - 年度核查",
        "entity_type": "私营企业",
        "level": "low",
        "category": "定期核查",
        "status": "processing",
        "assignee": "王主任（郴州局）",
        "deadline": "2025-09-01",
        "description": "年度例行核查任务，预计7月份启动。",
        "risk_score": 30.0
    },
    {
        "name": "郴州市某农业合作社 - 信用修复跟踪",
        "entity_type": "农民专业合作社",
        "level": "low",
        "category": "信用跟踪",
        "status": "completed",
        "assignee": "张科长（信用科）",
        "deadline": "2025-05-20",
        "description": "该企业于2024年被列入经营异常名录，目前信用修复申请已通过，进行跟踪观察。",
        "risk_score": 20.0
    },
    {
        "name": "苏仙区某电子科技公司 - 社保人数异常",
        "entity_type": "私营企业",
        "level": "medium",
        "category": "分级分类",
        "status": "assigned",
        "assignee": "赵科员（苏仙区市监所）",
        "deadline": "2025-07-31",
        "description": "年报申报从业人数200人，但社保参保人数仅12人，差异较大需核查。",
        "risk_score": 60.0
    },
]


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
                    agent_id = agent_ids[b['agent_id'] - 1] if b['agent_id'] <= len(agent_ids) else agent_ids[0]
                    model_id = model_ids[b['model_id'] - 1] if b['model_id'] <= len(model_ids) else model_ids[0]
                    conn.execute(
                        "INSERT INTO bots (name, agent_id, model_id, config_json, greeting, is_published, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                        (b['name'], agent_id, model_id,
                         json.dumps(b['config'], ensure_ascii=False),
                         b['greeting'], now, now)
                    )

                # Create form items
                for item in SAMPLE_FORM_ITEMS:
                    options = json.dumps(item.get('options', []), ensure_ascii=False) if 'options' in item else '[]'
                    conn.execute(
                        "INSERT INTO form_items (name, code, field_type, required, placeholder, options_json, category, verification, description, is_active, sort_order, created_at, updated_at) "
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

                # Create supervision tasks
                for t in SAMPLE_SUPERVISION_TASKS:
                    conn.execute(
                        "INSERT INTO supervision_tasks (name, entity_type, level, category, status, assignee, deadline, description, risk_score, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (t['name'], t['entity_type'], t['level'], t['category'],
                         t['status'], t['assignee'], t['deadline'], t['description'],
                         t['risk_score'], now, now)
                    )

    print("[INIT] Demo data seeded successfully.")
