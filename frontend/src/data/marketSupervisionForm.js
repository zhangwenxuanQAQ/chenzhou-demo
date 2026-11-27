/**
 * 市监年报（企业数据填报"一件事"）表单定义
 * ------------------------------------------------------------------
 * 数据来源：
 *  1)《企业数据填报-市监信息项（0905）(1).xls》  —— 24 个分组 / 201 个信息项
 *  2)《企业数据填报"一件事"用户须知及智能导办（0905）.xlsx》 —— 8 类经营主体适配规则、附加触发规则
 *
 * 字段结构：
 *  code      标准信息项英文名称（同一分组内唯一）
 *  name      表单展示名称（信息项名称列）
 *  stdName   标准信息项中文名称
 *  type      text | number | date | select | radio | multiple | textarea
 *  options   值域选项
 *  unit      单位（万元 / % / 台（套数） 等）
 *  verify    校验规则
 *  logic     条件显示说明
 *  auto      auto-locked（自动带入不可编辑）| auto-editable（自动带入可编辑）
 *  public    是否为"是否公示"配套字段
 */

const YES_NO = [{ label: '是', value: '1' }, { label: '否', value: '0' }]
const PUB = YES_NO

export const FORM_META = {
  name: '市监年报（企业数据填报一件事）',
  category: '年度报告',
  version: 'v1.0',
  reportPeriod: '每年 1 月 1 日至 6 月 30 日',
  notice: [
    '根据《企业信息公示暂行条例》《个体工商户年度报告暂行办法》《农民专业合作社年度报告公示暂行办法》的有关规定，每年1月1日至6月30日，各类经营主体应当通过国家企业信用信息公示系统报送上一年度报告。',
    '年度报告内容应真实反映企业存续经营实际情况，企业对其公示信息的真实性、及时性负责。',
    '企业发现其年度报告内容不准确的，应于报告当年的6月30日前进行更正。更正前后的信息同时公示。',
    '本报告书所有信息项均为必填项，如果该项内容确无信息，请填写"无"。',
  ],
}

/* ══════════════════════════════════════════════════════════════
   24 个信息项分组
   ══════════════════════════════════════════════════════════════ */
export const GROUPS = [
  {
    id: 'g1', name: '企业基本信息', table: false,
    fields: [
      { code: 'ANCHEYEAR', name: '报告年度', stdName: '报告年度', type: 'select', options: ['2025年度', '2024年度', '2023年度'], auto: 'auto-editable', verify: '按年报年份接口获取' },
      { code: 'ENTNAME', name: '企业名称', stdName: '企业名称', type: 'text', auto: 'auto-editable', verify: '取自登录主体' },
      { code: 'UNISCID', name: '统一社会信用代码/注册号', stdName: '统一社会信用代码/注册号', type: 'text', auto: 'auto-editable' },
      { code: 'ADDR', name: '企业通讯地址', stdName: '企业通讯地址', type: 'text' },
      { code: 'POSTALCODE', name: '邮政编码', stdName: '邮政编码', type: 'text', verify: '邮政编码标准格式' },
      { code: 'TEL', name: '企业联系电话', stdName: '企业联系电话', type: 'text', verify: '手机号码或座机标准格式' },
      { code: 'EMAIL', name: '电子邮箱', stdName: '电子邮箱', type: 'text', verify: '电子邮箱标准格式' },
      { code: 'BUSST', name: '企业经营状态', stdName: '企业经营状态', type: 'select', options: [{ label: '开业', value: '1' }, { label: '歇业', value: '4' }, { label: '清算', value: '5' }] },
      { code: 'HOLDINGSMSG', name: '企业控股情况', stdName: '企业控股情况', type: 'select', options: [{ label: '国有控股', value: '1' }, { label: '集体控股', value: '2' }, { label: '私人控股', value: '3' }, { label: '港澳台商控股', value: '4' }, { label: '外商控股', value: '5' }, { label: '其他', value: '9' }] },
      { code: 'HOLDINGSMSGDIS', name: '企业控股情况是否公示', stdName: '企业控股情况是否公示', type: 'radio', options: PUB, public: true },
      { code: 'MAINBUSIACT', name: '企业主营业务活动', stdName: '企业主营业务活动', type: 'textarea' },
      { code: 'EMPNUM', name: '从业人数', stdName: '从业人数', type: 'number' },
      { code: 'EMPNUMDIS', name: '从业人数是否公示', stdName: '从业人数是否公示', type: 'radio', options: PUB, public: true },
      { code: 'WOMEMPNUM', name: '(其中女性从业人数)', stdName: '(其中女性从业人数)', type: 'number' },
      { code: 'WOMEMPNUMDIS', name: '(其中女性从业人数)是否公示', stdName: '(其中女性从业人数)是否公示', type: 'radio', options: PUB, public: true },
      { code: 'hasFwarnnt', name: '是否有对外担保', stdName: '是否有对外担保', type: 'select', options: YES_NO, logic: '选"是"时显示"对外担保信息"表' },
      { code: 'hasWebsite', name: '是否有网站或网店', stdName: '是否有网站或网店', type: 'select', options: YES_NO, logic: '选"是"时显示"网站或网店信息"表' },
      { code: 'ifStocktrans', name: '本年度是否发生股东股权转让', stdName: '本年度是否发生股东股权转让', type: 'select', options: YES_NO, logic: '选"是"时显示"股权变更信息"表' },
      { code: 'ifInvest', name: '是否有投资信息或购买其他公司股权', stdName: '是否有投资信息或购买其他公司股权', type: 'select', options: YES_NO, logic: '选"是"时显示"对外投资信息"表' },
    ],
  },
  {
    id: 'g2', name: '企业基本信息（分支机构）', table: false,
    fields: [
      { code: 'BR_ANCHEYEAR', name: '报告年度', stdName: '报告年度', type: 'select', options: ['2025年度', '2024年度', '2023年度'], auto: 'auto-editable' },
      { code: 'BR_ENTNAME', name: '企业名称', stdName: '企业名称', type: 'text', auto: 'auto-editable' },
      { code: 'BR_UNISCID', name: '统一社会信用代码/注册号', stdName: '统一社会信用代码/注册号', type: 'text', auto: 'auto-editable' },
      { code: 'DEPENDENTENTNAME', name: '隶属企业名称', stdName: '隶属企业名称', type: 'text', auto: 'auto-editable' },
      { code: 'DEPENDENTENTUNISCID', name: '隶属企业名称统一社会信用代码/注册号', stdName: '隶属企业名称统一社会信用代码/注册号', type: 'text', auto: 'auto-editable' },
      { code: 'BR_ADDR', name: '企业通讯地址', stdName: '企业通讯地址', type: 'text' },
      { code: 'BR_POSTALCODE', name: '邮政编码', stdName: '邮政编码', type: 'text', verify: '邮政编码标准格式' },
      { code: 'BR_TEL', name: '企业联系电话', stdName: '企业联系电话', type: 'text', verify: '手机号码或座机标准格式' },
      { code: 'BR_EMAIL', name: '电子邮箱', stdName: '电子邮箱', type: 'text', verify: '电子邮箱标准格式' },
      { code: 'BR_BUSST', name: '企业经营状态', stdName: '企业经营状态', type: 'select', options: [{ label: '开业', value: '1' }, { label: '歇业', value: '4' }, { label: '清算', value: '5' }] },
      { code: 'BR_MAINBUSIACT', name: '企业主营业务活动', stdName: '企业主营业务活动', type: 'textarea' },
      { code: 'BR_EMPNUM', name: '从业人数', stdName: '从业人数', type: 'number' },
      { code: 'BR_EMPNUMDIS', name: '从业人数是否公示', stdName: '从业人数是否公示', type: 'radio', options: PUB, public: true },
      { code: 'BR_WOMEMPNUM', name: '(其中女性从业人数)', stdName: '(其中女性从业人数)', type: 'number' },
      { code: 'BR_WOMEMPNUMDIS', name: '(其中女性从业人数)是否公示', stdName: '(其中女性从业人数)是否公示', type: 'radio', options: PUB, public: true },
      { code: 'BR_hasFwarnnt', name: '是否有对外担保', stdName: '是否有对外担保', type: 'select', options: YES_NO, logic: '选"是"时显示"对外担保信息"表' },
      { code: 'BR_hasWebsite', name: '是否有网站或网店', stdName: '是否有网站或网店', type: 'select', options: YES_NO, logic: '选"是"时显示"网站或网店信息"表' },
    ],
  },
  {
    id: 'g3', name: '基本信息（农民专业合作社）', table: false,
    fields: [
      { code: 'CO_ANCHEYEAR', name: '报告年度', stdName: '报告年度', type: 'select', options: ['2025年度', '2024年度', '2023年度'], auto: 'auto-editable' },
      { code: 'CO_ENTNAME', name: '名称', stdName: '名称', type: 'text', auto: 'auto-editable' },
      { code: 'CO_UNISCID', name: '统一社会信用代码/注册号', stdName: '统一社会信用代码/注册号', type: 'text', auto: 'auto-editable' },
      { code: 'CO_TEL', name: '企业联系电话', stdName: '企业联系电话', type: 'text', verify: '手机号码或座机标准格式' },
      { code: 'CO_EMAIL', name: '电子邮箱', stdName: '电子邮箱', type: 'text', verify: '电子邮箱标准格式' },
      { code: 'CO_ADDR', name: '企业通讯地址', stdName: '企业通讯地址', type: 'text' },
      { code: 'CO_BUSST', name: '企业经营状态', stdName: '企业经营状态', type: 'select', options: [{ label: '开业', value: '1' }, { label: '歇业', value: '4' }, { label: '清算', value: '5' }] },
      { code: 'CO_MAINBUSIACT', name: '企业主营业务活动', stdName: '企业主营业务活动', type: 'textarea' },
      { code: 'MEMNUM', name: '成员人数', stdName: '成员人数', type: 'number' },
      { code: 'FARNUM', name: '其中农民人数', stdName: '其中农民人数', type: 'number' },
      { code: 'ANNNEWMEMNUM', name: '本年度新增', stdName: '本年度新增', type: 'number' },
      { code: 'ANNREDMEMNUM', name: '本年度退出', stdName: '本年度退出', type: 'number' },
      { code: 'CO_EMPNUM', name: '从业人数', stdName: '从业人数', type: 'number' },
      { code: 'CO_EMPNUMDIS', name: '从业人数是否公示', stdName: '从业人数是否公示', type: 'radio', options: PUB, public: true },
      { code: 'CO_WOMEMPNUM', name: '(其中女性从业人数)', stdName: '(其中女性从业人数)', type: 'number' },
      { code: 'CO_WOMEMPNUMDIS', name: '(其中女性从业人数)是否公示', stdName: '(其中女性从业人数)是否公示', type: 'radio', options: PUB, public: true },
      { code: 'CO_hasWebsite', name: '是否有网站或网店', stdName: '是否有网站或网店', type: 'select', options: YES_NO, logic: '选"是"时显示"网站或网店信息"表' },
    ],
  },
  {
    id: 'g4', name: '基本信息（个体户）', table: false,
    fields: [
      { code: 'IN_ANCHEYEAR', name: '报告年度', stdName: '报告年度', type: 'select', options: ['2025年度', '2024年度', '2023年度'], auto: 'auto-editable' },
      { code: 'IN_ENTNAME', name: '个体名称', stdName: '个体名称', type: 'text', auto: 'auto-editable' },
      { code: 'IN_UNISCID', name: '统一社会信用代码/注册号', stdName: '统一社会信用代码/注册号', type: 'text', auto: 'auto-editable' },
      { code: 'NAME', name: '经营者姓名', stdName: '经营者姓名', type: 'text', auto: 'auto-editable' },
      { code: 'IN_TEL', name: '联系电话', stdName: '联系电话', type: 'text', verify: '手机号码或座机标准格式' },
      { code: 'FUNDAM', name: '资金数额（万元）', stdName: '资金数额', type: 'number', unit: '万元' },
      { code: 'IN_EMPNUM', name: '从业人数', stdName: '从业人数', type: 'number' },
      { code: 'IN_hasWebsite', name: '是否有网站或网店', stdName: '是否有网站或网店', type: 'select', options: YES_NO, logic: '选"是"时显示"网站或网店信息"表' },
    ],
  },
  {
    id: 'g5', name: '从业人数（其中）（不公示信息）', table: false,
    fields: [
      { code: 'COLGRANUM', name: '其中高校毕业生人数：经营者', stdName: '其中高校毕业生人数(经营者)', type: 'number' },
      { code: 'COLEMPLNUM', name: '雇工', stdName: '其中高校毕业生人数(雇工)', type: 'number' },
      { code: 'RETSOLNUM', name: '其中退役士兵人数：经营者', stdName: '其中退役士兵人数(经营者)', type: 'number' },
      { code: 'RETEMPLNUM', name: '雇工', stdName: '其中退役士兵人数(雇工)', type: 'number' },
      { code: 'DISPERNUM', name: '其中残疾人人数：经营者', stdName: '其中残疾人人数(经营者)', type: 'number' },
      { code: 'DISEMPLNUM', name: '雇工', stdName: '其中残疾人人数(雇工)', type: 'number' },
      { code: 'UNENUM', name: '其中失业人员再就业人数：经营者', stdName: '其中失业人员再就业人数(经营者)', type: 'number' },
      { code: 'UNEEMPLNUM', name: '雇工', stdName: '其中失业人员再就业人数(雇工)', type: 'number' },
    ],
  },
  {
    id: 'g6', name: '股东及出资信息', table: true,
    fields: [
      { code: 'INVNAME', name: '股东（发起人）姓名或名称', stdName: '股东/发起人名称', type: 'text' },
      { code: 'LISUBCONAM', name: '认缴出资额', stdName: '累计认缴额', type: 'number', unit: '万元' },
      { code: 'SUBCONDATE', name: '认缴出资时间', stdName: '认缴出资日期', type: 'date' },
      { code: 'SUBCONFORM', name: '认缴出资方式', stdName: '认缴出资方式', type: 'multiple', options: [{ label: '货币', value: '1' }, { label: '实物', value: '2' }, { label: '知识产权', value: '3' }, { label: '债权', value: '4' }, { label: '土地使用权', value: '6' }, { label: '股权', value: '7' }, { label: '劳务', value: '8' }, { label: '其他', value: '9' }] },
      { code: 'LIACCONAM', name: '实缴出资额', stdName: '累计实缴额', type: 'number', unit: '万元' },
      { code: 'ACCONDATE', name: '实缴出资时间', stdName: '实缴出资日期', type: 'date' },
      { code: 'ACCONFORM', name: '实缴出资方式', stdName: '实缴出资方式', type: 'multiple', options: [{ label: '货币', value: '1' }, { label: '实物', value: '2' }, { label: '知识产权', value: '3' }, { label: '债权', value: '4' }, { label: '土地使用权', value: '6' }, { label: '股权', value: '7' }, { label: '劳务', value: '8' }, { label: '其他', value: '9' }] },
    ],
  },
  {
    id: 'g7', name: '网站或网店信息', table: true,
    fields: [
      { code: 'WEBTYPE', name: '类型', stdName: '网站网店类型', type: 'select', options: [{ label: '网站', value: '1' }, { label: '网店', value: '2' }] },
      { code: 'WEBSITNAME', name: '名称', stdName: '网站（网店）名称', type: 'text' },
      { code: 'WEBSITE', name: '网址', stdName: '网站（网店）网址', type: 'text', verify: '网址格式' },
    ],
  },
  {
    id: 'g8', name: '对外担保信息', table: true,
    fields: [
      { code: 'MORE', name: '债权人', stdName: '债权人', type: 'text' },
      { code: 'MORTGAGOR', name: '债务人', stdName: '债务人', type: 'text' },
      { code: 'PRICLASECKIND', name: '主债权种类', stdName: '主债权种类', type: 'select', options: [{ label: '合同', value: '1' }, { label: '其他', value: '2' }] },
      { code: 'PRICLASECAM', name: '主债权数额', stdName: '主债权数额', type: 'number', unit: '万元' },
      { code: 'PEFPERFORM', name: '履行债务的期限自', stdName: '履行债务的期限自', type: 'date' },
      { code: 'PEFPERTO', name: '履行债务的期限至', stdName: '履行债务的期限至', type: 'date' },
      { code: 'GUARANPERIOD', name: '保证的期间', stdName: '保证的期间', type: 'select', options: [{ label: '期限', value: '1' }, { label: '未约定', value: '2' }] },
      { code: 'GATYPE', name: '保证的方式', stdName: '保证的方式', type: 'select', options: [{ label: '一般保证', value: '1' }, { label: '连带保证', value: '2' }, { label: '未约定', value: '3' }] },
      { code: 'MOREDIS', name: '是否公示', stdName: '对外担保是否公示', type: 'radio', options: PUB, public: true },
    ],
  },
  {
    id: 'g9', name: '股权变更信息', table: true,
    fields: [
      { code: 'INV', name: '股东名称', stdName: '股东名称', type: 'text' },
      { code: 'TRANSAMPR', name: '转让前股权比例', stdName: '转让前股权比例', type: 'number', unit: '%' },
      { code: 'TRANSAMAFT', name: '转让后股权比例', stdName: '转让后股权比例', type: 'number', unit: '%' },
      { code: 'ALTDATE', name: '股权变更日期', stdName: '股权变更日期', type: 'date' },
    ],
  },
  {
    id: 'g10', name: '对外投资信息', table: true,
    fields: [
      { code: 'INV_ENTNAME', name: '投资设立企业或购买股权企业名称', stdName: '所投资企业名称', type: 'text' },
      { code: 'INV_UNISCID', name: '注册号/统一社会信用代码', stdName: '所投资企业统一社会信用代码/注册号', type: 'text' },
    ],
  },
  {
    id: 'g11', name: '资产状况信息', table: true,
    fields: [
      { code: 'ASSGRO', name: '资产总额', stdName: '资产总额', type: 'number', unit: '万元' },
      { code: 'ASSGRODIS', name: '是否公示', stdName: '资产总额是否公示', type: 'radio', options: PUB, public: true },
      { code: 'LIAGRO', name: '负债总额', stdName: '负债总额', type: 'number', unit: '万元' },
      { code: 'LIAGRODIS', name: '是否公示', stdName: '负债总额是否公示', type: 'radio', options: PUB, public: true },
      { code: 'VENDINC', name: '营业总收入', stdName: '营业总收入', type: 'number', unit: '万元' },
      { code: 'VENDINCDIS', name: '是否公示', stdName: '营业总收入是否公示', type: 'radio', options: PUB, public: true },
      { code: 'MAIBUSINC', name: '其中主营业务收入', stdName: '其中主营业务收入', type: 'number', unit: '万元' },
      { code: 'MAIBUSINCDIS', name: '是否公示', stdName: '其中主营业务收入是否公示', type: 'radio', options: PUB, public: true },
      { code: 'PROGRO', name: '利润总额', stdName: '利润总额', type: 'number', unit: '万元' },
      { code: 'PROGRODIS', name: '是否公示', stdName: '利润总额是否公示', type: 'radio', options: PUB, public: true },
      { code: 'NETINC', name: '净利润', stdName: '净利润', type: 'number', unit: '万元' },
      { code: 'NETINCDIS', name: '是否公示', stdName: '净利润是否公示', type: 'radio', options: PUB, public: true },
      { code: 'RATGRO', name: '纳税总额', stdName: '纳税总额', type: 'number', unit: '万元' },
      { code: 'RATGRODIS', name: '是否公示', stdName: '纳税总额是否公示', type: 'radio', options: PUB, public: true },
      { code: 'TOTEQU', name: '所有者权益合计', stdName: '所有者权益合计', type: 'number', unit: '万元' },
      { code: 'TOTEQUDIS', name: '是否公示', stdName: '所有者权益合计是否公示', type: 'radio', options: PUB, public: true },
    ],
  },
  {
    id: 'g12', name: '生产经营状况信息（分支机构）', table: false,
    fields: [
      { code: 'BR_MAIBUSINC', name: '主营业务收入', stdName: '其中主营业务收入', type: 'number', unit: '万元' },
      { code: 'BR_MAIBUSINCDIS', name: '是否公示', stdName: '其中主营业务收入是否公示', type: 'radio', options: PUB, public: true },
      { code: 'BR_RATGRO', name: '纳税总额', stdName: '纳税总额', type: 'number', unit: '万元' },
      { code: 'BR_RATGRODIS', name: '是否公示', stdName: '纳税总额是否公示', type: 'radio', options: PUB, public: true },
      { code: 'BR_NETINC', name: '净利润', stdName: '净利润', type: 'number', unit: '万元' },
      { code: 'BR_NETINCDIS', name: '是否公示', stdName: '净利润是否公示', type: 'radio', options: PUB, public: true },
    ],
  },
  {
    id: 'g13', name: '资产状况信息（个体户）', table: false,
    fields: [
      { code: 'IN_VENDINC', name: '营业额或营业收入', stdName: '营业额或营业收入', type: 'number', unit: '万元' },
      { code: 'IN_VENDINCDIS', name: '营业额或营业收入是否公示', stdName: '营业额或营业收入是否公示', type: 'radio', options: PUB, public: true },
      { code: 'IN_RATGRO', name: '纳税总额', stdName: '纳税总额', type: 'number', unit: '万元', note: '源表英文名对应 RATGRO，展示名与中文名存在映射差异' },
      { code: 'IN_RATGRODIS', name: '纳税总额是否公示', stdName: '纳税总额是否公示', type: 'radio', options: PUB, public: true },
    ],
  },
  {
    id: 'g14', name: '资产状况信息（农民专业合作社）', table: false,
    fields: [
      { code: 'PRIYEASALES', name: '销售额或营业收入', stdName: '销售额或营业收入', type: 'number', unit: '万元' },
      { code: 'PRIYEASALESDIS', name: '销售额或营业收入是否公示', stdName: '销售额或营业收入是否公示', type: 'radio', options: PUB, public: true },
      { code: 'PRIYEAPROFIT', name: '盈余总额', stdName: '盈余总额', type: 'number', unit: '万元' },
      { code: 'PRIYEAPROFITDIS', name: '盈余总额是否公示', stdName: '盈余总额是否公示', type: 'radio', options: PUB, public: true },
      { code: 'PRIYEASUB', name: '获得政府扶持资金、补助', stdName: '获得政府扶持资金、补助', type: 'number', unit: '万元' },
      { code: 'PRIYEASUBDIS', name: '获得政府扶持资金、补助是否公示', stdName: '获得政府扶持资金、补助是否公示', type: 'radio', options: PUB, public: true },
      { code: 'CO_RATGRO', name: '纳税金额', stdName: '纳税金额', type: 'number', unit: '万元' },
      { code: 'CO_RATGRODIS', name: '纳税金额是否公示', stdName: '纳税金额是否公示', type: 'radio', options: PUB, public: true },
      { code: 'PRIYEALOAN', name: '金融贷款', stdName: '金融贷款', type: 'number', unit: '万元' },
      { code: 'PRIYEALOANDIS', name: '金融贷款是否公示', stdName: '金融贷款是否公示', type: 'radio', options: PUB, public: true },
    ],
  },
  {
    id: 'g15', name: '分支机构信息', table: true,
    fields: [
      { code: 'BRNAME', name: '分支机构名称', stdName: '名称', type: 'text' },
      { code: 'BRUNISCID', name: '分支机构统一社会信用代码/注册号', stdName: '统一社会信用代码/注册号', type: 'text' },
    ],
  },
  {
    id: 'g16', name: '行政许可信息', table: true,
    fields: [
      { code: 'LICNAME', name: '许可文件名称', stdName: '许可文件名称', type: 'text' },
      { code: 'VALTO', name: '有效期至', stdName: '有效期至', type: 'date' },
    ],
  },
  {
    id: 'g17', name: '逾期尚未支付合同情况（大型企业）', table: false,
    trigger: { type: 'enterprise-scale', value: 'large', label: '仅大型企业填报' },
    fields: [
      { code: 'ISODSMEPAY', name: '是否存在《保障中小企业款项支付条例》（国务院令第728号）规定的逾期尚未支付中小企业款项的情形', stdName: '是否存在逾期未支付情形', type: 'select', options: YES_NO },
      { code: 'ODSMEPAYCONNUM', name: '逾期尚未支付中小企业款项的合同数量', stdName: '逾期合同数量', type: 'number' },
      { code: 'ODSMEPAYCONAM', name: '逾期尚未支付中小企业款项的合同金额', stdName: '逾期合同金额', type: 'number', unit: '万元' },
      { code: 'FILINSTR', name: '填报说明', stdName: '填报说明', type: 'textarea' },
    ],
  },
  {
    id: 'g18', name: '特种设备信息', table: false,
    fields: [
      { code: 'SPEEQUIPMENTUSAGE', name: '办理使用登记特种设备总台（套）数', stdName: '办理使用登记特种设备总台（套）数', type: 'number', unit: '台（套数）' },
      { code: 'SPEEQUIPMENTVALID', name: '检验有效期内特种设备总台（套）数', stdName: '检验有效期内特种设备总台（套）数', type: 'number', unit: '台（套数）' },
    ],
  },
  {
    id: 'g19', name: '疫苗生产许可证（自动关联）', table: true,
    trigger: { type: 'auto-license', label: '年报预检接口自动带出，企业确认后公示' },
    fields: [
      { code: 'VAC_LICNAME', name: '许可证名称', stdName: '许可证名称', type: 'text', auto: 'auto-editable' },
      { code: 'VAC_LICNO', name: '许可证编号', stdName: '许可编号', type: 'text', auto: 'auto-editable' },
      { code: 'VAC_VALFROM', name: '有效期自', stdName: '有效期自', type: 'date', auto: 'auto-editable' },
      { code: 'VAC_VALTO', name: '有效期至', stdName: '有效期至', type: 'date', auto: 'auto-editable' },
    ],
  },
  {
    id: 'g20', name: '充装单位许可证（自动关联）', table: true,
    trigger: { type: 'auto-license', label: '年报预检接口自动带出，企业确认后公示' },
    fields: [
      { code: 'FIL_LICNAME', name: '许可证名称', stdName: '许可证名称', type: 'text', auto: 'auto-editable' },
      { code: 'FIL_LICNO', name: '许可证编号', stdName: '许可编号', type: 'text', auto: 'auto-editable' },
      { code: 'FIL_VALFROM', name: '有效期自', stdName: '有效期自', type: 'date', auto: 'auto-editable' },
      { code: 'FIL_VALTO', name: '有效期至', stdName: '有效期至', type: 'date', auto: 'auto-editable' },
    ],
  },
  {
    id: 'g21', name: '特种设备生产许可证（自动关联）', table: true,
    trigger: { type: 'auto-license', label: '年报预检接口自动带出，企业确认后公示' },
    fields: [
      { code: 'SP_LICNAME', name: '许可证名称', stdName: '许可证名称', type: 'text', auto: 'auto-editable' },
      { code: 'SP_LICNO', name: '许可证编号', stdName: '许可编号', type: 'text', auto: 'auto-editable' },
      { code: 'SP_VALFROM', name: '有效期自', stdName: '有效期自', type: 'date', auto: 'auto-editable' },
      { code: 'SP_VALTO', name: '有效期至', stdName: '有效期至', type: 'date', auto: 'auto-editable' },
    ],
  },
  {
    id: 'g22', name: '党建信息', table: false,
    fields: [
      { code: 'estPartyFlag', name: '是否建立党组织', stdName: '是否建立党组织', type: 'select', options: YES_NO, logic: '选"否"填拟组建项；选"是"填已建组织项' },
      { code: 'leaderSign', name: '法定代表人是否党员', stdName: '法定代表人是否党员', type: 'select', options: YES_NO },
      { code: 'leaderSecretarySign', name: '法定代表人是否党组织书记', stdName: '法定代表人是否党组织书记', type: 'select', options: YES_NO },
      { code: 'partyNum', name: '党员（预备党员）人数', stdName: '党员人数（含预备党员）', type: 'number', verify: '党员人数小于从业人数' },
      { code: 'estPartyTime', name: '党组织拟组建时间', stdName: '党组织拟组建时间', type: 'date', logic: 'estPartyFlag = 0 时填报' },
      { code: 'organType', name: '党组织拟建制情况', stdName: '党组织拟建制情况', type: 'select', options: [{ label: '党委', value: '1' }, { label: '党总支', value: '2' }, { label: '党支部', value: '3' }, { label: '未成立', value: '4' }], logic: 'estPartyFlag = 0 时填报' },
      { code: 'formType', name: '党组织拟组建方式', stdName: '党组织拟组建方式', type: 'select', options: [{ label: '单独组建', value: '1' }, { label: '联合组建', value: '2' }, { label: '其他', value: '9' }], logic: 'estPartyFlag = 0 时填报' },
      { code: 'partyOrganizationName', name: '党组织名称', stdName: '党组织名称', type: 'text', logic: 'estPartyFlag = 1 时填报' },
      { code: 'partyOrganizationCode', name: '党组织代码', stdName: '党组织代码', type: 'text', logic: 'estPartyFlag = 1 时填报' },
      { code: 'partyOwner', name: '党组织主管/隶属单位', stdName: '党组织主管/隶属单位', type: 'select', options: [{ label: '组织部', value: '1' }, { label: '工商联/非公党委', value: '2' }, { label: '工商局/个私协会', value: '3' }, { label: '其它', value: '4' }], logic: 'estPartyFlag = 1 时填报' },
      { code: 'affiUnitUniScid', name: '党组织主管/隶属单位统一社会信用代码', stdName: '党组织主管/隶属单位统一社会信用代码', type: 'text', logic: 'estPartyFlag = 1 时填报' },
      { code: 'partyLeaderName', name: '党组织建制负责人姓名', stdName: '党组织建制负责人姓名', type: 'text', logic: 'estPartyFlag = 1 时填报' },
      { code: 'party_email', name: '电子邮箱', stdName: '电子邮箱', type: 'text', verify: '电子邮箱标准格式', logic: 'estPartyFlag = 1 时填报' },
      { code: 'party_telephone', name: '办公电话', stdName: '办公电话', type: 'text', verify: '手机号码或座机标准格式', logic: 'estPartyFlag = 1 时填报' },
      { code: 'party_mobile', name: '手机', stdName: '手机', type: 'text', verify: '手机号码或座机标准格式', logic: 'estPartyFlag = 1 时填报' },
      { code: 'partyOwner2', name: '党组织主管/隶属单位（明细）', stdName: '党组织主管/隶属单位', type: 'text', logic: 'estPartyFlag = 1 时填报' },
      { code: 'partyOrganType', name: '党组织建制情况', stdName: '党组织建制情况', type: 'select', options: [{ label: '党委', value: '1' }, { label: '党总支', value: '2' }, { label: '党支部', value: '3' }, { label: '未成立', value: '4' }], logic: 'estPartyFlag = 1 时填报' },
      { code: 'partyFormType', name: '党组织组建方式', stdName: '党组织组建方式', type: 'select', options: [{ label: '单独组建', value: '1' }, { label: '联合组建', value: '2' }, { label: '其他', value: '9' }], logic: 'estPartyFlag = 1 时填报' },
      { code: 'annlPartyNum', name: '本年度发展新党员', stdName: '本年度发展新党员', type: 'number', logic: 'estPartyFlag = 1 时填报' },
      { code: 'partyEstTime', name: '党组织组建时间', stdName: '党组织组建时间', type: 'date', logic: 'estPartyFlag = 1 时填报' },
    ],
  },
  {
    id: 'g23', name: '团建信息', table: false,
    fields: [
      { code: 'estLeagueFlag', name: '是否建立团组织', stdName: '是否建立团组织', type: 'select', options: YES_NO, logic: '选"否"填拟组建项；选"是"填已建组织项' },
      { code: 'leagueNum', name: '团员人数（含预备团员）', stdName: '团员人数（含预备团员）', type: 'number' },
      { code: 'annlLeagueNum', name: '35岁以下青年人数', stdName: '35岁以下青年人数', type: 'number' },
      { code: 'leagueOrganTypePlan', name: '团组织拟建制情况', stdName: '团组织拟建制情况', type: 'select', options: [{ label: '团委', value: '1' }, { label: '团总支', value: '2' }, { label: '团支部', value: '3' }, { label: '未成立', value: '4' }], logic: 'estLeagueFlag = 0 时填报' },
      { code: 'leagueFormTypePlan', name: '团组织拟组建方式', stdName: '团组织拟组建方式', type: 'select', options: [{ label: '单独组建', value: '1' }, { label: '联合组建', value: '2' }, { label: '其他', value: '9' }], logic: 'estLeagueFlag = 0 时填报' },
      { code: 'leagueOrganType', name: '团组织建制情况', stdName: '团组织建制情况', type: 'select', options: [{ label: '团委', value: '1' }, { label: '团总支', value: '2' }, { label: '团支部', value: '3' }, { label: '未成立', value: '4' }], logic: 'estLeagueFlag = 1 时填报' },
      { code: 'leagueFormType', name: '团组织组建方式', stdName: '团组织组建方式', type: 'select', options: [{ label: '单独组建', value: '1' }, { label: '联合组建', value: '2' }, { label: '其他', value: '9' }], logic: 'estLeagueFlag = 1 时填报' },
      { code: 'estLeagueTime', name: '团组织组建时间', stdName: '团组织组建时间', type: 'date', logic: 'estLeagueFlag = 1 时填报' },
      { code: 'leagueOwner', name: '团组织主管/隶属单位', stdName: '团组织主管/隶属单位', type: 'select', options: [{ label: '组织部', value: '1' }, { label: '工商联/非公党委', value: '2' }, { label: '工商局/个私协会', value: '3' }, { label: '其它', value: '4' }], logic: 'estLeagueFlag = 1 时填报' },
      { code: 'leagueLeaderName', name: '团组织负责人姓名', stdName: '团组织负责人姓名', type: 'text', logic: 'estLeagueFlag = 1 时填报' },
      { code: 'sex', name: '团组织负责人性别', stdName: '性别', type: 'select', options: [{ label: '男', value: '1' }, { label: '女', value: '2' }], logic: 'estLeagueFlag = 1 时填报' },
      { code: 'league_telephone', name: '团组织负责人办公电话', stdName: '办公电话', type: 'text', verify: '手机号码或座机标准格式', logic: 'estLeagueFlag = 1 时填报' },
      { code: 'league_mobile', name: '团组织负责人手机', stdName: '手机', type: 'text', verify: '手机号码或座机标准格式', logic: 'estLeagueFlag = 1 时填报' },
    ],
  },
  {
    id: 'g24', name: '工业产品生产许可证年度自查报告', table: false,
    trigger: { type: 'industrial-license', label: '仅工业产品生产许可证获证企业填报' },
    fields: [
      { code: 'licName', name: '许可证名称', stdName: '许可证名称', type: 'text', auto: 'auto-locked' },
      { code: 'licNo', name: '许可证编号', stdName: '许可证编号', type: 'text', auto: 'auto-locked' },
      { code: 'valFrom', name: '有效期自', stdName: '有效期自', type: 'text', auto: 'auto-locked' },
      { code: 'valTo', name: '有效期至', stdName: '有效期至', type: 'text', auto: 'auto-locked' },
      { code: 'maintainSituation', name: '取得生产许可规定条件的保持情况', stdName: '取得生产许可规定条件的保持情况', type: 'textarea' },
      { code: 'maintainSituationSign', name: '是否公示', stdName: '保持情况是否公示', type: 'radio', options: PUB, public: true },
      { code: 'addressSituation', name: '企业名称、住所、生产地址等变化情况', stdName: '企业名称、住所、生产地址等变化情况', type: 'textarea' },
      { code: 'addressSituationSign', name: '是否公示', stdName: '变化情况是否公示', type: 'radio', options: PUB, public: true },
      { code: 'productionSituation', name: '企业生产状况及产品变化情况', stdName: '企业生产状况及产品变化情况', type: 'textarea' },
      { code: 'productionSituationSign', name: '是否公示', stdName: '生产状况是否公示', type: 'radio', options: PUB, public: true },
      { code: 'licenceSituation', name: '生产许可证证书、标志和编号使用情况', stdName: '生产许可证证书、标志和编号使用情况', type: 'textarea' },
      { code: 'licenceSituationSign', name: '是否公示', stdName: '证书使用情况是否公示', type: 'radio', options: PUB, public: true },
      { code: 'superviseSituation', name: '行政机关对产品质量的监督检查情况', stdName: '行政机关对产品质量的监督检查情况', type: 'textarea' },
      { code: 'superviseSituationSign', name: '是否公示', stdName: '监督检查情况是否公示', type: 'radio', options: PUB, public: true },
      { code: 'otherSituation', name: '企业应当说明的其他情况', stdName: '企业应当说明的其他情况', type: 'textarea' },
      { code: 'otherSituationSign', name: '是否公示', stdName: '其他情况是否公示', type: 'radio', options: PUB, public: true },
    ],
  },
]

/* ══════════════════════════════════════════════════════════════
   8 类经营主体 → 应填分组（用户须知 F15–F22）
   optional: 该分组为"可选填"；required: 必填
   ══════════════════════════════════════════════════════════════ */
export const TYPE_GROUP_RULES = {
  private_company: [
    { id: 'g1', mode: 'required' }, { id: 'g5', mode: 'required' }, { id: 'g6', mode: 'required' },
    { id: 'g7', mode: 'optional' }, { id: 'g9', mode: 'optional' }, { id: 'g10', mode: 'optional' },
    { id: 'g11', mode: 'required' }, { id: 'g8', mode: 'optional' }, { id: 'g18', mode: 'required' },
    { id: 'g22', mode: 'required' }, { id: 'g23', mode: 'required' },
  ],
  nonprivate_company: [
    { id: 'g1', mode: 'required' }, { id: 'g6', mode: 'required' },
    { id: 'g7', mode: 'optional' }, { id: 'g9', mode: 'optional' }, { id: 'g10', mode: 'optional' },
    { id: 'g11', mode: 'required' }, { id: 'g8', mode: 'optional' }, { id: 'g18', mode: 'required' },
  ],
  private_other: [
    { id: 'g1', mode: 'required' }, { id: 'g5', mode: 'required' },
    { id: 'g7', mode: 'optional' }, { id: 'g10', mode: 'optional' },
    { id: 'g11', mode: 'required' }, { id: 'g8', mode: 'required' }, { id: 'g18', mode: 'required' },
    { id: 'g22', mode: 'required' }, { id: 'g23', mode: 'required' },
  ],
  nonprivate_other: [
    { id: 'g1', mode: 'required' }, { id: 'g7', mode: 'optional' }, { id: 'g10', mode: 'optional' },
    { id: 'g11', mode: 'required' }, { id: 'g8', mode: 'optional' }, { id: 'g18', mode: 'required' },
  ],
  private_branch: [
    { id: 'g2', mode: 'required' }, { id: 'g5', mode: 'required' },
    { id: 'g7', mode: 'optional' }, { id: 'g12', mode: 'required' }, { id: 'g8', mode: 'optional' },
    { id: 'g18', mode: 'required' }, { id: 'g22', mode: 'required' }, { id: 'g23', mode: 'required' },
  ],
  nonprivate_branch: [
    { id: 'g2', mode: 'required' }, { id: 'g7', mode: 'required' }, { id: 'g12', mode: 'required' },
    { id: 'g8', mode: 'required' }, { id: 'g18', mode: 'required' },
  ],
  cooperative: [
    { id: 'g3', mode: 'required' }, { id: 'g7', mode: 'optional' }, { id: 'g16', mode: 'required' },
    { id: 'g15', mode: 'required' }, { id: 'g14', mode: 'required' }, { id: 'g18', mode: 'required' },
  ],
  individual: [
    { id: 'g4', mode: 'required' }, { id: 'g5', mode: 'required' }, { id: 'g13', mode: 'required' },
    { id: 'g7', mode: 'optional' }, { id: 'g22', mode: 'required' }, { id: 'g23', mode: 'required' },
  ],
}

/** 附加触发规则（用户须知 流程2/3/4、海关、外资、税务） */
export const EXTRA_RULES = [
  { id: 'large-enterprise', groupId: 'g17', label: '大型企业', desc: '还需填报逾期尚未支付中小企业款项相关信息' },
  { id: 'vaccine-license', groupId: 'g19', label: '疫苗生产许可证', desc: '年报预检自动关联，企业确认后公示' },
  { id: 'filling-license', groupId: 'g20', label: '充装单位许可证', desc: '年报预检自动关联，企业确认后公示' },
  { id: 'special-equipment-license', groupId: 'g21', label: '特种设备生产许可证', desc: '年报预检自动关联，企业确认后公示' },
  { id: 'industrial-product-license', groupId: 'g24', label: '工业产品生产许可证获证企业', desc: '需填报年度自查报告' },
  { id: 'customs', groupId: null, label: '海关管理企业', desc: '另填报关信息；有海关减免税监管货物的另填海关减免税监管货物（信息项表未列出，按海关年报要求补充）' },
  { id: 'foreign-invest', groupId: null, label: '外商投资企业（公司）', desc: '另填外商投资年度报告表 7 项（基本情况/投资者情况/经营情况/债权债务/进口设备减免税/资产负债/投资性公司子公司）' },
  { id: 'tax', groupId: null, label: '税务部门年报', desc: '按执行的不同财务会计制度准则填报相应税务报表' },
]

/** 条件显示：字段值 → 显示某分组（对应源文件逻辑关系说明） */
export const CONDITIONAL_GROUPS = [
  { field: 'hasFwarnnt', values: ['是', '1'], groupId: 'g8' },
  { field: 'hasWebsite', values: ['是', '1'], groupId: 'g7' },
  { field: 'ifStocktrans', values: ['是', '1'], groupId: 'g9' },
  { field: 'ifInvest', values: ['是', '1'], groupId: 'g10' },
  { field: 'BR_hasFwarnnt', values: ['是', '1'], groupId: 'g8' },
  { field: 'BR_hasWebsite', values: ['是', '1'], groupId: 'g7' },
  { field: 'CO_hasWebsite', values: ['是', '1'], groupId: 'g7' },
  { field: 'IN_hasWebsite', values: ['是', '1'], groupId: 'g7' },
]

/**
 * 按企业类型取得该主体应填的分组列表。
 * @param {string} typeKey  ENTERPRISE_TYPES 中的 key
 * @param {object} opts     { includeOptional, extraIds, values }
 */
export function groupsForType(typeKey, opts = {}) {
  const rules = TYPE_GROUP_RULES[typeKey] || TYPE_GROUP_RULES.private_company
  const { includeOptional = true, extraIds = [], values = {} } = opts
  const map = Object.fromEntries(GROUPS.map(g => [g.id, g]))
  const result = []

  for (const r of rules) {
    const g = map[r.id]
    if (!g) continue
    if (r.mode === 'optional' && !includeOptional) continue
    // 条件分组：由前置字段值控制
    const cond = CONDITIONAL_GROUPS.find(c => c.groupId === g.id)
    if (cond && rules.some(x => x.id === g.id)) {
      const v = values[cond.field]
      if (v === undefined || v === '' || !cond.values.includes(String(v))) continue
    }
    result.push({ ...g, mode: r.mode })
  }

  // 附加触发（大型企业 / 许可证 / 海关 / 外资 / 税务）
  for (const extra of EXTRA_RULES) {
    if (!extra.groupId || !extraIds.includes(extra.id)) continue
    const g = map[extra.groupId]
    if (g && !result.some(x => x.id === g.id)) {
      result.push({ ...g, mode: 'conditional', triggerLabel: extra.label })
    }
  }
  return result
}

/** 统计信息项总数（供演示页展示） */
export const TOTAL_FIELD_COUNT = GROUPS.reduce((n, g) => n + g.fields.length, 0)
export const TOTAL_GROUP_COUNT = GROUPS.length
