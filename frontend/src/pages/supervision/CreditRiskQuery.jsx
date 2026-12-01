import React, { useMemo, useState } from 'react'
import { Button, Checkbox, Drawer, Modal, Pagination, message } from 'antd'
import {
  SearchOutlined, DownloadOutlined, SettingOutlined, ReloadOutlined,
  SaveOutlined, FolderOpenOutlined, ThunderboltOutlined, ArrowRightOutlined,
} from '@ant-design/icons'
import {
  LEVELS, LEVEL_LABEL, LEVEL_SHORT, LEVEL_CLASS, SCOPE, REGIONS, ENTITY_TYPES,
  ENTERPRISE_TYPES, INDUSTRY_OPTIONS, CLASSIFICATION_SYSTEMS, SUPERVISION_MEASURES,
  INSPECTION_FREQUENCIES, ABNORMAL_STATUSES, ANNUAL_REPORT_STATUSES, DATA_SOURCES,
  JURISDICTIONS, COLUMN_NAMES, fmt, pct, getStats, queryRows, getDetail, toCsv,
} from './creditRiskData'
import './creditRisk.css'

const ABNORMAL_REASONS = ['未按时报送年度报告', '通过登记住所无法联系', '公示信息隐瞒真实情况、弄虚作假', '未按规定履行即时信息公示义务']
const PENALTY_TYPES = ['警告', '罚款', '没收违法所得', '责令停业整顿', '暂扣/吊销许可证', '吊销营业执照']
const WARN_LEVELS = ['红色', '橙色', '黄色', '蓝色']
const RISK_CAUSES = ['经营异常未移出', '严重违法失信', '行政处罚频发', '投诉举报集中', '抽查检查问题多', '年报公示异常']
const COMPLAINT_TYPES = ['商品质量', '售后服务', '虚假宣传', '价格违法', '食品安全', '预付卡消费']

const COND_TABS = [
  {
    key: 'reg', label: '① 主体登记信息',
    fields: [
      { k: 'name', label: '经营主体名称', type: 'text', ph: '全称或字号' },
      { k: 'creditCode', label: '统一社会信用代码', type: 'text', ph: '18 位代码，精确/模糊' },
      { k: 'entityType', label: '主体类型', type: 'select', options: ENTITY_TYPES },
      { k: 'enterpriseType', label: '企业类型明细', type: 'select', options: ENTERPRISE_TYPES },
      { k: 'industry', label: '所属行业', type: 'select', options: INDUSTRY_OPTIONS },
      { k: 'registrationAuthority', label: '登记机关', type: 'select', options: REGIONS.map(r => `${r}市场监督管理局`) },
      { k: 'registrationStatus', label: '登记状态', type: 'select', options: ['存续（在营、开业、在册）', '停业', '注销', '吊销'] },
      { k: 'establishmentDate', label: '成立日期', type: 'dateRange', min: 'establishmentDateStart', max: 'establishmentDateEnd' },
      { k: 'registeredCapital', label: '注册资本（万元）', type: 'range', min: 'registeredCapitalMin', max: 'registeredCapitalMax' },
      { k: 'region', label: '住所/经营场所（辖区）', type: 'select', options: REGIONS },
      { k: 'businessTerm', label: '经营期限', type: 'select', options: ['长期', '20年', '10年', '已到期'] },
      { k: 'businessScopeKeyword', label: '经营范围关键词', type: 'text', ph: '如：食品销售、餐饮服务' },
      { k: 'legalRepresentative', label: '法定代表人/负责人（关联）', type: 'text', ph: '作为主体关联字段，非自然人监管' },
      { k: 'groupMember', label: '是否集团/连锁企业成员', type: 'bool' },
      { k: 'smallMicro', label: '是否小微企业', type: 'bool' },
    ],
  },
  {
    key: 'risk', label: '② 信用风险分类',
    fields: [
      { k: 'riskLevels', label: '信用风险分类等级（可多选）', type: 'multi', full: true },
      { k: 'riskScore', label: '风险分值区间', type: 'range', min: 'riskScoreMin', max: 'riskScoreMax', ph: ['最低分', '最高分'] },
      { k: 'classificationSystem', label: '分类指标体系', type: 'select', options: CLASSIFICATION_SYSTEMS },
      { k: 'classificationStatus', label: '分类结果状态', type: 'select', options: ['有效', '待复核', '已调整', '已失效'] },
      { k: 'classificationDate', label: '分类日期范围', type: 'dateRange', min: 'classificationDateStart', max: 'classificationDateEnd' },
      { k: 'changeTrend', label: '分类等级变动趋势', type: 'select', options: ['风险上升（等级调低）', '风险下降（等级调高）', '维持不变', '首次分类'] },
      { k: 'supervisionMeasure', label: '差异化监管措施', type: 'select', options: SUPERVISION_MEASURES },
      { k: 'inspectionFrequency', label: '“双随机”抽查频次', type: 'select', options: INSPECTION_FREQUENCIES },
      { k: 'keySupervisionList', label: '是否列入重点监管名单', type: 'bool' },
      { k: 'hasWarning', label: '是否存在风险预警', type: 'bool' },
      { k: 'warningLevel', label: '预警等级', type: 'select', options: WARN_LEVELS },
      { k: 'riskCauseTag', label: '风险成因标签', type: 'select', options: RISK_CAUSES },
    ],
  },
  {
    key: 'abnormal', label: '③ 经营异常与失信',
    fields: [
      { k: 'abnormalStatus', label: '经营异常名录状态', type: 'select', options: ABNORMAL_STATUSES },
      { k: 'abnormalReason', label: '列入经营异常原因', type: 'select', options: ABNORMAL_REASONS },
      { k: 'abnormalTimes', label: '列入经营异常次数', type: 'range', min: 'abnormalTimesMin', max: 'abnormalTimesMax' },
      { k: 'dishonestyStatus', label: '严重违法失信名单', type: 'select', options: ABNORMAL_STATUSES },
      { k: 'hasPenalty', label: '是否有行政处罚记录', type: 'bool' },
      { k: 'penaltyCount', label: '行政处罚次数', type: 'range', min: 'penaltyCountMin', max: 'penaltyCountMax' },
      { k: 'penaltyAmount', label: '处罚金额（万元）', type: 'range', min: 'penaltyAmountMin', max: 'penaltyAmountMax' },
      { k: 'penaltyType', label: '处罚类型', type: 'select', options: PENALTY_TYPES },
      { k: 'creditRepairStatus', label: '信用修复情况', type: 'select', options: ['已完成信用修复', '修复申请中', '未申请修复'] },
      { k: 'dishonestyPunishment', label: '失信惩戒措施', type: 'select', options: ['限制登记注册', '限制担任法定代表人', '限制招投标', '限制政府补贴'] },
    ],
  },
  {
    key: 'supervise', label: '④ 监管与抽查检查',
    fields: [
      { k: 'inspectionResult', label: '“双随机、一公开”抽查结果', type: 'select', options: ['未发现问题', '发现问题已责令改正', '发现问题待后续处理', '通过登记住所无法联系', '不配合检查'] },
      { k: 'inspectionDate', label: '抽查检查日期范围', type: 'dateRange', min: 'inspectionDateStart', max: 'inspectionDateEnd' },
      { k: 'inspectionTaskName', label: '抽查任务名称', type: 'text', ph: '如：2026年食品销售专项检查' },
      { k: 'inspectionAuthority', label: '抽查检查实施机关', type: 'select', options: ['市局', '区局', '市场监管所'] },
      { k: 'annualReportStatus', label: '年度报告公示状态', type: 'select', options: ANNUAL_REPORT_STATUSES },
      { k: 'annualReportYear', label: '年报年度', type: 'select', options: ['2025', '2024', '2023', '2022'] },
      { k: 'complaintCount', label: '投诉举报次数（12315）', type: 'range', min: 'complaintCountMin', max: 'complaintCountMax' },
      { k: 'complaintType', label: '投诉举报类型', type: 'select', options: COMPLAINT_TYPES },
      { k: 'mediationRate', label: '消费维权调解成功率（%）', type: 'range', min: 'mediationRateMin', max: 'mediationRateMax' },
      { k: 'administrativeTalk', label: '是否受到行政约谈', type: 'bool' },
      { k: 'rectificationCount', label: '责令改正次数', type: 'range', min: 'rectificationCountMin', max: 'rectificationCountMax' },
      { k: 'unfairCompetition', label: '是否涉嫌不正当竞争', type: 'bool' },
    ],
  },
  {
    key: 'license', label: '⑤ 许可资质与专项监管',
    fields: [
      { k: 'foodLicenseStatus', label: '食品经营许可证状态', type: 'select', options: ['有效', '已过期', '已注销', '已吊销', '无需办理'] },
      { k: 'specialEquipmentReg', label: '特种设备使用登记', type: 'select', options: ['有登记', '无登记', '登记已注销'] },
      { k: 'specialEquipmentType', label: '特种设备类型', type: 'select', options: ['电梯', '锅炉', '压力容器', '起重机械', '大型游乐设施'] },
      { k: 'productQualityCheck', label: '产品质量抽检结果', type: 'select', options: ['合格', '不合格', '未抽检'] },
      { k: 'drugLicenseStatus', label: '药品/医疗器械经营许可', type: 'select', options: ['有效', '已过期', '无需办理'] },
      { k: 'adViolation', label: '广告违法记录', type: 'bool' },
      { k: 'priceViolation', label: '价格违法记录', type: 'bool' },
      { k: 'ipInfringement', label: '知识产权侵权记录', type: 'bool' },
      { k: 'ipCount', label: '商标/专利数量', type: 'range', min: 'ipCountMin', max: 'ipCountMax' },
      { k: 'chattelMortgage', label: '动产抵押登记', type: 'select', options: ['有', '无'] },
      { k: 'equityPledge', label: '股权出质登记', type: 'select', options: ['有', '无'] },
    ],
  },
  {
    key: 'system', label: '⑥ 系统与数据条件',
    fields: [
      { k: 'dataSource', label: '数据来源', type: 'select', options: DATA_SOURCES },
      { k: 'dataUpdateDate', label: '数据更新时间范围', type: 'dateRange', min: 'dataUpdateDateStart', max: 'dataUpdateDateEnd' },
      { k: 'validUntil', label: '分类有效期至', type: 'dateRange', min: 'validUntilStart', max: 'validUntilEnd' },
      { k: 'jurisdiction', label: '管辖机关/辖区', type: 'select', options: JURISDICTIONS },
      { k: 'supervisionGrid', label: '监管网格/监管所', type: 'text', ph: '如：北湖区第3网格' },
      { k: 'supervisor', label: '网格监管员', type: 'text', ph: '姓名或工号' },
      { k: 'tagKeyword', label: '标签/备注关键词', type: 'text', ph: '输入监管标签' },
    ],
  },
]

const FIELD_LABELS = {}
COND_TABS.forEach(tab => tab.fields.forEach(f => {
  if (f.type === 'range' || f.type === 'dateRange') {
    FIELD_LABELS[f.min] = `${f.label}（起）`
    FIELD_LABELS[f.max] = `${f.label}（止）`
  } else {
    FIELD_LABELS[f.k] = f.label
  }
}))

const COL_DEFS = [
  { key: 'name', title: '经营主体名称', width: 240, sort: 'name' },
  { key: 'creditCode', title: '统一社会信用代码', width: 176 },
  { key: 'entityType', title: '主体类型', width: 110 },
  { key: 'registrationAuthority', title: '登记机关', width: 200 },
  { key: 'riskLevel', title: '信用风险分类', width: 128 },
  { key: 'riskScore', title: '风险分值', width: 120, sort: 'riskScore' },
  { key: 'abnormalStatus', title: '经营异常', width: 100 },
  { key: 'dishonestyStatus', title: '严重违法失信', width: 112 },
  { key: 'classificationDate', title: '分类日期', width: 112, sort: 'classificationDate' },
  { key: 'supervisionMeasure', title: '监管措施', width: 128 },
  { key: 'complaintCount', title: '12315投诉', width: 94 },
  { key: 'op', title: '操作', width: 84 },
]

const scoreColor = s => (s >= 85 ? 'var(--cr-green)' : s >= 70 ? 'var(--cr-blue)' : s >= 55 ? 'var(--cr-orange)' : 'var(--cr-red)')
const abnormalClass = s => (s === '未列入' ? 'cr-status-valid' : s === '已移出' ? 'cr-status-warn' : 'cr-status-bad')
const dishonestClass = s => (s === '当前列入' ? 'cr-status-bad' : s === '已移出' ? 'cr-status-warn' : 'cr-status-valid')
const backendId = id => (id <= 12 ? id : ((id - 1) % 12) + 1)

export default function CreditRiskQuery({ onGoStats, onGenerate, version = 0 }) {
  const stats = getStats()
  const [quick, setQuick] = useState('')
  const [advancedOpen, setAdvancedOpen] = useState(false)
  const [condTab, setCondTab] = useState('reg')
  const [filters, setFilters] = useState({})
  const [applied, setApplied] = useState({})
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)
  const [sortBy, setSortBy] = useState('classificationDate')
  const [sortOrder, setSortOrder] = useState('desc')
  const [hiddenCols, setHiddenCols] = useState([])
  const [colModal, setColModal] = useState(false)
  const [detail, setDetail] = useState(null)
  const [selected, setSelected] = useState([])

  const result = useMemo(
    () => queryRows(applied, page, pageSize, sortBy, sortOrder),
    [applied, page, pageSize, sortBy, sortOrder, version], // eslint-disable-line react-hooks/exhaustive-deps
  )

  const setField = (key, value) => {
    setFilters(f => {
      const next = { ...f, [key]: value }
      if (value === '' || value === undefined || value === null || (Array.isArray(value) && !value.length)) delete next[key]
      return next
    })
  }

  const doSearch = () => {
    const next = { ...filters }
    if (quick.trim()) next.keyword = quick.trim()
    else delete next.keyword
    setApplied(next)
    setPage(1)
    const total = queryRows(next, 1, 10).total
    message.success(`查询完成，命中 ${fmt(total)} 家经营主体`)
  }

  const resetAll = () => {
    setQuick('')
    setFilters({})
    setApplied({})
    setPage(1)
    message.info('已重置全部查询条件')
  }

  const removeChip = key => {
    const nextFilters = { ...filters }
    delete nextFilters[key]
    setFilters(nextFilters)
    setApplied(a => {
      const next = { ...a }
      delete next[key]
      if (key === 'keyword') setQuick('')
      return next
    })
    setPage(1)
  }

  const saveScheme = () => {
    localStorage.setItem('riskQuerySchemeV2', JSON.stringify(applied))
    message.success('查询方案已保存到本机')
  }

  const loadScheme = () => {
    const raw = localStorage.getItem('riskQuerySchemeV2')
    if (!raw) { message.warning('尚未保存查询方案'); return }
    try {
      const saved = JSON.parse(raw)
      const { keyword, ...rest } = saved
      setQuick(keyword || '')
      setFilters(rest)
      setApplied(saved)
      setPage(1)
      message.success('已载入查询方案')
    } catch {
      message.error('方案数据异常，无法载入')
    }
  }

  const toggleSort = field => {
    if (sortBy === field) setSortOrder(o => (o === 'desc' ? 'asc' : 'desc'))
    else { setSortBy(field); setSortOrder('desc') }
    setPage(1)
  }

  const chips = Object.entries(applied)
    .filter(([k, v]) => k !== 'keyword' && v !== '' && v !== undefined && v !== null && !(Array.isArray(v) && !v.length))
    .map(([k, v]) => {
      const label = FIELD_LABELS[k] || k
      let text = String(v)
      if (k === 'riskLevels') text = v.map(x => LEVEL_SHORT[x] || x).join('、')
      else if (v === true || v === 'true') text = '是'
      else if (v === false || v === 'false') text = '否'
      return { key: k, text: `${label}：${text}` }
    })
  if (applied.keyword) chips.unshift({ key: 'keyword', text: `关键词：${applied.keyword}` })

  const pageRows = result.list
  const allChecked = pageRows.length > 0 && pageRows.every(r => selected.includes(r.id))

  const visibleCols = COL_DEFS.filter(c => !hiddenCols.includes(c.key))

  const renderCell = (col, row) => {
    switch (col.key) {
      case 'name':
        return <a className="cr-link" onClick={e => { e.stopPropagation(); setDetail(row) }}>{row.name}</a>
      case 'creditCode':
        return <span className="cr-code">{row.creditCode}</span>
      case 'riskLevel':
        return <span className={`cr-risk-tag ${LEVEL_CLASS[row.riskLevel]}`}><span className="cr-dot" />{row.riskLevelLabel}</span>
      case 'riskScore':
        return (
          <span className="cr-score-bar">
            <span className="cr-track"><span className="cr-fill" style={{ width: `${row.riskScore}%`, background: scoreColor(row.riskScore) }} /></span>
            <b>{row.riskScore}</b>
          </span>
        )
      case 'abnormalStatus':
      case 'dishonestyStatus':
        return <span className={`cr-status-tag ${col.key === 'abnormalStatus' ? abnormalClass(row.abnormalStatus) : dishonestClass(row.dishonestyStatus)}`}>{row[col.key]}</span>
      case 'op':
        return <Button type="link" size="small" style={{ padding: 0 }} onClick={e => { e.stopPropagation(); setDetail(row) }}>详情</Button>
      default:
        return row[col.key]
    }
  }

  const detailData = detail ? getDetail(detail) : null

  return (
    <div className="cr-page">
      <div className="cr-breadcrumb">首页 / 信用风险监管 / <span>经营主体信用风险分类查询</span></div>
      <div className="cr-page-head">
        <div>
          <h1>经营主体信用风险分类查询 <span className="cr-scope-note">◆ 监管对象：经营主体（不含自然人）</span></h1>
          <div className="cr-subtitle">依据市场监管总局通用型企业信用风险分类指标体系，按 A/B/C/D 四类实施差异化监管</div>
        </div>
        <div className="cr-actions">
          <Button icon={<SaveOutlined />} onClick={saveScheme}>保存查询方案</Button>
          <Button icon={<FolderOpenOutlined />} onClick={loadScheme}>载入方案</Button>
        </div>
      </div>

      {/* 统计口径卡：辖区主体 / 应报 / 已报 / 报送率 / 等级结构 */}
      <div className="cr-stats7">
        <div className="cr-stat">
          <div className="cr-label">辖区经营主体</div>
          <div className="cr-value">{fmt(SCOPE.total)}</div>
          <div className="cr-trend">全量主体 · 户</div>
        </div>
        <div className="cr-stat">
          <div className="cr-label">应报主体</div>
          <div className="cr-value">{fmt(SCOPE.shouldReport)}</div>
          <div className="cr-trend">占辖区 {pct(SCOPE.shouldReport, SCOPE.total)}%</div>
        </div>
        <div className="cr-stat">
          <div className="cr-label">已报主体</div>
          <div className="cr-value" style={{ color: 'var(--cr-primary)' }}>{fmt(SCOPE.reported)}</div>
          <div className="cr-trend">报送率 {SCOPE.reportRate}%</div>
        </div>
        <div className="cr-stat">
          <div className="cr-label">A 类 · 低风险</div>
          <div className="cr-value" style={{ color: 'var(--cr-green)' }}>{fmt(stats.levelCounts.A)}</div>
          <div className="cr-trend">占比 {pct(stats.levelCounts.A, stats.total)}%</div>
        </div>
        <div className="cr-stat">
          <div className="cr-label">B 类 · 一般风险</div>
          <div className="cr-value" style={{ color: 'var(--cr-blue)' }}>{fmt(stats.levelCounts.B)}</div>
          <div className="cr-trend">占比 {pct(stats.levelCounts.B, stats.total)}%</div>
        </div>
        <div className="cr-stat">
          <div className="cr-label">C/D 类 · 较高及高风险</div>
          <div className="cr-value" style={{ color: 'var(--cr-red)' }}>{fmt(stats.levelCounts.C + stats.levelCounts.D)}</div>
          <div className="cr-trend">占比 {pct(stats.levelCounts.C + stats.levelCounts.D, stats.total)}%</div>
        </div>
        <div className="cr-stat">
          <div className="cr-label">经营异常 · 当前列入</div>
          <div className="cr-value" style={{ color: 'var(--cr-yellow)' }}>{fmt(stats.abnormalCount)}</div>
          <div className="cr-trend">占比 {pct(stats.abnormalCount, stats.total)}%</div>
        </div>
      </div>

      <div className="cr-card">
        <div className="cr-card-head">
          <h2>🔍 快速检索</h2>
          <span className="cr-hint">支持经营主体名称、统一社会信用代码；法定代表人仅作主体关联检索，非自然人监管对象</span>
        </div>
        <div className="cr-quick-search">
          <div className="cr-search-wrap">
            <span className="cr-search-icon">⌕</span>
            <input
              className="cr-input"
              type="text"
              value={quick}
              placeholder="请输入经营主体名称 / 统一社会信用代码…"
              onChange={e => setQuick(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') doSearch() }}
            />
          </div>
          <Button type="primary" icon={<SearchOutlined />} onClick={doSearch}>查询</Button>
          <Button onClick={resetAll}>重置</Button>
          <Button type="text" onClick={() => setAdvancedOpen(v => !v)} style={{ color: 'var(--cr-primary)' }}>
            {advancedOpen ? '▲ 收起高级检索' : '▼ 高级检索'}
          </Button>
        </div>

        {advancedOpen && (
          <div style={{ borderTop: '1px solid var(--cr-border-light)' }}>
            <div className="cr-cond-tabs">
              {COND_TABS.map(t => (
                <div
                  key={t.key}
                  className={`cr-cond-tab ${condTab === t.key ? 'active' : ''}`}
                  onClick={() => setCondTab(t.key)}
                >
                  {t.label}
                </div>
              ))}
            </div>

            <div className="cr-cond-body">
              <div className="cr-form-grid">
                {COND_TABS.find(t => t.key === condTab).fields.map(f => renderField(f, filters, setField))}
                {condTab === 'system' && (
                  <>
                    <div className="cr-field">
                      <label>排序方式</label>
                      <select
                        className="cr-input"
                        value={`${sortBy}:${sortOrder}`}
                        onChange={e => {
                          const [f, o] = e.target.value.split(':')
                          setSortBy(f); setSortOrder(o); setPage(1)
                        }}
                      >
                        <option value="classificationDate:desc">分类日期（新→旧）</option>
                        <option value="classificationDate:asc">分类日期（旧→新）</option>
                        <option value="riskScore:desc">风险分值（高→低）</option>
                        <option value="riskScore:asc">风险分值（低→高）</option>
                        <option value="name:asc">主体名称</option>
                        <option value="establishmentDate:desc">成立时间</option>
                      </select>
                    </div>
                    <div className="cr-field">
                      <label>每页显示条数</label>
                      <select className="cr-input" value={pageSize} onChange={e => { setPageSize(Number(e.target.value)); setPage(1) }}>
                        {[10, 20, 50, 100].map(n => <option key={n} value={n}>{n}</option>)}
                      </select>
                    </div>
                  </>
                )}
              </div>

              <div className="cr-cond-footer" style={{ margin: '16px -18px -18px', borderBottomLeftRadius: 8, borderBottomRightRadius: 8 }}>
                <span className="cr-selected-label">已选条件：</span>
                <div className="cr-chips">
                  {chips.length
                    ? chips.map(c => (
                      <span className="cr-chip" key={c.key}>
                        {c.text}
                        <span className="cr-x" title="移除条件" onClick={() => removeChip(c.key)}>×</span>
                      </span>
                    ))
                    : <span className="cr-empty-hint">暂未选择筛选条件</span>}
                </div>
                <Button type="primary" size="small" onClick={doSearch}>应用筛选</Button>
                <Button size="small" onClick={resetAll}>清空全部</Button>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="cr-analysis-entry">
        <span>📊 需要查看 A/B/C/D 分布、经营异常与失信占比等统计图表？</span>
        <Button size="small" type="primary" onClick={onGoStats}>
          前往信用风险分类统计分析 <ArrowRightOutlined />
        </Button>
      </div>

      <div className="cr-card">
        <div className="cr-result-toolbar">
          <div className="cr-result-count">
            共找到 <b>{fmt(result.total)}</b> 家经营主体 · 当前显示 {result.from}-{result.to} 条 · 共 {result.totalPages} 页
          </div>
          <div className="cr-toolbar-actions">
            <Button size="small" icon={<ThunderboltOutlined />} onClick={() => {
              if (!selected.length) { message.warning('请先勾选经营主体'); return }
              onGenerate?.(selected.map(backendId))
            }} disabled={!selected.length}>
              生成核查任务{selected.length ? `（${selected.length}）` : ''}
            </Button>
            <Button size="small" icon={<DownloadOutlined />} onClick={() => {
              if (!pageRows.length) { message.warning('当前没有可导出的数据'); return }
              toCsv(pageRows, `经营主体信用风险分类查询结果_${new Date().toISOString().slice(0, 10)}.csv`)
              message.success(`已导出当前页 ${pageRows.length} 条记录`)
            }}>导出结果</Button>
            <Button size="small" icon={<SettingOutlined />} onClick={() => setColModal(true)}>列设置</Button>
            <Button size="small" icon={<ReloadOutlined />} onClick={() => { setPage(1); message.success('已刷新查询结果') }}>刷新</Button>
          </div>
        </div>

        <div className="cr-table-wrap">
          <table className="cr-table">
            <thead>
              <tr>
                <th style={{ width: 40 }}>
                  <Checkbox
                    checked={allChecked}
                    onChange={e => setSelected(e.target.checked ? Array.from(new Set([...selected, ...pageRows.map(r => r.id)])) : selected.filter(id => !pageRows.some(r => r.id === id)))}
                  />
                </th>
                {visibleCols.map(c => (
                  <th
                    key={c.key}
                    style={{ width: c.width }}
                    className={`${c.sort ? 'cr-sortable' : ''} ${c.sort && sortBy === c.sort ? 'cr-sorted' : ''}`}
                    onClick={c.sort ? () => toggleSort(c.sort) : undefined}
                  >
                    {c.title}
                    {c.sort && <span className="cr-sort">{sortBy === c.sort ? (sortOrder === 'asc' ? '↑' : '↓') : '↕'}</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pageRows.length ? pageRows.map(row => (
                <tr key={row.id} onClick={() => setDetail(row)} style={{ cursor: 'pointer' }}>
                  <td onClick={e => e.stopPropagation()}>
                    <Checkbox
                      checked={selected.includes(row.id)}
                      onChange={e => setSelected(s => (e.target.checked ? [...s, row.id] : s.filter(id => id !== row.id)))}
                    />
                  </td>
                  {visibleCols.map(c => <td key={c.key}>{renderCell(c, row)}</td>)}
                </tr>
              )) : (
                <tr className="cr-empty-row"><td colSpan={visibleCols.length + 1}>未找到匹配的经营主体，请调整检索条件</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="cr-pagination">
          <span className="cr-result-count">每页 {pageSize} 条 / 共 {fmt(result.total)} 条</span>
          <Pagination
            current={result.page}
            pageSize={pageSize}
            total={result.total}
            showSizeChanger
            pageSizeOptions={[10, 20, 50, 100]}
            showQuickJumper
            showTotal={t => `共 ${fmt(t)} 家经营主体`}
            onChange={(p, ps) => { setPage(p); if (ps !== pageSize) setPageSize(ps) }}
          />
        </div>
      </div>

      <div className="cr-tip">
        口径说明：辖区经营主体 {fmt(SCOPE.total)} 户，其中应报 {fmt(SCOPE.shouldReport)} 户、已报 {fmt(SCOPE.reported)} 户（报送率 {SCOPE.reportRate}%）。
        查询结果按当前筛选条件实时统计，默认按分类日期倒序排列。
      </div>

      <Modal
        title="表格列设置"
        open={colModal}
        onCancel={() => setColModal(false)}
        onOk={() => setColModal(false)}
        okText="应用"
        cancelText="取消"
        width={480}
      >
        <Checkbox.Group
          style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}
          value={COL_DEFS.filter(c => !hiddenCols.includes(c.key)).map(c => c.key)}
          onChange={vals => setHiddenCols(COL_DEFS.filter(c => !vals.includes(c.key)).map(c => c.key))}
          options={COL_DEFS.map(c => ({ label: COLUMN_NAMES[COL_DEFS.indexOf(c)] || c.title, value: c.key }))}
        />
      </Modal>

      <Drawer
        title={detail ? `${detail.name} · 信用风险详情` : '经营主体信用风险详情'}
        open={!!detail}
        onClose={() => setDetail(null)}
        width={640}
        styles={{ body: { background: '#fbfaf6' } }}
      >
        {detailData && <DetailBody d={detailData} />}
      </Drawer>
    </div>
  )
}

/* ── 高级检索字段渲染 ─────────────────────────────────────── */
function renderField(f, filters, setField) {
  if (f.type === 'text') {
    return (
      <div className={`cr-field ${f.full ? 'full' : ''}`} key={f.k}>
        <label>{f.label}</label>
        <input className="cr-input" type="text" placeholder={f.ph} value={filters[f.k] || ''} onChange={e => setField(f.k, e.target.value)} />
      </div>
    )
  }
  if (f.type === 'number') {
    return (
      <div className="cr-field" key={f.k}>
        <label>{f.label}</label>
        <input className="cr-input" type="number" placeholder={f.ph} value={filters[f.k] ?? ''} onChange={e => setField(f.k, e.target.value)} />
      </div>
    )
  }
  if (f.type === 'select') {
    return (
      <div className="cr-field" key={f.k}>
        <label>{f.label}</label>
        <select className="cr-input" value={filters[f.k] || ''} onChange={e => setField(f.k, e.target.value)}>
          <option value="">全部</option>
          {f.options.map(o => <option key={o} value={o}>{o}</option>)}
        </select>
      </div>
    )
  }
  if (f.type === 'bool') {
    return (
      <div className="cr-field" key={f.k}>
        <label>{f.label}</label>
        <select className="cr-input" value={filters[f.k] === true ? 'true' : filters[f.k] === false ? 'false' : ''}
          onChange={e => setField(f.k, e.target.value === '' ? '' : e.target.value === 'true')}>
          <option value="">全部</option>
          <option value="true">是</option>
          <option value="false">否</option>
        </select>
      </div>
    )
  }
  if (f.type === 'range') {
    return (
      <div className="cr-field" key={f.k}>
        <label>{f.label}</label>
        <div className="cr-range-row">
          <input className="cr-input" type="number" placeholder={f.ph?.[0] || '最小'} value={filters[f.min] ?? ''} onChange={e => setField(f.min, e.target.value)} />
          <span>—</span>
          <input className="cr-input" type="number" placeholder={f.ph?.[1] || '最大'} value={filters[f.max] ?? ''} onChange={e => setField(f.max, e.target.value)} />
        </div>
      </div>
    )
  }
  if (f.type === 'dateRange') {
    return (
      <div className="cr-field" key={f.k}>
        <label>{f.label}</label>
        <div className="cr-range-row">
          <input className="cr-input" type="date" value={filters[f.min] || ''} onChange={e => setField(f.min, e.target.value)} />
          <span>—</span>
          <input className="cr-input" type="date" value={filters[f.max] || ''} onChange={e => setField(f.max, e.target.value)} />
        </div>
      </div>
    )
  }
  if (f.type === 'multi') {
    const values = filters[f.k] || []
    return (
      <div className={`cr-field ${f.full ? 'full' : ''}`} key={f.k}>
        <label>{f.label}</label>
        <div className="cr-checkbox-group">
          {LEVELS.map(k => {
            const active = values.includes(k)
            return (
              <label className={`cr-chip-check ${active ? 'active' : ''}`} key={k}>
                <input type="checkbox" checked={active}
                  onChange={() => setField(f.k, active ? values.filter(v => v !== k) : [...values, k])} />
                <span className={`cr-risk-tag ${LEVEL_CLASS[k]}`}><span className="cr-dot" />{LEVEL_LABEL[k]}</span>
              </label>
            )
          })}
        </div>
      </div>
    )
  }
  return null
}

/* ── 详情抽屉内容 ─────────────────────────────────────────── */
function DetailBody({ d }) {
  const r = d.row
  const c = d.current
  const item = (k, v) => (
    <div className="cr-detail-item" key={k}>
      <span className="k">{k}</span>
      <span className="v">{v == null || v === '' ? '—' : v}</span>
    </div>
  )
  const records = (title, list, fields) => (
    <div className="cr-detail-section">
      <h4>{title}</h4>
      {list?.length ? (
        <div className="cr-record-list">
          {list.map((rec, i) => (
            <div className="cr-record-item" key={i}>
              <b>{title}</b>
              {fields(rec).map(([k, v]) => <div className="meta" key={k}>{k}：{v == null || v === '' ? '—' : v}</div>)}
            </div>
          ))}
        </div>
      ) : <div className="cr-empty-hint">暂无相关记录</div>}
    </div>
  )

  return (
    <div>
      <div className="cr-detail-section">
        <h4>主体登记信息</h4>
        <div className="cr-detail-grid">
          {item('经营主体名称', r.name)}
          {item('统一社会信用代码', r.creditCode)}
          {item('主体类型', r.entityType)}
          {item('企业类型', r.enterpriseType)}
          {item('所属行业', r.industry)}
          {item('登记机关', r.registrationAuthority)}
          {item('登记状态', r.registrationStatus)}
          {item('成立日期', r.establishmentDate)}
          {item('法定代表人/负责人（关联字段）', r.legalRepresentative)}
          {item('注册资本（万元）', r.registeredCapital)}
          {item('住所/经营场所', r.region)}
          {item('经营期限', r.businessTerm)}
        </div>
      </div>

      <div className="cr-detail-section">
        <h4>信用风险分类结果</h4>
        <div className="cr-detail-grid">
          <div className="cr-detail-item">
            <span className="k">分类等级</span>
            <span className="v"><span className={`cr-risk-tag ${LEVEL_CLASS[c.riskLevel]}`}><span className="cr-dot" />{c.riskLevelLabel}</span></span>
          </div>
          {item('风险分值', `${c.riskScore} / 100`)}
          {item('分类指标体系', c.classificationSystem)}
          {item('分类结果状态', c.classificationStatus)}
          {item('分类日期', c.classificationDate)}
          {item('有效期至', c.validUntil)}
          {item('差异化监管措施', c.supervisionMeasure)}
          {item('抽查频次', c.inspectionFrequency)}
          {item('重点监管名单', c.keySupervisionList ? '是' : '否')}
          {item('风险预警', c.hasWarning ? (c.warningLevel || '有') : '无')}
          {item('风险成因标签', c.riskCauseTag)}
          {item('年度报告公示状态', c.annualReportStatus)}
        </div>
      </div>

      <div className="cr-detail-section">
        <h4>风险分析与监管建议</h4>
        <p className="cr-analysis-text">{d.analysis}</p>
      </div>

      <div className="cr-detail-section">
        <h4>风险分类变动记录</h4>
        <div className="cr-timeline">
          {d.history.map((h, i) => (
            <div className="cr-timeline-item" key={i}>
              <div className="t">{h.classificationDate}</div>
              <div className="d">{h.riskLevelLabel}，分值 {h.riskScore} · {h.classificationSystem}</div>
            </div>
          ))}
        </div>
      </div>

      {records('经营异常名录记录', d.abnormalRecords, x => [['状态', x.status], ['列入原因', x.reason], ['列入日期', x.listDate], ['移出日期', x.removeDate]])}
      {records('严重违法失信记录', d.violationRecords, x => [['状态', x.status], ['列入原因', x.reason], ['列入日期', x.listDate], ['移出日期', x.removeDate]])}
      {records('行政处罚记录', d.penaltyRecords, x => [['处罚类型', x.penaltyType], ['处罚金额（万元）', x.amount], ['处罚机关', x.authority], ['处罚日期', x.penaltyDate], ['信用修复', x.creditRepairStatus], ['失信惩戒', x.dishonestyPunishment]])}
      {records('抽查检查记录', d.inspectionRecords, x => [['任务名称', x.taskName], ['检查结果', x.result], ['检查日期', x.inspectionDate], ['实施机关', x.authority]])}
      {records('许可资质记录', d.licenseRecords, x => [['许可类型', x.licenseType], ['许可证编号', x.licenseNo], ['状态', x.status], ['有效期至', x.validUntil]])}
    </div>
  )
}
