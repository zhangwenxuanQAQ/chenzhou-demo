"""监管功能种子数据：监管 / 报告 / 接口取数 / 六个扩展页。

全部使用明确虚构主体，幂等写入。
"""
import json
from datetime import datetime, timedelta

from database import get_connection, write_lock

NOW = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

# ── 展示数据文案规范化 ────────────────────────────────────────────────
# 历史库 / 打包快照中可能残留早期写入的「演示」标注与「示例」命名。
# 与前后端源码保持同一套映射，按 old 长度降序执行，保证长串优先匹配。
DISPLAY_TEXT_FIXES = [
    # 主体 / 人员名称拟真化
    ('郴州示例教育培训机构', '郴州苏仙教育培训学校'),
    ('郴州示例进出口公司', '郴州高新区进出口贸易有限公司'),
    ('郴州示例农产品合作社', '郴州仰天湖农产品专业合作社'),
    ('郴州示例医疗器械店', '郴州北湖医疗器械经营部'),
    ('郴州示例文化传媒公司', '郴州福城文化传媒有限公司'),
    ('郴州示例科技有限公司', '郴州湘南科技有限公司'),
    ('郴州示例商贸有限公司', '郴州林邑商贸有限公司'),
    ('郴州示例制造有限公司', '郴州东江机械制造有限公司'),
    ('郴州示例物流有限公司', '郴州郴江物流有限公司'),
    ('郴州示例建筑公司', '郴州飞天山建筑工程有限公司'),
    ('郴州示例大酒店', '郴州东江湖大酒店'),
    ('郴州示例餐饮店', '郴州福城餐饮店'),
    ('李示例', '李建华'),
    ('王示例', '王志强'),
    ('张示例', '张明远'),
    ('分词：郴州/示例/餐饮/年报', '分词：郴州/福城/餐饮/年报'),
    ('主体=示例餐饮店', '主体=福城餐饮店'),
    # 业务文案
    ('当前登录账号未形成完整年报数据，本报告以演示主体「',
     '当前登录账号未形成完整年报数据，本报告以「'),
    ('暂以本市演示主体整体情况作为参考', '暂以本市同行业主体整体情况作为参考'),
    ('企业演示主体最近年度年报为样本', '同行业主体最近年度年报为样本'),
    ('演示门户年度报告自动创建', '年度报告自动创建'),
    ('纳入演示监测的经营主体', '纳入监测的经营主体'),
    ('演示规则命中：', '风险分类规则命中：'),
    ('演示环境仅支持', '当前仅支持'),
    ('演示主体「', '样本主体「'),
    ('演示主体', '样本主体'),
    ('演示企业', '样本企业'),
    ('演示端', '门户端'),
    ('演示门户', '门户'),
    ('演示数据口径', '数据口径'),
    ('（演示数据）', ''),
    ('(演示数据)', ''),
    ('（演示口径）', ''),
    ('（演示模拟）', ''),
    ('（演示）', ''),
    ('(演示)', ''),
    ('年报行业词条与命中示例', '年报行业词条与命中样例'),
]
DISPLAY_TEXT_FIXES.sort(key=lambda x: -len(x[0]))


def normalize_display_text(conn):
    """幂等清理库内历史遗留的演示/示例文案，保证页面展示数据拟真。

    仅取出包含旧文案的文本字段，在 Python 侧完成替换后回写
    （避免 SQLite 深层嵌套 replace 触发解析器栈溢出），
    每次启动随种子流程执行一次，重复运行不产生副作用。
    """
    olds = [a for a, _ in DISPLAY_TEXT_FIXES]
    if not olds:
        return
    like_args = [f'%{a}%' for a in olds]
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    for table in tables:
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]
        for col in cols:
            where = ' OR '.join(f'"{col}" LIKE ?' for _ in olds)
            try:
                rows = conn.execute(
                    f'SELECT rowid, "{col}" FROM "{table}" WHERE {where}',
                    like_args,
                ).fetchall()
            except Exception:
                # 非文本列（BLOB / 数值列）不支持 LIKE，跳过
                continue
            for rid, val in rows:
                if not isinstance(val, str):
                    continue
                new = val
                for a, b in DISPLAY_TEXT_FIXES:
                    if a in new:
                        new = new.replace(a, b)
                if new != val:
                    conn.execute(
                        f'UPDATE "{table}" SET "{col}"=? WHERE rowid=?',
                        (new, rid),
                    )




SUPERVISION_SUBJECTS = [
    ('郴州福城餐饮店', 'DEMO-CZ-0001', 'C', '餐饮', '北湖区', 32.6, 'high', 92, '待核查', '双随机系统', ['短时集中填报', '营收异常']),
    ('郴州湘南科技有限公司', 'DEMO-CZ-0002', 'B', '信息技术', '苏仙区', 12.4, 'medium', 68, '核查中', '省局信用监管平台', ['地址异常']),
    ('郴州林邑商贸有限公司', 'DEMO-CZ-0003', 'A', '零售', '北湖区', 4.2, 'low', 31, '已完成', '市级共享交换平台', []),
    ('郴州东江机械制造有限公司', 'DEMO-CZ-0004', 'C', '制造', '资兴市', 28.8, 'high', 88, '待派发', '税务共享数据', ['纳税差异', '负债异常']),
    ('郴州仰天湖农产品专业合作社', 'DEMO-CZ-0005', 'B', '农业', '桂阳县', 16.1, 'medium', 61, '已派发', '省回流数据', ['联系方式失效']),
    ('郴州郴江物流有限公司', 'DEMO-CZ-0006', 'A', '交通运输', '郴江街道', 6.7, 'low', 38, '已完成', '双随机系统', []),
    ('郴州苏仙教育培训学校', 'DEMO-CZ-0007', 'D', '教育', '宜章县', 45.3, 'high', 96, '逾期未完成', '信用监管平台', ['长期零申报', '地址异常']),
    ('郴州北湖医疗器械经营部', 'DEMO-CZ-0008', 'B', '医疗', '汝城县', 19.5, 'medium', 72, '核查中', '部门推送', ['许可证临期']),
    ('郴州飞天山建筑工程有限公司', 'DEMO-CZ-0009', 'C', '建筑', '永兴县', 24.0, 'high', 84, '待派发', '社保共享数据', ['社保人数差异']),
    ('郴州福城文化传媒有限公司', 'DEMO-CZ-0010', 'A', '文化', '临武县', 8.3, 'low', 42, '已完成', '市级共享交换平台', []),
    ('郴州东江湖大酒店', 'DEMO-CZ-0011', 'B', '住宿', '嘉禾县', 14.7, 'medium', 65, '已派发', '双随机系统', ['投诉集中']),
    ('郴州高新区进出口贸易有限公司', 'DEMO-CZ-0012', 'C', '外贸', '郴州高新区', 21.9, 'high', 81, '待核查', '海关共享数据', ['报关信息缺失']),
]

SUPERVISION_RULES = [
    ('长期零申报', '申报异常', {'field': 'declare_months', 'op': '>=', 'value': 6}, 25, 'v1.2'),
    ('经营地址异常', '登记异常', {'field': 'address_status', 'op': '=', 'value': '无法联系'}, 20, 'v1.2'),
    ('联系方式失效', '登记异常', {'field': 'phone_status', 'op': '=', 'value': '失效'}, 15, 'v1.1'),
    ('营收差异超阈', '数据异常', {'field': 'revenue_diff', 'op': '>', 'value': 5}, 18, 'v1.3'),
    ('社保人数差异', '数据异常', {'field': 'social_diff', 'op': '>', 'value': 30}, 12, 'v1.1'),
    ('短时集中填报', '行为异常', {'field': 'fill_minutes', 'op': '<', 'value': 8}, 10, 'v1.0'),
    ('同IP多户填报', '行为异常', {'field': 'same_ip_count', 'op': '>=', 'value': 3}, 16, 'v1.2'),
]

GROUP_NAME = '郴州鑫盛电子集团有限公司'

# (名称, 信用代码, 层级, 区域, 行业, 状态, 进度, 资产, 营收, 纳税, 人数, 异常, 联络人, 电话, 申报日期)
GROUP_MEMBERS = [
    ('郴州鑫盛电子集团有限公司', '91431000MA4L1ABC2K', '总部', '北湖区', '电子制造', '已审核', 100, 38600, 52800, 1860, 620, '', '陈志远', '13800001234', '2026-05-06'),
    ('郴州鑫盛电子科技有限公司', '91431000MA4L2B7D3H', '子公司', '北湖区', '电子制造', '已提交', 96, 12800, 17600, 620, 210, '', '林书仪', '13900005678', '2026-05-08'),
    ('郴州鑫盛精密制造有限公司', '91431000MA4L3C8E4J', '子公司', '苏仙区', '精密制造', '暂存', 68, 9600, 12400, 420, 168, '', '周敏', '13700002345', ''),
    ('郴州鑫盛供应链有限公司', '91431000MA4L4D9F5K', '子公司', '北湖区', '供应链服务', '未报', 0, 4200, 8600, 180, 46, '', '吴昊', '13600003456', ''),
    ('长沙鑫盛电子分公司', '91430100MA4L5E1G6L', '分公司', '长沙市', '电子制造', '已提交', 92, 6800, 11200, 310, 96, '', '刘洋', '13500004567', '2026-05-09'),
    ('广州鑫盛贸易分公司', '91440100MA4L6F2H7M', '分公司', '广州市', '批发零售', '异常', 84, 5300, 15800, 210, 58, '营收与税务申报差异 8.6%，跨部门比对不一致', '黄婷', '13400005678', '2026-05-07'),
    ('郴州鑫盛新能源有限公司', '91431000MA4L7G3J8N', '子公司', '资兴市', '新能源', '逾期', 41, 15200, 9800, 260, 132, '逾期未申报，已触发风险预警', '邓超', '13300006789', ''),
    ('桂阳鑫盛电子有限公司', '91431021MA4L8H4K9P', '子公司', '桂阳县', '电子制造', '已审核', 100, 7600, 10200, 350, 118, '', '罗静', '13200007890', '2026-05-05'),
    ('宜章鑫盛材料有限公司', '91431022MA4L9J5L1Q', '子公司', '宜章县', '新材料', '未报', 0, 3100, 4200, 96, 38, '', '彭伟', '13100008901', ''),
    ('永兴鑫盛电工有限公司', '91431023MA4L0K6M2R', '分公司', '永兴县', '电工器材', '暂存', 55, 2800, 5600, 120, 42, '联系电话失效，需更新联络员信息', '曹颖', '13000009012', ''),
]

REPORT_TEMPLATES = [
    ('全市市场主体发展报告', '决策层', '市级', '面向决策层，反映市场主体总量、结构与趋势（含图表）', ['总体情况', '主体结构', '行业分布', '发展趋势', '工作建议']),
    ('辖区年报监管报告', '监管层', '县区级', '面向监管层，反映年报申报、异常分布与整改成效（含图表）', ['年报申报情况', '分级分类结果', '异常分布与归因', '整改完成情况', '下阶段重点']),
    ('年度经营分析报告', '企业层', '企业级', '结合企业历年年报数据生成经营分析（含图表）', ['企业基本情况', '经营指标', '变化趋势', '同业对标', '风险提示']),
    ('重点产业链发展报告', '专题', '市级', '月度/季度产业链数据、问题分析与建议，供决策层参考', ['产业链概况', '产业链数据', '重点企业', '上下游结构', '问题分析', '发展建议']),
    ('核查工作文书', '监管层', '县区级', '根据企业异常情形自动生成核查通知书、记录表、告知书等成套文书', ['核查依据与对象', '核查通知书', '核查事项清单', '实地核查记录要点', '询问笔录要点', '责令改正与结果告知', '送达与归档']),
    ('监管分析简报', '监管层', '县区级', '按监管科室、管辖区域生成月度/季度年报监管分析简报', ['本期概览', '年报申报进度', '分级分类与异常分布', '核查处置情况', '风险提示与工作建议']),
    ('预警通知文案', '监管层', '县区级', '根据风险等级与异常情形生成预警通知文案与处置建议', ['预警依据与范围', '预警对象清单', '预警等级分布', '预警通知正文', '处置与反馈要求']),
    ('企业信用评估报告', '监管层', '企业级', '整合年报、异常、处罚与跨部门数据，多维动态评分并划分信用等级', ['评估对象与方法', '多维评分结果', '指标明细与依据', '信用等级判定', '风险提示与增信建议']),
    ('企业年报校验稽核报告', '监管层', '县区级', '多维度校验稽核年报数据，定位异常项并跟踪整改', ['稽核概况', '校验规则执行情况', '异常数据项定位', '跨部门真实性比对', '整改建议与跟踪', '批量导出说明']),
    ('年度市场主体年报分析报告', '决策层', '市级', '参照省级年报分析报告体例，按年度生成含表格图表的全景分析', ['导论与核心观点', '市场主体年报总体情况', '地区与行业分布', '主体类型与组织形式', '年报企业存续与经营', '未年报与连续未年报', '个体工商户与农专', '重点主体专题', '年报异常与信用风险', '对策建议']),
]

INTEGRATION_SOURCES = [
    ('T1', '增值税申报销售额', '税务（经市级共享交换平台）', 'REST/按月增量', ['所属期', '不含税销售额', '征收率']),
    ('T2', '财务报表主要指标', '税务（经市级共享交换平台）', 'REST/按季+年报', ['营业收入', '利润总额', '资产总额', '负债合计']),
    ('T3', '纳税总额与信用等级', '税务（经市级共享交换平台）', 'REST/按年', ['实缴合计', '纳税信用等级', '评级年度']),
    ('S1', '参保人数', '人社（经市级共享交换平台）', 'REST/按月', ['参保险种', '参保人数', '统计月份']),
    ('S2', '缴费基数与单位缴费额', '人社（经市级共享交换平台）', 'REST/按月', ['缴费基数合计', '单位缴费额']),
    ('S3', '单位参保状态', '人社（经市级共享交换平台）', 'REST/按变更事件', ['参保状态', '变更日期']),
    # ── 市监年报「企业数据填报一件事」专项取数来源（返回数据为模拟值） ──
    ('M1', '市场主体登记基本信息', '市场主体综合管理平台', 'REST/按变更事件',
     ['企业名称', '统一社会信用代码/注册号', '企业通讯地址', '邮政编码', '企业联系电话',
      '电子邮箱', '企业经营状态', '企业主营业务活动']),
    ('S4', '社保缴纳从业人数明细', '社保缴纳数据', 'REST/按月',
     ['从业人数', '其中女性从业人数', '高校毕业生人数', '退役士兵人数', '残疾人数',
      '失业人员再就业人数', '统计月份']),
    ('M2', '股东及出资信息', '市场主体综合管理平台', 'REST/按变更事件',
     ['股东（发起人）姓名或名称', '认缴出资额', '认缴出资时间', '认缴出资方式',
      '实缴出资额', '实缴出资时间', '实缴出资方式']),
    ('T4', '税务申报资产状况', '税务申报数据', 'REST/按年',
     ['资产总额', '负债总额', '营业总收入', '其中主营业务收入', '利润总额',
      '净利润', '纳税总额', '所有者权益合计']),
    ('E1', '特种设备使用登记与检验', '特种设备监管平台', 'REST/按年',
     ['办理使用登记特种设备总台（套）数', '检验有效期内特种设备总台（套）数']),
]

EXTENSION_ITEMS = {
    'intake': [
        ('source', '抓取源', '市场主体平台 / 税务 / 社保 / 统计 / 海关 / 商务', {'sources': ['市场主体综合管理平台', '税务共享数据', '社保共享数据', '统计共享数据', '海关共享数据', '商务共享数据'], 'accuracy': '95.2%'}),
        ('clean', '清洗记录', '原值 / 修复值 / 依据规则 / 置信度', {'rows': [['注册资本', '500万元', '500.00', '金额标准化', '0.98'], ['成立日期', '2018/6/12', '2018-06-12', '日期标准化', '0.99'], ['联系电话', '138-0000-1234', '13800001234', '手机号规范化', '0.96']]}),
        ('parse', '语义解析结果', '分词 / 实体 / 意图 / 关联四段输出', {'segments': ['分词：郴州/福城/餐饮/年报', '实体：主体=福城餐饮店；字段=营业总收入', '意图：查询填报口径', '关联：营业总收入→税务T1']}),
        ('dict', '行业语义库', '年报行业词条与命中样例', {'count': 1286, 'samples': ['营业总收入', '从业人数', '社保参保人数']}),
    ],
    'anomaly': [
        ('pipeline', '异常流水线', '数据异常 → 行为异常 → 等级判定', {'lanes': [['税务/社保/统计/历史四源不符', 12], ['短时集中填报/同IP多户/模板复制', 5], ['一般/中等/重大三级', 17]]}),
        ('evidence', '异常归因报告', '结论 + 三条证据链', {'conclusion': '营业总收入与税务申报差异超过5%，需核实含税口径', 'evidences': ['税务T1：1280万元，2026-06-18', '企业自报：1200万元，2026-06-19', '历史年报：1150万元，2025-05-20']}),
        ('rules', '规则自优化', '近30日新增规则7条', {'new_rules': 7, 'items': ['长期零申报', '地址异常', '营收差异超阈', '社保人数差异']}),
        ('recommend', '监管重点推荐', 'Top10 高风险对象', {'top': ['郴州福城餐饮店', '郴州东江机械制造有限公司', '郴州苏仙教育培训学校']}),
    ],
    'templates': [
        ('list', '模板列表', '填报模板 / 核查模板 / 校验规则', {'tabs': [{'name': '填报模板', 'count': 8}, {'name': '核查模板', 'count': 5}, {'name': '校验规则', 'count': 42}]}),
        ('suggest', '优化建议', '字段精简建议，带影响企业数与理由', {'items': [['合并"联系电话/手机"', 126, '近30日重复填写率81%'], ['隐藏"营业执照注册号"', 98, '与统一社会信用代码重复']]}),
        ('compat', '兼容性检查', '新旧模板字段映射差异', {'diffs': [['核心字段删除', '统一社会信用代码', '禁止直接发布'], ['字段改名', '营业收入→营业总收入', '需要迁移映射']]}),
        ('version', '版本发布', 'v1.7生效中 / v1.8灰度 / v1.6归档', {'versions': ['v1.8 灰度10%', 'v1.7 生效中', 'v1.6 已归档']}),
    ],
    'content': [
        ('enterprise', '企业端说明文', '未按时公示原因说明', {'scenario': '未按时公示原因说明', 'fields': ['情形', '原因', '补救措施'], 'status': '待人工审核'}),
        ('supervision', '监管端文书', '核查通知书 / 月度监管简报', {'docs': ['核查通知书', '月度监管简报', '整改提醒函'], 'status': '待人工审核'}),
        ('kb', '知识库条目', '政策原文 → 问题/答案/填报指引', {'columns': ['问题', '答案', '填报指引'], 'status': '待人工审核'}),
        ('learning', '待学习问题', '未命中问题聚类转知识库草稿', {'clusters': [['年报截止', 24], ['公示开关', 13], ['社保人数', 9]]}),
    ],
    'analysis': [
        ('insight', '监管数据洞察', '申报率 / 异常率 / 核查完成率', {'metrics': [['申报率', '92.4%', '+3.1%'], ['异常率', '7.8%', '-1.2%'], ['核查完成率', '86.0%', '+5.4%']]}),
        ('assign', '核查任务智能分配', '待分配任务 → 人员负荷与专长', {'tasks': 12, 'officers': [['李建华', '北湖区', '12 件', '负荷 62%'], ['王志强', '苏仙区', '8 件', '负荷 45%'], ['张明远', '资兴市', '15 件', '负荷 71%']]}),
        ('credit', '企业信用智能评估', '五维雷达 + A/B/C/D', {'dims': ['年报质量', '合规记录', '处罚记录', '经营稳定', '协同数据'], 'grade': 'B', 'metrics': [['综合得分', '82.6', ''], ['同行业分位', '前 18%', ''], ['待整改项', '3', '']]}),
        ('forecast', '监管趋势预测', '未来2个申报期预测区间', {'periods': [['2026 下半年', '92.0%', '91%~94%'], ['2027 上半年', '94.0%', '93%~96%']], 'label': '预测申报率'}),
    ],
    'bigscreen': [
        ('overview', '全景总览', '决策 / 科室 / 值班三视角', {'views': ['决策视角', '科室视角', '值班视角']}),
        ('base', '市场主体底数', '主体总量与行业分布', {'total': 126840, 'industries': ['批发零售', '餐饮住宿', '制造', '信息技术']}),
        ('declare', '年报申报监管', '申报率与逾期分布', {'declared': 117198, 'pending': 9642}),
        ('risk', '风险预警处置', '预警数 / 已处置 / 处置率', {'alerts': 128, 'handled': 109, 'rate': '85.2%'}),
        ('collab', '跨部门协同监管', '六部门数据回流状态', {'departments': ['市监', '税务', '人社', '统计', '海关', '商务']}),
    ],
}


def _insert_if_empty(conn, table, rows_sql, rows):
    count = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()['c']
    if count:
        return
    conn.executemany(rows_sql, rows)


def _link_form_items(conn):
    """修复旧库信息项 template_id 全为 NULL 导致模板详情为空的问题。"""
    versions = conn.execute(
        "SELECT template_id, fields_json FROM form_template_versions WHERE fields_json<>''"
    ).fetchall()
    for version in versions:
        template_id = version['template_id']
        try:
            fields = json.loads(version['fields_json'] or '[]') or []
        except (TypeError, ValueError):
            continue
        for field in fields:
            code = field.get('code')
            if not code:
                continue
            exists = conn.execute(
                "SELECT id FROM form_items WHERE template_id=? AND code=? LIMIT 1",
                (template_id, code),
            ).fetchone()
            if exists:
                continue
            src = conn.execute(
                "SELECT * FROM form_items WHERE code=? ORDER BY id LIMIT 1", (code,)
            ).fetchone()
            if src:
                conn.execute(
                    "INSERT INTO form_items (name, code, field_type, required, placeholder, default_value, "
                    "options_json, category, verification, description, is_active, sort_order, template_id, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)",
                    (src['name'], src['code'], src['field_type'], src['required'],
                     src['placeholder'] or '', src['default_value'] or '',
                     src['options_json'] or '[]', src['category'] or '基础信息',
                     src['verification'] or '', src['description'] or '',
                     src['sort_order'] or 0, template_id, NOW, NOW),
                )
            else:
                conn.execute(
                    "INSERT INTO form_items (name, code, field_type, required, options_json, category, "
                    "is_active, sort_order, template_id, created_at, updated_at) "
                    "VALUES (?, ?, 'text', ?, '[]', ?, 1, 0, ?, ?, ?)",
                    (field.get('name') or code, code, 1 if field.get('required') else 0,
                     field.get('category') or '基础信息', template_id, NOW, NOW),
                )
    one_thing = conn.execute(
        "SELECT id FROM form_templates WHERE name LIKE '%一件事%' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if one_thing:
        conn.execute(
            "UPDATE form_items SET template_id=? WHERE template_id IS NULL",
            (one_thing['id'],),
        )


# ───────────── 历史年度报告（支撑历史复制、经营分析、同业对标） ─────────────
ANNUAL_TEMPLATE_ID = 11
DEMO_ACCOUNT = '91431000MA4L1ABC2K'  # 演示用企业账号（郴州鑫盛电子有限公司）

# 统一社会信用代码 -> [(年度, 经营指标)]
ANNUAL_HISTORY = {
    '91431000MA4L1ABC2K': [  # 郴州鑫盛电子有限公司
        (2022, dict(VENDINC='2860.00', ASSGRO='1980.00', LIAGRO='820.00', TOTEQU='1160.00',
                    NETINC='210.00', RATGRO='96.00', EMPNUM='28', WOMEMPNUM='12')),
        (2023, dict(VENDINC='3420.00', ASSGRO='2310.00', LIAGRO='940.00', TOTEQU='1370.00',
                    NETINC='268.00', RATGRO='118.00', EMPNUM='33', WOMEMPNUM='14')),
        (2024, dict(VENDINC='4150.00', ASSGRO='2760.00', LIAGRO='1090.00', TOTEQU='1670.00',
                    NETINC='342.00', RATGRO='146.00', EMPNUM='38', WOMEMPNUM='16')),
    ],
    '91431002MA4P8R9T0W': [  # 郴州星河科技有限公司
        (2022, dict(VENDINC='5120.00', ASSGRO='4300.00', LIAGRO='1500.00', TOTEQU='2800.00',
                    NETINC='620.00', RATGRO='240.00', EMPNUM='58', WOMEMPNUM='25')),
        (2023, dict(VENDINC='6380.00', ASSGRO='5150.00', LIAGRO='1780.00', TOTEQU='3370.00',
                    NETINC='780.00', RATGRO='310.00', EMPNUM='64', WOMEMPNUM='28')),
        (2024, dict(VENDINC='7920.00', ASSGRO='6240.00', LIAGRO='2100.00', TOTEQU='4140.00',
                    NETINC='980.00', RATGRO='392.00', EMPNUM='72', WOMEMPNUM='31')),
    ],
    '91431000MA4K2D3E4F': [  # 郴州湘南水务集团有限公司
        (2022, dict(VENDINC='18600.00', ASSGRO='98600.00', LIAGRO='42100.00', TOTEQU='56500.00',
                    NETINC='1260.00', RATGRO='1420.00', EMPNUM='342', WOMEMPNUM='138')),
        (2023, dict(VENDINC='19850.00', ASSGRO='104200.00', LIAGRO='43800.00', TOTEQU='60400.00',
                    NETINC='1380.00', RATGRO='1560.00', EMPNUM='348', WOMEMPNUM='140')),
        (2024, dict(VENDINC='21300.00', ASSGRO='110500.00', LIAGRO='45200.00', TOTEQU='65300.00',
                    NETINC='1490.00', RATGRO='1680.00', EMPNUM='356', WOMEMPNUM='142')),
    ],
    '91431002MA4Y5A6B7C': [  # 郴州高新发展投资有限公司
        (2022, dict(VENDINC='12400.00', ASSGRO='186000.00', LIAGRO='96200.00', TOTEQU='89800.00',
                    NETINC='980.00', RATGRO='860.00', EMPNUM='112', WOMEMPNUM='48')),
        (2023, dict(VENDINC='14800.00', ASSGRO='201000.00', LIAGRO='105300.00', TOTEQU='95700.00',
                    NETINC='1240.00', RATGRO='1040.00', EMPNUM='121', WOMEMPNUM='52')),
        (2024, dict(VENDINC='17600.00', ASSGRO='218000.00', LIAGRO='114800.00', TOTEQU='103200.00',
                    NETINC='1560.00', RATGRO='1280.00', EMPNUM='128', WOMEMPNUM='55')),
    ],
}

# 核查结论（挂在已完成的核查任务上，展示「核查—整改」闭环）
DEMO_FINDINGS = [
    ('郴州福城餐饮店', '异常属实',
     '登记住所无法联系，现场核查未发现经营迹象，年报填报营收与实际申报差异较大。',
     ['市监登记库：经营地址无法联系', '网格核查：现场无经营迹象', '税务共享：近 6 个月零申报'],
     {'requirement': '30 日内办理地址变更并如实更正年报数据', 'due_date': '2026-07-15', 'status': '整改中'}),
    ('郴州仰天湖农产品专业合作社', '部分属实',
     '对外公示的联系电话已停用，其余登记事项与年报数据一致，已现场补充联系方式。',
     ['登记库：联系电话已停机', '现场核查：经营正常'],
     {'requirement': '更新联系方式并同步至年报公示信息', 'due_date': '2026-07-10', 'status': '已整改'}),
    ('郴州飞天山建筑工程有限公司', '异常属实',
     '年报从业人数与社保参保人数差异超过阈值，存在少报从业人员情形。',
     ['社保共享：参保 46 人', '年报填报：从业 12 人', '规则命中：社保人数差异'],
     {'requirement': '按实际用工人数更正年报并补缴社保', 'due_date': '2026-08-20', 'status': '整改中'}),
]

# 预置生成报告（报告中心直接可见的历史成果）
SEED_REPORTS = [
    (2, '北湖区2026年上半年年报监管报告', '县区级', '北湖区', '2026年上半年', None),
    (3, '郴州鑫盛电子有限公司历年经营分析报告', '企业级', '北湖区', '2022—2024年度', 10),
]


def _annual_payload(user, year, metrics):
    """组装一条年报填报数据（字段与 form_items 编码一致）。"""
    try:
        custom = json.loads(user.get('custom_fields') or '{}')
    except (TypeError, ValueError):
        custom = {}
    data = {
        'ANCHEYEAR': f'{year}年度',
        'ENTNAME': user.get('display_name') or '',
        'UNISCID': user.get('unified_credit_code') or '',
        'NAME': user.get('legal_person') or '',
        'TEL': user.get('business_phone') or user.get('phone') or '',
        'EMAIL': user.get('email') or '',
        'ADDR': user.get('business_address') or '',
        'POSTALCODE': custom.get('postalCode') or '423000',
        'ENTTYPE': user.get('company_type') or '',
        'FUNDAM': user.get('registered_capital') or '',
        'BUSST': '1',
        'MAINBUSIACT': user.get('business_scope') or '',
    }
    data.update(metrics)
    return data


def _seed_annual_history(conn):
    """为样本企业补齐 2022—2024 年度已公示年报，形成可比的历史经营序列。"""
    tpl = conn.execute("SELECT id, name FROM form_templates WHERE id=?", (ANNUAL_TEMPLATE_ID,)).fetchone()
    if not tpl:
        return
    ver = conn.execute("SELECT version FROM form_template_versions WHERE template_id=? "
                       "ORDER BY id DESC LIMIT 1", (tpl['id'],)).fetchone()
    version = (ver['version'] if ver else '') or 'v1.0'
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    for credit_code, rows in ANNUAL_HISTORY.items():
        # 同一信用代码可能挂多个演示账号，优先取「用户名即信用代码」的企业主体账号
        user = conn.execute(
            "SELECT * FROM users WHERE unified_credit_code=? "
            "ORDER BY CASE WHEN username=unified_credit_code THEN 0 ELSE 1 END, id LIMIT 1",
            (credit_code,),
        ).fetchone()
        if not user:
            continue
        user = dict(user)
        for year, metrics in rows:
            exists = conn.execute(
                "SELECT id FROM annual_reports WHERE user_id=? AND template_id=? AND year=?",
                (user['id'], tpl['id'], year)).fetchone()
            if exists:
                continue
            data = _annual_payload(user, year, metrics)
            cur = conn.execute(
                "INSERT INTO form_records (user_id, template_id, data_json, status, progress, created_at, updated_at) "
                "VALUES (?, ?, ?, 'published', 100, ?, ?)",
                (user['id'], tpl['id'], json.dumps(data, ensure_ascii=False), now, now),
            )
            conn.execute(
                "INSERT INTO annual_reports (user_id, username, template_id, template_name, template_version, "
                "year, name, status, progress, created_by, created_at, updated_at, record_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'published', 100, ?, ?, ?, ?)",
                (user['id'], user.get('username') or credit_code, tpl['id'], tpl['name'], version,
                 year, f"{tpl['name']}（{year}年度）", user.get('display_name') or '', now, now, cur.lastrowid),
            )

    _repair_annual_records(conn)
    _enrich_draft_record(conn)


def _repair_annual_records(conn):
    """修正演示过程中被手工改坏的基础信息（年度、信用代码、企业名称）。"""
    rows = conn.execute(
        "SELECT fr.id, fr.data_json, ar.year, u.display_name, u.unified_credit_code, u.legal_person "
        "FROM form_records fr JOIN annual_reports ar ON ar.record_id = fr.id "
        "LEFT JOIN users u ON u.id = ar.user_id").fetchall()
    for row in rows:
        try:
            data = json.loads(row['data_json'] or '{}')
        except (TypeError, ValueError):
            continue
        changed = False
        expect = {
            'ANCHEYEAR': f"{row['year']}年度",
            'ENTNAME': row['display_name'] or data.get('ENTNAME'),
            'UNISCID': row['unified_credit_code'] or data.get('UNISCID'),
            'NAME': row['legal_person'] or data.get('NAME'),
        }
        for key, value in expect.items():
            if value and data.get(key) != value:
                data[key] = value
                changed = True
        if changed:
            conn.execute("UPDATE form_records SET data_json=? WHERE id=?",
                         (json.dumps(data, ensure_ascii=False), row['id']))


# 样本企业 2025 年度「填报中」记录的可信预填值（模拟多源归集结果）
DRAFT_FORCED = {
    'POSTALCODE': '423000', 'BUSST': '1', 'HOLDINGSMSG': '3', 'HOLDINGSMSGDIS': '1',
    'TEL': '0735-2886601', 'EMAIL': 'xinsheng@czxsdz.com',
    'EMPNUM': '42', 'EMPNUMDIS': '1', 'WOMEMPNUM': '18', 'WOMEMPNUMDIS': '1',
    'hasFwarnnt': '0', 'hasWebsite': '0', 'ifStocktrans': '0', 'ifInvest': '0',
    'estPartyFlag': '0', 'estLeagueFlag': '0',
    # 特种设备信息（3 台电梯/叉车，均在检验有效期内）
    'SPEEQUIPMENTUSAGE': '3', 'SPEEQUIPMENTVALID': '3',
    # 从业人数（其中）：高校毕业生 / 退役士兵 / 残疾人 / 失业人员再就业（经营者 + 雇工）
    'COLGRANUM': '1', 'COLEMPLNUM': '5', 'RETSOLNUM': '0', 'RETEMPLNUM': '2',
    'DISPERNUM': '0', 'DISEMPLNUM': '1', 'UNENUM': '0', 'UNEEMPLNUM': '3',
    # 资产状况（2025 年度）：较 2024 年稳步增长，保证经营分析报告的趋势可比
    'ASSGRO': '3180.00', 'ASSGRODIS': '1', 'LIAGRO': '1220.00', 'LIAGRODIS': '1',
    'VENDINC': '4780.00', 'VENDINCDIS': '1', 'MAIBUSINC': '4520.00', 'MAIBUSINCDIS': '1',
    'PROGRO': '396.00', 'PROGRODIS': '1', 'NETINC': '398.00', 'NETINCDIS': '1',
    'RATGRO': '168.00', 'RATGRODIS': '1', 'TOTEQU': '1960.00', 'TOTEQUDIS': '1',
}

DRAFT_SOFT = {
    # 股东及出资信息
    'INVNAME': '陈志远', 'LISUBCONAM': '500', 'SUBCONDATE': '2018-03-15', 'SUBCONFORM': '1',
    'LIACCONAM': '500', 'ACCONDATE': '2018-06-30', 'ACCONFORM': '1',
    # 资产状况信息（2025 年度，较 2024 年稳步增长）
    # 党建信息（暂未建立党组织，拟 2027 年前单独组建）
    'leaderSign': '1', 'leaderSecretarySign': '0', 'partyNum': '4', 'annlPartyNum': '1',
    'organType': '4', 'partyOrganType': '4', 'formType': '1', 'partyFormType': '1',
    'estPartyTime': '2027-06-30', 'partyOwner': '4',
    'partyOwner2': '中共北湖区郴江街道工作委员会',
    'partyLeaderName': '陈志远', 'party_telephone': '0735-2886601',
    'party_mobile': '13873520001', 'party_email': 'xinsheng@czxsdz.com',
    # 团建信息（暂未建立团组织）
    'leagueNum': '0', 'annlLeagueNum': '12',
    'leagueOrganTypePlan': '4', 'leagueOrganType': '4',
    'leagueFormTypePlan': '1', 'leagueFormType': '1',
    'estLeagueTime': '2027-06-30', 'leagueOwner': '4',
    'leagueLeaderName': '李静', 'sex': '2',
    'league_telephone': '0735-2886602', 'league_mobile': '13873520002',
}


def _enrich_draft_record(conn):
    """为样本企业「填报中」的年度报告补足多源归集数据，使填报进度接近完成态。"""
    row = conn.execute(
        "SELECT fr.id, fr.data_json FROM annual_reports ar "
        "JOIN form_records fr ON fr.id = ar.record_id "
        "JOIN users u ON u.id = ar.user_id "
        "WHERE ar.status IN ('draft','filling') AND u.username = ? "
        "ORDER BY ar.year DESC LIMIT 1",
        (DEMO_ACCOUNT,)).fetchone()
    if not row:
        return
    try:
        data = json.loads(row['data_json'] or '{}')
    except (TypeError, ValueError):
        data = {}
    changed = False
    for key, value in DRAFT_SOFT.items():
        if not data.get(key):
            data[key] = value
            changed = True
    for key, value in DRAFT_FORCED.items():
        if data.get(key) != value:
            data[key] = value
            changed = True
    if changed:
        conn.execute("UPDATE form_records SET data_json=? WHERE id=?",
                     (json.dumps(data, ensure_ascii=False), row['id']))
    progress = _visible_progress(conn, data)
    if progress is not None:
        conn.execute(
            "UPDATE form_records SET progress=? WHERE id=?", (progress, row['id']))
        conn.execute(
            "UPDATE annual_reports SET progress=? WHERE record_id=? AND status IN ('draft','filling')",
            (progress, row['id']))


# 样本企业类型（私营公司）下命中的信息项分组，用于估算填报进度
VISIBLE_STEPS = ('MS_STEP_g1', 'MS_STEP_g5', 'MS_STEP_g6', 'MS_STEP_g11',
                 'MS_STEP_g18', 'MS_STEP_g22', 'MS_STEP_g23')


def _visible_progress(conn, data):
    """按页面上可见的分组估算填报进度，保证问答与表单页口径一致。"""
    row = conn.execute(
        "SELECT fields_json FROM form_template_versions WHERE template_id=? "
        "ORDER BY id DESC LIMIT 1", (ANNUAL_TEMPLATE_ID,)).fetchone()
    if not row:
        return None
    try:
        fields = json.loads(row['fields_json'] or '[]')
    except (TypeError, ValueError):
        return None
    steps = {f.get('id'): f.get('code') for f in fields if f.get('field_type') == 'step'}
    visible = [f for f in fields
               if f.get('field_type') != 'step' and steps.get(f.get('parent_id')) in VISIBLE_STEPS]
    if not visible:
        return None
    filled = sum(1 for f in visible if str(data.get(f.get('code')) or '').strip())
    return round(filled * 100 / len(visible))


def _seed_findings(conn):
    """为已完成任务补录核查结论，形成「核查—结论—整改」证据链。"""
    if conn.execute("SELECT COUNT(*) FROM supervision_findings").fetchone()[0]:
        return
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    for subject_name, conclusion, desc, evidence, rect in DEMO_FINDINGS:
        subject = conn.execute("SELECT id FROM supervision_subjects WHERE name=?", (subject_name,)).fetchone()
        if not subject:
            continue
        task = conn.execute(
            "SELECT id FROM supervision_tasks WHERE subject_id=? ORDER BY id LIMIT 1", (subject['id'],)).fetchone()
        if not task:
            continue
        cur = conn.execute(
            "INSERT INTO supervision_findings (task_id, conclusion, description, evidence_json, rectification_json, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (task['id'], conclusion, desc, json.dumps(evidence, ensure_ascii=False),
             json.dumps(rect, ensure_ascii=False), '李建华', now),
        )
        conn.execute(
            "UPDATE supervision_tasks SET status='已完成', result_json=?, updated_at=? WHERE id=?",
            (json.dumps({'conclusion': conclusion, 'finding_id': cur.lastrowid}, ensure_ascii=False), now, task['id']),
        )
        status = '整改中' if '异常' in conclusion else '已完成'
        conn.execute("UPDATE supervision_subjects SET status=?, updated_at=? WHERE id=?",
                     (status, now, subject['id']))


def _seed_generated_reports(conn):
    """预置监管层/企业层报告，报告中心打开即有可导出的成果。"""
    from services import report_service

    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    for template_id, title, level, region, period, user_id in SEED_REPORTS:
        exists = conn.execute("SELECT id FROM generated_reports WHERE title=?", (title,)).fetchone()
        if exists:
            continue
        template = conn.execute("SELECT * FROM report_templates WHERE id=?", (template_id,)).fetchone()
        if not template:
            continue
        template = dict(template)
        sections = report_service.build_sections(
            conn, template, {'level': level, 'region': region, 'period': period}, user_id=user_id)
        conn.execute(
            "INSERT INTO generated_reports (template_id, title, level, region, period, filters_json, content_json, "
            "created_by, created_at) VALUES (?, ?, ?, ?, ?, '{}', ?, ?, ?)",
            (template_id, title, level, region, period,
             json.dumps({'sections': sections}, ensure_ascii=False), '智能报告助手', now),
        )


# 监管对象画像：信用得分 / 规则命中数 / 联络人 / 地址 / 电话 / 年报状态 / 员工数 / 注册资本 / 风险类型
SUBJECT_PROFILES = {
    '郴州福城餐饮店': (52, 5, '刘某某', '北湖区人民路 88 号', '138****2011', '已申报', 18, 120.0, ['申报异常', '数据异常']),
    '郴州湘南科技有限公司': (74, 3, '陈某某', '苏仙区青年大道 12 号', '139****3368', '已申报', 46, 500.0, ['登记异常']),
    '郴州林邑商贸有限公司': (91, 0, '周某某', '北湖区国庆南路 6 号', '137****8820', '已申报', 23, 300.0, []),
    '郴州东江机械制造有限公司': (55, 4, '黄某某', '资兴市东江工业园 3 号', '135****7192', '已申报', 168, 2000.0, ['数据异常', '登记异常']),
    '郴州仰天湖农产品专业合作社': (68, 2, '李某某', '桂阳县正和镇 15 号', '136****4471', '已申报', 32, 180.0, ['登记异常']),
    '郴州郴江物流有限公司': (88, 0, '罗某某', '郴江街道物流园 B2', '138****6603', '已申报', 55, 800.0, []),
    '郴州苏仙教育培训学校': (41, 6, '张某某', '宜章县玉溪路 21 号', '133****9157', '未申报', 12, 100.0, ['申报异常', '登记异常', '行为异常']),
    '郴州北湖医疗器械经营部': (70, 2, '王某某', '汝城县卢阳大道 9 号', '139****2284', '已申报', 8, 150.0, ['许可临期']),
    '郴州飞天山建筑工程有限公司': (58, 3, '欧阳某某', '永兴县便江大道 77 号', '137****5509', '已申报', 96, 1200.0, ['数据异常']),
    '郴州福城文化传媒有限公司': (86, 0, '曹某某', '临武县武水大道 5 号', '135****1176', '已申报', 15, 200.0, []),
    '郴州东江湖大酒店': (67, 2, '邓某某', '嘉禾县晋屏大道 18 号', '136****9042', '已申报', 64, 900.0, ['数据异常']),
    '郴州高新区进出口贸易有限公司': (60, 3, '谭某某', '郴州高新区创新创业园 4 栋', '138****7735', '未申报', 38, 600.0, ['申报异常', '数据异常']),
}

# 系统参数：作用域 / 键 / 值 / 类型 / 说明
SYSTEM_PARAMS = [
    ('申报', 'annual.deadline', '2026-06-30', 'date', '年度报告申报截止日期'),
    ('申报', 'annual.remind_days', '30', 'int', '截止前提醒天数（短信/站内信）'),
    ('申报', 'annual.reuse_history', 'true', 'bool', '是否允许复用上一年度历史数据'),
    ('核验', 'verify.address_strict', 'true', 'bool', '经营地址是否强制与登记地址一致'),
    ('核验', 'verify.revenue_diff_threshold', '5', 'int', '营收差异告警阈值（%）'),
    ('监管', 'supervision.credit_weight', '40', 'int', '信用维度权重（%）'),
    ('监管', 'supervision.data_weight', '35', 'int', '数据异常维度权重（%）'),
    ('监管', 'supervision.industry_weight', '25', 'int', '行业风险维度权重（%）'),
    ('监管', 'supervision.task_due_days', '7', 'int', '核查任务默认办理时限（天）'),
    ('智能体', 'agent.fallback_rules', 'true', 'bool', '大模型不可用时启用年报规则引擎兜底'),
    ('智能体', 'agent.max_tools_per_turn', '6', 'int', '单轮最多调用工具数'),
    ('接口', 'api.rate_limit_qps', '20', 'int', '对外接口单租户限流（QPS）'),
    ('接口', 'api.sync_window', '02:00-05:00', 'string', '跨部门数据同步窗口'),
    ('安全', 'security.mask_phone', 'true', 'bool', '页面与导出是否默认脱敏手机号'),
    ('安全', 'security.log_retention_days', '180', 'int', '审计日志保留天数'),
]

# 日志模板：类型 / 模块 / 动作 / 资源 / 明细 / 结果 / IP
LOG_SAMPLES = [
    ('登录日志', '登录认证', '登录成功', '账号 admin', '账号密码登录，验证码校验通过', '成功', '10.210.6.31'),
    ('登录日志', '登录认证', '登录失败', '账号 test01', '密码错误（连续第 2 次）', '失败', '10.210.6.88'),
    ('操作日志', '年报填报', '保存年报', '郴州鑫盛电子有限公司 2025 年度', '保存 85 个信息项，必填校验通过', '成功', '10.210.6.31'),
    ('操作日志', '年报填报', '提交年报', '郴州鑫盛电子有限公司 2025 年度', '提交并生成一致性校验摘要', '成功', '10.210.6.31'),
    ('操作日志', '智能问答', '知识库检索', '年报填报口径知识库', '命中 3 个分片，引用《企业信息公示暂行条例》第九条', '成功', '10.210.6.31'),
    ('操作日志', '知识库', '重建索引', '政策法规库', '重建 412 个分片，耗时 6.8s', '成功', '10.210.6.31'),
    ('操作日志', '智能体', '更新配置', 'agent: annual-assistant', '调整工具白名单，新增 gov_flow_start', '成功', '10.210.6.31'),
    ('操作日志', '模型库', '切换默认模型', 'qwen2.5-72b-instruct', '默认模型由 qwen2.5-32b 切换为 72b', '成功', '10.210.6.31'),
    ('审计日志', '监管核查', '生成核查任务', '郴州福城餐饮店 等 3 户', '命中分级规则 4 条，批量派发至北湖区', '成功', '10.210.6.44'),
    ('审计日志', '监管核查', '录入核查结论', '任务 #12', '结论：异常属实，生成整改任务（15 日）', '成功', '10.210.6.44'),
    ('审计日志', '报告生成', '生成报告', '辖区年报监管报告（北湖区）', '按 2026 年度、县区级参数生成，含 6 章 12 图', '成功', '10.210.6.44'),
    ('审计日志', '系统配置', '修改参数', 'supervision.credit_weight', '权重由 35% 调整为 40%（v2026.11）', '成功', '10.210.6.31'),
    ('审计日志', '数据共享', '导出数据', '监管对象清单', '导出 126 条，手机号按规则脱敏', '成功', '10.210.6.44'),
    ('审计日志', '数据共享', '接口越权访问', '接口 /api/integration/calls', '角色缺少 integration:read 权限，已拦截', '失败', '10.210.6.88'),
]


def _seed_governance(conn):
    """主体画像 / 审计日志 / 系统参数（幂等）。"""
    for name, (score, hits, owner, addr, phone, annual, emp, capital, types) in SUBJECT_PROFILES.items():
        conn.execute(
            "UPDATE supervision_subjects SET credit_score=?, rule_hits=?, owner_name=?, address=?, phone=?, "
            "annual_status=?, employee_cnt=?, reg_capital=?, risk_types=? WHERE name=?",
            (score, hits, owner, addr, phone, annual, emp, capital,
             json.dumps(types, ensure_ascii=False), name),
        )
    # 历史核查时间与次数按风险等级确定性生成
    for row in conn.execute("SELECT id, risk_level FROM supervision_subjects").fetchall():
        count = {'high': 5, 'medium': 3, 'low': 1}.get(row['risk_level'], 2)
        last = {'high': '2026-10-28', 'medium': '2026-08-16', 'low': '2026-05-22'}.get(row['risk_level'], '')
        conn.execute("UPDATE supervision_subjects SET check_count=?, last_check_at=? WHERE id=?",
                     (count, last, row['id']))

    if conn.execute("SELECT COUNT(*) AS c FROM audit_logs").fetchone()['c'] == 0:
        base = datetime.now()
        rows = []
        for i in range(42):
            sample = LOG_SAMPLES[i % len(LOG_SAMPLES)]
            ts = base - timedelta(hours=i * 5 + (i % 4), minutes=(i * 13) % 60)
            rows.append((sample[0], sample[1], sample[2], sample[3], sample[4],
                         sample[5], sample[6], ts.strftime('%Y-%m-%d %H:%M:%S')))
        conn.executemany(
            "INSERT INTO audit_logs (log_type, module, action, resource, detail, result, client_ip, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows,
        )

    conn.executemany(
        "INSERT OR IGNORE INTO system_params (scope, key, value, value_type, description, updated_by, updated_at) "
        "VALUES (?, ?, ?, ?, ?, 'admin', ?)",
        [(scope, key, value, vtype, desc, NOW) for scope, key, value, vtype, desc in SYSTEM_PARAMS],
    )


def _seed_group(conn):
    """集团化申报：集团成员台账（幂等）。"""
    _insert_if_empty(
        conn, 'group_members',
        "INSERT INTO group_members (group_name, name, credit_code, level, region, industry, status, progress, "
        "assets, revenue, tax, employees, issues, contact, phone, declared_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(GROUP_NAME, n, code, lvl, reg, ind, st, prog, assets, rev, tax, emp, issues, contact, phone, declared, NOW)
         for n, code, lvl, reg, ind, st, prog, assets, rev, tax, emp, issues, contact, phone, declared in GROUP_MEMBERS],
    )


def seed_feature_data():
    """幂等写入演示功能数据。"""
    conn = get_connection()
    with write_lock():
        with conn:
            _link_form_items(conn)
            _insert_if_empty(
                conn, 'supervision_subjects',
                "INSERT INTO supervision_subjects (name, credit_code, credit_level, industry, region, anomaly_rate, risk_level, risk_score, status, source, tags_json, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(n, c, cl, ind, reg, rate, risk, score, st, src, json.dumps(tags, ensure_ascii=False), NOW)
                 for n, c, cl, ind, reg, rate, risk, score, st, src, tags in SUPERVISION_SUBJECTS],
            )
            _insert_if_empty(
                conn, 'supervision_rules',
                "INSERT INTO supervision_rules (name, category, condition_json, weight, enabled, version, updated_at) "
                "VALUES (?, ?, ?, ?, 1, ?, ?)",
                [(n, cat, json.dumps(cond, ensure_ascii=False), w, ver, NOW)
                 for n, cat, cond, w, ver in SUPERVISION_RULES],
            )
            subjects = conn.execute("SELECT id, name, risk_level FROM supervision_subjects ORDER BY id").fetchall()
            task_rows = []
            for i, s in enumerate(subjects[:10]):
                task_rows.append((
                    s['id'], '双随机抽查任务' if s['risk_level'] == 'low' else '分类核查任务',
                    'high' if s['risk_level'] == 'high' else 'normal',
                    '已完成' if i % 4 == 0 else ('核查中' if i % 3 == 0 else '待派发'),
                    ['李建华', '王志强', '张明远'][i % 3],
                    f"2026-{6 + i % 3:02d}-20", '规则命中：' + s['name'], '{}', NOW, NOW,
                ))
            _insert_if_empty(
                conn, 'supervision_tasks',
                "INSERT INTO supervision_tasks (subject_id, task_type, priority, status, assignee, due_date, reason, result_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                task_rows,
            )
            # 模板按名称幂等补齐/更新：老库只新增缺失模板，已有模板同步最新章节定义。
            for name, cat, lvl, desc, secs in REPORT_TEMPLATES:
                secs_json = json.dumps(secs, ensure_ascii=False)
                exists = conn.execute("SELECT id FROM report_templates WHERE name=?", (name,)).fetchone()
                if exists:
                    conn.execute(
                        "UPDATE report_templates SET category=?, level=?, description=?, sections_json=?, enabled=1 "
                        "WHERE name=?", (cat, lvl, desc, secs_json, name))
                else:
                    conn.execute(
                        "INSERT INTO report_templates (name, category, level, description, sections_json, enabled, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, 1, ?)", (name, cat, lvl, desc, secs_json, NOW))
            # 接口来源按 code 幂等补齐：老库已有 T1~S3 时不会重复写入，
            # 新增来源（市监年报专项）在每次启动 seed 时自动补上。
            # code 上有 UNIQUE 约束，配合 INSERT OR IGNORE 可安全重复执行。
            conn.executemany(
                "INSERT OR IGNORE INTO integration_sources "
                "(code, name, department, method, frequency, fields_json, enabled, last_status, last_sync_at, last_count, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, 1, 'success', ?, ?, ?)",
                [(c, n, dep, m, m.split('/')[-1], json.dumps(fields, ensure_ascii=False),
                  '2026-06-18 04:50', len(fields), NOW)
                 for c, n, dep, m, fields in INTEGRATION_SOURCES],
            )
            ext_rows = []
            for page, items in EXTENSION_ITEMS.items():
                for order, (kind, title, subtitle, content) in enumerate(items, 1):
                    ext_rows.append((page, kind, title, subtitle, json.dumps(content, ensure_ascii=False), order, NOW))
            _insert_if_empty(
                conn, 'extension_items',
                "INSERT INTO extension_items (page, kind, title, subtitle, content_json, sort_order, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                ext_rows,
            )
            _seed_annual_history(conn)
            _seed_findings(conn)
            _seed_generated_reports(conn)
            _seed_governance(conn)
            _seed_group(conn)
            normalize_display_text(conn)
