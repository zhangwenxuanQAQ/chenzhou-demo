/* ────────────────────────────────────────────────────────────────
   经营主体信用风险分类 · 统一演示数据口径
   辖区主体 14,860 户 · 应报 11,240 户 · 已报 8,706 户
   统计看板与查询清单共用同一份全量数据集，所有 KPI、分级分布、
   占比、报送进度、筛选结果均由数据集推导，保证口径完全一致。
   ──────────────────────────────────────────────────────────────── */

export const SCOPE = {
  total: 14860,          // 辖区经营主体
  shouldReport: 11240,   // 应报
  reported: 8706,        // 已报
  notReported: 2534,     // 未报（应报 - 已报）
  noNeedReport: 3620,    // 无需报送（辖区主体 - 应报）
  reportRate: Math.round(8706 / 11240 * 10000) / 100, // 77.46%
}

export const LEVELS = ['A', 'B', 'C', 'D']
export const LEVEL_LABEL = {
  A: 'A类 · 低风险', B: 'B类 · 一般风险', C: 'C类 · 较高风险', D: 'D类 · 高风险',
}
export const LEVEL_SHORT = { A: 'A类', B: 'B类', C: 'C类', D: 'D类' }
export const LEVEL_COLOR = { A: '#16a34a', B: '#0284c7', C: '#ea580c', D: '#dc2626' }
export const LEVEL_CLASS = { A: 'cr-risk-a', B: 'cr-risk-b', C: 'cr-risk-c', D: 'cr-risk-d' }
export const MEASURE = {
  A: '包容审慎监管', B: '常规监管', C: '重点监管', D: '严格监管',
}

/* 配额：合计必须严格等于 14,860 */
const LEVEL_QUOTA = [['A', 8916], ['B', 3715], ['C', 1486], ['D', 743]]              // 60/25/10/5 %
const TYPE_QUOTA = [['企业', 6240], ['个体工商户', 7430], ['农民专业合作社', 892], ['分支机构', 298]]
const REGION_QUOTA = [
  ['北湖区', 3120], ['苏仙区', 2480], ['资兴市', 1560], ['桂阳县', 1430],
  ['宜章县', 1210], ['永兴县', 1180], ['嘉禾县', 890], ['临武县', 830],
  ['汝城县', 760], ['桂东县', 620], ['安仁县', 780],
]
const REPORT_QUOTA = [['已按时公示', 8124], ['补报后公示', 582], ['未公示', 2534], ['无需报送', 3620]]
const REG_STATUS_QUOTA = [['存续（在营、开业、在册）', 14200], ['停业', 300], ['注销', 200], ['吊销', 160]]
const CLASS_STATUS_QUOTA = [['有效', 14000], ['待复核', 500], ['已调整', 260], ['已失效', 100]]
const SOURCE_QUOTA = [
  ['国家企业信用信息公示系统', 5200], ['省市场监管综合业务系统', 4100],
  ['“双随机、一公开”监管平台', 2600], ['12315投诉举报平台', 1760], ['信用中国', 1200],
]

/* 行业顺序与配额须与 backend/services/credit_risk.py 的 INDUSTRY_QUOTA 完全一致 */
const INDUSTRIES = [
  '批发和零售业', '居民服务、修理和其他服务业', '住宿和餐饮业', '农、林、牧、渔业',
  '制造业', '建筑业', '交通运输、仓储和邮政业',
  '信息传输、软件和信息技术服务业', '房地产业', '金融业',
]
const INDUSTRY_QUOTA = [
  ['批发和零售业', 3420], ['居民服务、修理和其他服务业', 2594],
  ['住宿和餐饮业', 1864], ['农、林、牧、渔业', 1420],
  ['制造业', 1362], ['建筑业', 1180],
  ['交通运输、仓储和邮政业', 980], ['信息传输、软件和信息技术服务业', 860],
  ['房地产业', 760], ['金融业', 420],
]
const NAME_PREFIX = [
  '鑫源', '华远', '鼎盛', '恒通', '绿源', '博远', '优味', '康宁', '润泽', '启明',
  '中蓝', '广发', '汇丰', '嘉禾', '龙泉', '天成', '顺风', '宏达', '新科', '万佳',
  '楚天', '湘南', '东江', '苏仙', '北湖', '福城', '林邑', '郴江', '仰天', '飞天山',
]
const NAME_BIZ = [
  '商贸', '科技', '制造', '餐饮', '物流', '建筑', '农业', '医疗器械', '文化传媒',
  '进出口', '食品', '电子', '建材', '服务', '实业', '供应链', '五金', '纺织',
]
const PERSONS = [
  '李建国', '王秀英', '张伟', '刘芳', '陈志强', '杨丽', '赵磊', '黄敏',
  '周勇', '吴静', '徐鹏', '孙娟', '胡建军', '朱婷', '高翔', '何萍',
]
const INSPECT_RESULTS = ['未发现问题', '发现问题已责令改正', '发现问题待后续处理', '通过登记住所无法联系', '不配合检查']
const COMPLAINT_TYPES = ['商品质量', '售后服务', '虚假宣传', '价格违法', '食品安全', '预付卡消费']
const PENALTY_TYPES = ['警告', '罚款', '没收违法所得', '责令停业整顿', '暂扣/吊销许可证', '吊销营业执照']
const ABNORMAL_REASONS = ['未按时报送年度报告', '通过登记住所无法联系', '公示信息隐瞒真实情况、弄虚作假', '未按规定履行即时信息公示义务']
const WARN_LEVELS = ['红色', '橙色', '黄色', '蓝色']
const RISK_CAUSES = ['经营异常未移出', '严重违法失信', '行政处罚频发', '投诉举报集中', '抽查检查问题多', '年报公示异常']

export const ENTITY_TYPES = ['企业', '个体工商户', '农民专业合作社', '分支机构', '事业单位', '社会团体', '民办非企业单位', '其他经营主体']
export const ENTERPRISE_TYPES = ['有限责任公司', '股份有限公司', '合伙企业', '个人独资企业', '外商投资企业', '分公司', '个体工商户', '农民专业合作社']
export const REGIONS = REGION_QUOTA.map(r => r[0])
export const INDUSTRY_OPTIONS = INDUSTRIES
export const CLASSIFICATION_SYSTEMS = ['通用型企业信用风险分类', '专业型信用风险分类', '行业专项分类（食品/特种设备/药品）']
export const SUPERVISION_MEASURES = Object.values(MEASURE)
export const INSPECTION_FREQUENCIES = ['较低频次', '一般频次', '较高频次', '重点抽查']
export const ABNORMAL_STATUSES = ['未列入', '当前列入', '已移出']
export const ANNUAL_REPORT_STATUSES = ['已按时公示', '补报后公示', '未公示', '无需报送']
export const PENALTY_AUTHORITIES = ['市场监管局', '食品安全监管部门', '知识产权部门', '其他部门']
export const DATA_SOURCES = SOURCE_QUOTA.map(r => r[0])
export const JURISDICTIONS = ['市局', '北湖区局', '苏仙区局', '资兴市局', '桂阳县局', '宜章县局', '永兴县局', '嘉禾县局', '临武县局', '汝城县局', '桂东县局', '安仁县局']
export const COLUMN_NAMES = [
  '经营主体名称', '统一社会信用代码', '主体类型', '登记机关', '信用风险分类',
  '风险分值', '经营异常', '严重违法失信', '分类日期', '监管措施', '12315投诉', '操作',
]

export const fmt = n => Number(n || 0).toLocaleString('zh-CN')
export const pct = (n, total) => total ? Math.round(n * 1000 / total) / 10 : 0

/** 确定性配额展开 + 洗牌（LCG，保证每次刷新数据一致） */
function quotaArray(entries, seed) {
  const arr = []
  entries.forEach(([value, count]) => { for (let i = 0; i < count; i++) arr.push(value) })
  let s = seed >>> 0
  for (let i = arr.length - 1; i > 0; i--) {
    s = (Math.imul(s, 1103515245) + 12345) & 0x7fffffff
    const j = s % (i + 1)
    const t = arr[i]; arr[i] = arr[j]; arr[j] = t
  }
  return arr
}

const pad = (n, len) => String(n).padStart(len, '0')

/* ── 年报报送事件 ────────────────────────────────────────────────
   来源：后端 /api/supervision/credit-risk/submissions
   每提交一份年报：该主体年报状态变「已按时公示」、信用等级上调一级；
   统计口径（已报 / 报送率 / A-B-C-D 分布）随之变化，与决策大屏同一份增量。 */
let _submissions = []
const LEVEL_UP = { D: 'C', C: 'B', B: 'A', A: 'A' }

export function applySubmissions(list = []) {
  _submissions = Array.isArray(list) ? list : []
  _rows = null
  _stats = null
}

export function getSubmissions() {
  return _submissions
}

function applySubmissionEvents(rows) {
  if (!_submissions.length) return
  const order = { D: 0, C: 1, B: 2, A: 3 }
  _submissions.forEach((ev) => {
    const code = String(ev.credit_code || '').trim()
    const name = String(ev.subject_name || '').trim()
    const frm = String(ev.from_level || '').toUpperCase().slice(0, 1)
    const declaredTo = String(ev.to_level || '').toUpperCase().slice(0, 1)
    let row = code ? rows.find(r => r.creditCode === code) : null
    if (!row && name) row = rows.find(r => r.name === name)
    // 名称对不上（演示主体与生成明细不同源）时，优先挑与事件起点同级的未公示主体，
    // 保证前端 A/B/C/D 分布与后端 credit_risk.summary() 的变化完全一致
    if (!row) {
      row = rows.find(r => r.annualReportStatus === '未公示' && r.riskLevel === (frm || 'C'))
        || rows.find(r => r.annualReportStatus === '未公示')
    }
    if (!row) return
    row.annualReportStatus = '已按时公示'
    row.annualReportYear = '2025'
    const to = (declaredTo && order[declaredTo] >= order[row.riskLevel])
      ? declaredTo
      : (LEVEL_UP[row.riskLevel] || row.riskLevel)
    row.riskLevel = to
    row.riskLevelLabel = LEVEL_LABEL[to]
    row.riskScore = Math.min(99, row.riskScore + 6)
    row.supervisionMeasure = MEASURE[to]
    row.inspectionFrequency = to === 'A' ? '较低频次'
      : to === 'B' ? '一般频次' : to === 'C' ? '较高频次' : '重点抽查'
    row.keySupervisionList = to === 'C' || to === 'D'
    row.changeTrend = '风险下降（等级调高）'
    const day = String(ev.created_at || '').slice(0, 10)
    if (day) row.classificationDate = day
  })
}

function makeRows() {
  const levels = quotaArray(LEVEL_QUOTA, 20261101)
  const types = quotaArray(TYPE_QUOTA, 20261102)
  const regions = quotaArray(REGION_QUOTA, 20261103)
  const reports = quotaArray(REPORT_QUOTA, 20261104)
  const regStatus = quotaArray(REG_STATUS_QUOTA, 20261105)
  const classStatus = quotaArray(CLASS_STATUS_QUOTA, 20261106)
  const sources = quotaArray(SOURCE_QUOTA, 20261107)
  const industries = quotaArray(INDUSTRY_QUOTA, 20261108)

  const rows = []
  for (let i = 0; i < SCOPE.total; i++) {
    const level = levels[i]
    const entityType = types[i]
    const region = regions[i]
    const riskScore = level === 'A' ? 85 + (i % 15)
      : level === 'B' ? 70 + (i % 15)
        : level === 'C' ? 55 + (i % 15) : 20 + (i % 35)
    const biz = NAME_BIZ[(i * 7 + 3) % NAME_BIZ.length]
    const suffix = entityType === '个体工商户' ? `${biz}经营部（个体工商户）`
      : entityType === '农民专业合作社' ? `${biz}专业合作社`
        : entityType === '分支机构' ? `${biz}分公司`
          : (i % 3 === 0 ? `${biz}有限责任公司` : `${biz}有限公司`)
    const name = `郴州${region.replace(/[区县市]$/, '')}${NAME_PREFIX[i % NAME_PREFIX.length]}${suffix}${i >= NAME_PREFIX.length ? pad(i + 1, 5) : ''}`
    const day = (i * 37) % 330
    const classificationDate = `2026-${pad(1 + Math.floor(day / 30), 2)}-${pad(1 + day % 28, 2)}`
    const estYear = 2008 + (i % 17)
    const establishmentDate = `${estYear}-${pad(1 + i % 12, 2)}-${pad(1 + i % 27, 2)}`
    const high = level === 'C' || level === 'D'

    rows.push({
      id: i + 1,
      name,
      creditCode: `91431000${pad(i + 100000, 9)}${(i * 7 + 3) % 10}`,
      entityType,
      enterpriseType: entityType === '个体工商户' ? '个体工商户'
        : entityType === '农民专业合作社' ? '农民专业合作社'
          : ENTERPRISE_TYPES[i % 6],
      industry: industries[i],
      registrationAuthority: `${region}市场监督管理局`,
      registrationStatus: regStatus[i],
      region,
      establishmentDate,
      registeredCapital: 10 + (i * 37) % 3000,
      businessTerm: i % 9 === 0 ? '20年' : '长期',
      businessScopeKeyword: biz,
      legalRepresentative: PERSONS[i % PERSONS.length],
      groupMember: i % 5 === 0,
      smallMicro: i % 3 !== 0,

      riskLevel: level,
      riskLevelLabel: LEVEL_LABEL[level],
      riskScore,
      classificationSystem: CLASSIFICATION_SYSTEMS[i % 3],
      classificationStatus: classStatus[i],
      classificationDate,
      validUntil: '2027-11-30',
      changeTrend: i % 11 === 0 ? '风险上升（等级调低）' : i % 13 === 0 ? '风险下降（等级调高）' : i % 17 === 0 ? '首次分类' : '维持不变',
      supervisionMeasure: MEASURE[level],
      inspectionFrequency: level === 'A' ? '较低频次' : level === 'B' ? '一般频次' : level === 'C' ? '较高频次' : '重点抽查',
      keySupervisionList: high,
      hasWarning: level === 'D' || i % 23 === 0,
      warningLevel: WARN_LEVELS[i % 4],
      riskCauseTag: RISK_CAUSES[i % RISK_CAUSES.length],

      abnormalStatus: '未列入',
      abnormalReason: ABNORMAL_REASONS[i % ABNORMAL_REASONS.length],
      abnormalTimes: i % 4,
      dishonestyStatus: '未列入',
      dishonestyReason: '被列入经营异常名录届满3年仍未履行义务',
      hasPenalty: false,
      penaltyCount: 0,
      penaltyAmount: 0,
      penaltyType: PENALTY_TYPES[i % PENALTY_TYPES.length],
      penaltyAuthority: PENALTY_AUTHORITIES[i % PENALTY_AUTHORITIES.length],
      penaltyDate: `2026-${pad(1 + i % 10, 2)}-${pad(1 + i % 27, 2)}`,
      creditRepairStatus: i % 3 === 0 ? '已完成信用修复' : i % 3 === 1 ? '修复申请中' : '未申请修复',
      dishonestyPunishment: i % 4 === 0 ? '限制招投标' : i % 4 === 1 ? '限制登记注册' : i % 4 === 2 ? '限制担任法定代表人' : '限制政府补贴',

      inspectionResult: INSPECT_RESULTS[i % INSPECT_RESULTS.length],
      inspectionDate: `2026-${pad(1 + i % 9, 2)}-${pad(1 + i % 26, 2)}`,
      inspectionTaskName: i % 2 === 0 ? '2026年双随机抽查' : '2026年食品销售专项检查',
      inspectionAuthority: i % 3 === 0 ? '市局' : i % 3 === 1 ? '区局' : '市场监管所',
      annualReportStatus: reports[i],
      annualReportYear: String(2025 - i % 4),
      complaintCount: (i * 7) % 31,
      complaintType: COMPLAINT_TYPES[i % COMPLAINT_TYPES.length],
      mediationRate: 50 + i % 50,
      administrativeTalk: i % 7 === 0,
      rectificationCount: i % 5,
      unfairCompetition: i % 19 === 0,

      foodLicenseStatus: ['有效', '已过期', '已注销', '已吊销', '无需办理'][i % 5],
      specialEquipmentReg: ['有登记', '无登记', '登记已注销'][i % 3],
      specialEquipmentType: ['电梯', '锅炉', '压力容器', '起重机械', '大型游乐设施'][i % 5],
      productQualityCheck: ['合格', '不合格', '未抽检'][i % 3],
      drugLicenseStatus: ['有效', '已过期', '无需办理'][i % 3],
      adViolation: i % 13 === 0,
      priceViolation: i % 17 === 0,
      ipInfringement: i % 29 === 0,
      ipCount: i % 12,
      chattelMortgage: i % 9 === 0 ? '有' : '无',
      equityPledge: i % 11 === 0 ? '有' : '无',

      dataSource: sources[i],
      dataUpdateDate: `2026-${pad(1 + i % 11, 2)}-${pad(1 + i % 27, 2)}`,
      jurisdiction: JURISDICTIONS[(i % (JURISDICTIONS.length - 1)) + 1],
      supervisionGrid: `${region}第${1 + i % 8}网格`,
      supervisor: PERSONS[(i + 3) % PERSONS.length],
      tagKeyword: RISK_CAUSES[(i + 2) % RISK_CAUSES.length],
    })
  }

  /* 异常 / 失信 / 处罚优先落在高风险主体上，配额精确且逻辑自洽 */
  const byLevel = { A: [], B: [], C: [], D: [] }
  rows.forEach((r, i) => byLevel[r.riskLevel].push(i))
  const riskIdx = [...byLevel.D, ...byLevel.C, ...byLevel.B, ...byLevel.A]
  riskIdx.slice(0, 892).forEach(i => { rows[i].abnormalStatus = '当前列入' })
  riskIdx.slice(892, 892 + 356).forEach(i => { rows[i].abnormalStatus = '已移出' })
  riskIdx.slice(0, 238).forEach(i => { rows[i].dishonestyStatus = '当前列入' })
  riskIdx.slice(238, 238 + 96).forEach(i => { rows[i].dishonestyStatus = '已移出' })
  riskIdx.slice(0, 1189).forEach(i => {
    rows[i].hasPenalty = true
    rows[i].penaltyCount = 1 + i % 4
    rows[i].penaltyAmount = 1 + (i * 13) % 80
  })
  applySubmissionEvents(rows)
  return rows
}

let _rows = null
export function allRows() {
  if (!_rows) _rows = makeRows()
  return _rows
}

/* ── 统计聚合（全量口径） ───────────────────────────────────── */
let _stats = null
export function getStats() {
  if (_stats) return _stats
  const rows = allRows()
  const levelCounts = { A: 0, B: 0, C: 0, D: 0 }
  const typeCounts = {}
  const regionCounts = {}
  let abnormalCount = 0, dishonestyCount = 0, penalizedCount = 0
  let reported = 0, shouldReport = 0, onTime = 0, late = 0
  rows.forEach(r => {
    levelCounts[r.riskLevel]++
    typeCounts[r.entityType] = (typeCounts[r.entityType] || 0) + 1
    regionCounts[r.region] = (regionCounts[r.region] || 0) + 1
    if (r.abnormalStatus === '当前列入') abnormalCount++
    if (r.dishonestyStatus === '当前列入') dishonestyCount++
    if (r.hasPenalty) penalizedCount++
    if (r.annualReportStatus === '已按时公示') { onTime++; reported++; shouldReport++ }
    else if (r.annualReportStatus === '补报后公示') { late++; reported++; shouldReport++ }
    else if (r.annualReportStatus === '未公示') shouldReport++
  })
  const rate = Math.round(reported / shouldReport * 10000) / 100
  _stats = {
    total: rows.length,
    levelCounts, typeCounts, regionCounts,
    abnormalCount, dishonestyCount, penalizedCount,
    added: _submissions.length,
    report: {
      total: rows.length, shouldReport, reported,
      notReported: shouldReport - reported,
      noNeedReport: rows.length - shouldReport,
      onTime, late,
      rate,
    },
  }
  // 同步对外口径：页面直接读 SCOPE.reported / SCOPE.reportRate 即为最新值
  SCOPE.reported = reported
  SCOPE.notReported = shouldReport - reported
  SCOPE.noNeedReport = rows.length - shouldReport
  SCOPE.reportRate = rate
  return _stats
}

/* ── 组合检索 ───────────────────────────────────────────────── */
const EQ_TEXT = [
  'entityType', 'enterpriseType', 'industry', 'registrationAuthority', 'registrationStatus',
  'region', 'classificationSystem', 'classificationStatus', 'changeTrend', 'supervisionMeasure',
  'inspectionFrequency', 'warningLevel', 'riskCauseTag', 'abnormalStatus', 'abnormalReason',
  'dishonestyStatus', 'dishonestyReason', 'penaltyType', 'penaltyAuthority', 'creditRepairStatus',
  'dishonestyPunishment', 'inspectionResult', 'inspectionAuthority', 'annualReportStatus',
  'annualReportYear', 'complaintType', 'foodLicenseStatus', 'specialEquipmentReg',
  'specialEquipmentType', 'productQualityCheck', 'drugLicenseStatus', 'chattelMortgage',
  'equityPledge', 'dataSource', 'jurisdiction',
]
const LIKE_TEXT = ['name', 'creditCode', 'businessScopeKeyword', 'legalRepresentative',
  'inspectionTaskName', 'supervisionGrid', 'supervisor', 'tagKeyword']
const NUM_MIN = {
  riskScoreMin: 'riskScore', registeredCapitalMin: 'registeredCapital',
  abnormalTimesMin: 'abnormalTimes', penaltyCountMin: 'penaltyCount',
  penaltyAmountMin: 'penaltyAmount', complaintCountMin: 'complaintCount',
  mediationRateMin: 'mediationRate', rectificationCountMin: 'rectificationCount',
  ipCountMin: 'ipCount',
}
const NUM_MAX = {
  riskScoreMax: 'riskScore', registeredCapitalMax: 'registeredCapital',
  abnormalTimesMax: 'abnormalTimes', penaltyCountMax: 'penaltyCount',
  penaltyAmountMax: 'penaltyAmount', complaintCountMax: 'complaintCount',
  mediationRateMax: 'mediationRate', rectificationCountMax: 'rectificationCount',
  ipCountMax: 'ipCount',
}
const BOOL_FIELDS = {
  groupMember: 'groupMember', smallMicro: 'smallMicro', keySupervisionList: 'keySupervisionList',
  hasWarning: 'hasWarning', hasPenalty: 'hasPenalty', administrativeTalk: 'administrativeTalk',
  unfairCompetition: 'unfairCompetition', adViolation: 'adViolation', priceViolation: 'priceViolation',
  ipInfringement: 'ipInfringement',
}

function matchRow(r, f) {
  if (f.keyword && !(r.name.includes(f.keyword) || r.creditCode.toLowerCase().includes(String(f.keyword).toLowerCase()))) return false
  for (const k of LIKE_TEXT) {
    if (f[k] && !String(r[k] || '').toLowerCase().includes(String(f[k]).toLowerCase())) return false
  }
  for (const k of EQ_TEXT) {
    if (f[k] && r[k] !== f[k]) return false
  }
  if (f.riskLevels?.length && !f.riskLevels.includes(r.riskLevel)) return false
  for (const [key, field] of Object.entries(NUM_MIN)) {
    if (f[key] !== undefined && f[key] !== '' && Number(r[field]) < Number(f[key])) return false
  }
  for (const [key, field] of Object.entries(NUM_MAX)) {
    if (f[key] !== undefined && f[key] !== '' && Number(r[field]) > Number(f[key])) return false
  }
  for (const [key, field] of Object.entries(BOOL_FIELDS)) {
    if (f[key] === true || f[key] === 'true' || f[key] === '是' || f[key] === '有') {
      if (r[field] !== true) return false
    } else if (f[key] === false || f[key] === 'false' || f[key] === '否' || f[key] === '无') {
      if (r[field] === true) return false
    }
  }
  if (f.establishmentDateStart && r.establishmentDate < f.establishmentDateStart) return false
  if (f.establishmentDateEnd && r.establishmentDate > f.establishmentDateEnd) return false
  if (f.classificationDateStart && r.classificationDate < f.classificationDateStart) return false
  if (f.classificationDateEnd && r.classificationDate > f.classificationDateEnd) return false
  if (f.dataUpdateDateStart && r.dataUpdateDate < f.dataUpdateDateStart) return false
  if (f.dataUpdateDateEnd && r.dataUpdateDate > f.dataUpdateDateEnd) return false
  if (f.validUntilStart && r.validUntil < f.validUntilStart) return false
  if (f.validUntilEnd && r.validUntil > f.validUntilEnd) return false
  if (f.inspectionDateStart && r.inspectionDate < f.inspectionDateStart) return false
  if (f.inspectionDateEnd && r.inspectionDate > f.inspectionDateEnd) return false
  return true
}

export function queryRows(filters = {}, page = 1, pageSize = 20, sortBy = 'classificationDate', sortOrder = 'desc') {
  const list = allRows().filter(r => matchRow(r, filters))
  const dir = sortOrder === 'asc' ? 1 : -1
  const validSort = ['name', 'riskScore', 'classificationDate', 'establishmentDate'].includes(sortBy) ? sortBy : 'classificationDate'
  list.sort((a, b) => {
    const x = a[validSort], y = b[validSort]
    if (typeof x === 'number' && typeof y === 'number') return (x - y) * dir
    return String(x || '').localeCompare(String(y || ''), 'zh-CN') * dir
  })
  const total = list.length
  const totalPages = Math.max(1, Math.ceil(total / pageSize))
  const p = Math.min(Math.max(1, page), totalPages)
  return {
    list: list.slice((p - 1) * pageSize, p * pageSize),
    total, totalPages, page: p,
    from: total ? (p - 1) * pageSize + 1 : 0,
    to: Math.min(p * pageSize, total),
  }
}

/* ── 主体信用风险详情（对应原型详情抽屉） ─────────────────── */
export function getDetail(r) {
  if (!r) return null
  const prevLevel = r.riskLevel === 'A' ? 'B' : r.riskLevel === 'D' ? 'C' : 'B'
  const analysis = r.riskLevel === 'A'
    ? '主体登记信息规范、年报公示及时、无经营异常及失信记录，建议实施包容审慎监管，降低抽查频次。'
    : r.riskLevel === 'C'
      ? '主体存在经营异常或被投诉举报较多等情况，建议列入重点监管名单，提高抽查频次并加强行政指导。'
      : r.riskLevel === 'D'
        ? '主体存在严重违法失信或多次经营异常记录，建议实施严格监管，依法采取限制登记、重点抽查等措施并督促信用修复。'
        : '主体总体信用状况良好，个别指标存在轻微波动，建议按常规频次开展“双随机”抽查。'
  return {
    row: r,
    current: {
      riskLevel: r.riskLevel, riskLevelLabel: r.riskLevelLabel, riskScore: r.riskScore,
      classificationSystem: r.classificationSystem, classificationStatus: r.classificationStatus,
      classificationDate: r.classificationDate, validUntil: r.validUntil,
      supervisionMeasure: r.supervisionMeasure, inspectionFrequency: r.inspectionFrequency,
      keySupervisionList: r.keySupervisionList, hasWarning: r.hasWarning,
      warningLevel: r.hasWarning ? r.warningLevel : null, riskCauseTag: r.riskCauseTag,
      annualReportStatus: r.annualReportStatus, dataSource: r.dataSource,
    },
    analysis,
    history: [
      { riskLevel: r.riskLevel, riskLevelLabel: r.riskLevelLabel, riskScore: r.riskScore, classificationDate: r.classificationDate, classificationSystem: r.classificationSystem },
      { riskLevel: prevLevel, riskLevelLabel: LEVEL_LABEL[prevLevel], riskScore: Math.min(99, r.riskScore + 12), classificationDate: '2026-05-20', classificationSystem: r.classificationSystem },
      { riskLevel: 'B', riskLevelLabel: LEVEL_LABEL.B, riskScore: 72, classificationDate: '2025-11-18', classificationSystem: '通用型企业信用风险分类' },
    ],
    abnormalRecords: r.abnormalStatus === '未列入' ? [] : [
      { status: r.abnormalStatus, reason: r.abnormalReason, listDate: '2026-03-15', removeDate: r.abnormalStatus === '已移出' ? '2026-06-20' : null },
    ],
    violationRecords: r.dishonestyStatus === '未列入' ? [] : [
      { status: r.dishonestyStatus, reason: r.dishonestyReason, listDate: '2026-02-10', removeDate: r.dishonestyStatus === '已移出' ? '2026-08-12' : null },
    ],
    penaltyRecords: r.hasPenalty ? [
      { penaltyType: r.penaltyType, amount: r.penaltyAmount, authority: r.penaltyAuthority, penaltyDate: r.penaltyDate, creditRepairStatus: r.creditRepairStatus, dishonestyPunishment: r.dishonestyPunishment },
    ] : [],
    inspectionRecords: [
      { taskName: r.inspectionTaskName, result: r.inspectionResult, inspectionDate: r.inspectionDate, authority: r.inspectionAuthority },
    ],
    licenseRecords: [
      { licenseType: '食品经营许可证', licenseNo: `JY${r.creditCode.slice(-10)}`, status: r.foodLicenseStatus, validUntil: '2028-06-30' },
    ],
  }
}

export function toCsv(rows, filename) {
  const head = ['经营主体名称', '统一社会信用代码', '主体类型', '登记机关', '信用风险分类', '风险分值', '经营异常', '严重违法失信', '分类日期', '监管措施', '12315投诉', '年报公示状态']
  const lines = [head].concat(rows.map(r => [
    r.name, r.creditCode, r.entityType, r.registrationAuthority, r.riskLevelLabel,
    r.riskScore, r.abnormalStatus, r.dishonestyStatus, r.classificationDate,
    r.supervisionMeasure, r.complaintCount, r.annualReportStatus,
  ]))
  const csv = '\ufeff' + lines.map(row => row.map(v => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"').join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  URL.revokeObjectURL(url)
}
