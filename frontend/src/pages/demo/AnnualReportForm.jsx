import React, { useState, useEffect, useLayoutEffect, useMemo, useRef, useCallback } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import {
  Button, Input, Select, Radio, Checkbox, DatePicker, InputNumber,
  Progress, Tag, Modal, message, Upload, Tooltip, Table, Switch,
} from 'antd'
import {
  LeftOutlined, SaveOutlined, CheckCircleFilled, LockOutlined, EditOutlined,
  RobotOutlined, SendOutlined, PaperClipOutlined, DeleteOutlined,
  FileTextOutlined, HistoryOutlined, DownOutlined, EyeOutlined,
  DatabaseOutlined, ReloadOutlined, CloseOutlined, HolderOutlined, StopOutlined,
  SwapOutlined,
} from '@ant-design/icons'
import dayjs from 'dayjs'
import { useAuth } from '../../context'
import apiClient from '../../services/api'
import GovShell from './GovShell'
import CompletedReportModal from './CompletedReportModal'
import { typeLabelOf } from '../../data/enterpriseUsers'
import { validateValue } from '../../data/validationRules'
import { normalizeOptions, cleanFieldName } from '../../data/formOptions'
import './AnnualReportForm.css'

const { TextArea } = Input
const { Option } = Select

const STATUS_META = {
  draft: { label: '草稿', color: 'default' },
  filling: { label: '填报中', color: 'blue' },
  pending: { label: '待提交', color: 'orange' },
  submitted: { label: '已提交', color: 'green' },
  published: { label: '已公示', color: 'success' },
}

const QUICK_QUESTIONS = [
  { key: 'progress', label: '我现在填到哪一步了？', text: '请告诉我当前报告的填报进度和下一步应该填写哪些信息项' },
  { key: 'missing', label: '还有哪些必填项没填？', text: '请列出当前报告中还未填写的必填信息项，并说明填写要求' },
  { key: 'guide', label: '帮我推荐从业人数的填写值', text: '请根据用户信息和已填数据，推荐「从业人数」的合理填报值并说明依据' },
  { key: 'interface', label: '根据接口数据推荐填写值', text: '请根据接口取数建议，为当前报告推荐可填写的信息项值，并说明每个建议的数据来源' },
  { key: 'check', label: '帮我检查已填信息是否有误', text: '请检查当前报告已填写的信息项是否符合校验要求，指出需要修改的内容' },
]

/**
 * 源表值域项 → { label, value }。
 * 兼容对象与带编码前缀的字符串（"1 是" → label "是" / value "1"），
 * 避免把编码一起显示在下拉/单选的名称里。
 */
const parseOptions = normalizeOptions

const nonEmpty = (v) => v !== undefined && v !== null && String(v).trim() !== ''

/** 数字字段的值归一化：接口/历史回填的 "4780.00" 等字符串统一转成 Number，
 *  避免 antd InputNumber 持有字符串值、以及整数校验被误判。 */
const normalizeFieldValue = (field, value) => {
  if ((field?.field_type || field?.type) !== 'number') return value
  if (typeof value === 'number') return value
  if (typeof value !== 'string' || !value.trim()) return value
  const n = Number(value.trim().replace(/,/g, ''))
  return Number.isFinite(n) ? n : value
}

/** 流式输出过程中屏蔽结构化同步指令，避免用户看到 JSON 指令行 */
const stripSyncLines = (text) => {
  const s = String(text || '')
  const idx = s.search(/(?:PLATFORM_SYNC_JSON|FIELD_FILLS_JSON)\s*:/)
  return idx >= 0 ? s.slice(0, idx).trimEnd() : s
}

/**
 * 信息项下的来源说明：去掉接口编码与取数时间，只保留「平台 · 接口名」等可读信息。
 * 后端 source_label 已是干净文本，这里用于兼容之前已保存进表单的旧值
 * （形如「市场主体综合管理平台 · 市场主体 M1 · 2026-11-30」）。
 */
const cleanSourceText = (s) => {
  const text = String(s || '').trim()
  if (!text) return text
  const kept = text.split(' · ')
    .map(seg => seg.trim())
    .filter(t => t && !/^\d{4}-\d{2}-\d{2}/.test(t))
    .map(t => t.replace(/\s+[A-Z]{1,3}\d+$/, ''))
    .filter(Boolean)
  return kept.length ? kept.join(' · ') : text
}

/** 取数来源侧边面板：复用「边问边填」页的取数通道、差异建议与回填能力 */
function SourcePanel({ open, onClose, onFill, values, resolveCode, entityId, onFetched }) {
  const [sources, setSources] = useState([])
  const [suggestions, setSuggestions] = useState([])
  const [mode, setMode] = useState('success')
  const [calls, setCalls] = useState([])
  const [trace, setTrace] = useState('')
  const [fetching, setFetching] = useState(false)
  const [pending, setPending] = useState(null)

  const load = useCallback(async () => {
    try {
      const [s, sug] = await Promise.all([
        apiClient.listIntegrationSources(), apiClient.integrationSuggestions({}),
      ])
      setSources(s.data || [])
      setSuggestions(sug.data?.items || [])
    } catch { message.error('取数来源加载失败') }
  }, [])
  useEffect(() => { load() }, [load])

  // 取数通道按「数据来源（平台/部门）」分组展示
  const sourceGroups = useMemo(() => {
    const map = new Map()
    ;(sources || []).forEach((s) => {
      const key = s.department || '其他来源'
      if (!map.has(key)) map.set(key, [])
      map.get(key).push(s)
    })
    return Array.from(map, ([name, items]) => ({ name, items }))
  }, [sources])

  const fetchData = async () => {
    setFetching(true)
    try {
      const res = await apiClient.fetchIntegrationSources({
        source_codes: sources.map(s => s.code), mode,
        entity_id: entityId || 'DEMO-CZ-0001',
      })
      setTrace(res.data?.trace_id || '')
      const c = await apiClient.listIntegrationCalls({ trace_id: res.data?.trace_id })
      setCalls(c.data || [])
      // 重新取数后同步刷新取数建议，并通知填报页刷新「可复用数据」弹窗的接口候选，
      // 避免弹窗停留在页面加载时的旧快照
      try {
        const s = await apiClient.integrationSuggestions({})
        setSuggestions(s.data?.items || [])
      } catch { /* 建议不可用时保留原列表 */ }
      onFetched?.()
      message.success(mode === 'success'
        ? '取数完成'
        : `接口${mode === 'timeout' ? '超时' : '无授权'}，已按降级策略处理`)
    } catch { message.error('取数失败') } finally { setFetching(false) }
  }

  const fillItem = (item) => {
    const code = resolveCode(item)
    if (!code) { message.warning('未找到对应的表单信息项'); return }
    onFill(code, item.suggested, item.source_label || `接口回填 · ${item.source || ''}`)
    message.success(`已将「${item.field}」的取数建议回填到表单`)
  }
  // 所有回填都需用户二次确认
  const doFill = (item) => setPending(item)
  const currentOf = (item) => {
    const code = resolveCode(item)
    if (!code) return '—'
    const v = values[code]
    return v !== undefined && v !== null && String(v).trim() !== '' ? v : '未填写'
  }
  /** 差异按当前表单值与建议值实时计算，不再使用接口返回的固定演示值 */
  const diffOf = (item) => {
    const cur = Number(String(currentOf(item)).replace(/,/g, ''))
    const sug = Number(item.suggested)
    if (!item.suggested || !Number.isFinite(cur) || !Number.isFinite(sug) || cur === 0) {
      return { text: item.diff || '—', warn: item.level === 'warn' }
    }
    const pct = (sug - cur) / Math.abs(cur) * 100
    const threshold = Number(String(item.threshold || '').replace(/[^0-9.]/g, ''))
    return {
      text: `${pct > 0 ? '+' : ''}${pct.toFixed(1)}%`,
      warn: Number.isFinite(threshold) ? Math.abs(pct) > threshold : item.level === 'warn',
    }
  }

  return (
    <div className={`af-src ${open ? 'af-src-open' : ''}`} aria-hidden={!open}>
      <div className="af-src-head">
        <div className="af-src-title"><DatabaseOutlined /> 取数来源面板</div>
        <Button type="text" size="small" icon={<CloseOutlined />} aria-label="关闭取数来源" onClick={onClose} />
      </div>
      <div className="af-src-body">
        <div className="af-src-toolbar">
          <Select size="small" style={{ width: 118 }} value={mode} onChange={setMode}
            options={[
              { label: '取数成功', value: 'success' },
              { label: '接口超时', value: 'timeout' },
              { label: '无授权', value: 'unauthorized' },
            ]} />
          <Button size="small" className="af-history-entry-btn" icon={<ReloadOutlined />}
            loading={fetching} onClick={fetchData}>重新取数</Button>
          {trace && <Tooltip title={trace}><span className="af-src-trace">traceId {String(trace).slice(0, 8)}…</span></Tooltip>}
        </div>

        <div className="af-src-block-title">取数通道（按来源分组）</div>
        {sourceGroups.map(g => (
          <div className="af-src-group" key={g.name}>
            <div className="af-src-group-name">
              {g.name}<span>{g.items.length} 个接口</span>
            </div>
            <Table size="small" rowKey="code" pagination={false} tableLayout="fixed" className="af-src-table"
              dataSource={g.items}
              columns={[
                { title: '接口', dataIndex: 'code', width: 48 },
                { title: '数据来源', dataIndex: 'name', render: (v, r) => (
                  <Tooltip title={<div className="af-src-tip">
                    <b>{v}</b>
                    <div>来源：{r.department}</div>
                    <div>方式：{r.method || 'REST'} · 返回 {r.last_count || 0} 项</div>
                    {(r.fields || []).length > 0 && <div>信息项：{r.fields.join('、')}</div>}
                  </div>}>
                    <div className="af-src-cell-main af-nowrap">{v}</div>
                    <div className="af-src-cell-sub af-nowrap">
                      {(r.fields || []).join('、') || r.method || r.department}
                    </div>
                  </Tooltip>
                ) },
                { title: '状态', dataIndex: 'last_status', width: 66, render: v => (
                  <span className={`af-src-status ${v === 'success' ? 'ok' : v === 'timeout' ? 'warn' : 'bad'}`}>{v === 'success' ? '成功' : v === 'timeout' ? '超时' : v || '—'}</span>
                ) },
                { title: '条数', dataIndex: 'last_count', width: 42, align: 'right' },
              ]} />
          </div>
        ))}

        <div className="af-src-block-title">差异规则与回填建议</div>
        <Table size="small" rowKey="field" pagination={false} tableLayout="fixed" className="af-src-table"
          dataSource={suggestions}
          columns={[
            { title: '字段', dataIndex: 'field', width: 220, render: (v, r) => (
              <Tooltip title={<div className="af-src-tip">
                <b>{v}</b>
                <div>来源：{r.source}</div>
                <div>口径：{r.advice}</div>
                <div>建议值：{String(r.suggested)} · 阈值 {r.threshold || '—'}</div>
              </div>}>
                <div className="af-src-cell-main af-nowrap">{v}</div>
                <div className="af-src-cell-sub af-nowrap">{r.source} · {r.advice}</div>
              </Tooltip>
            ) },
            { title: '当前 → 建议', key: 'cmp', width: 108, align: 'right', render: (_, r) => (
              <Tooltip title={`当前：${String(currentOf(r))} → 建议：${String(r.suggested)}`}>
                <span className="af-src-cmp"><span>{String(currentOf(r))}</span><i>→</i><b>{String(r.suggested)}</b></span>
              </Tooltip>
            ) },
            { title: '差异', key: 'diff', width: 56, align: 'right', render: (_, r) => {
              const d = diffOf(r)
              return <span className={d.warn ? 'af-src-diff-warn' : 'af-src-diff-ok'}>{d.text}</span>
            } },
            { title: '操作', key: 'op', width: 48, render: (_, r) => (
              <Tooltip title={resolveCode(r) ? '' : '当前表单无对应信息项'}>
                <span>
                  <Button size="small" className="af-history-entry-btn af-src-fill-btn"
                    disabled={!resolveCode(r)} onClick={() => doFill(r)}>
                    {r.level === 'warn' ? '确认' : '填入'}
                  </Button>
                </span>
              </Tooltip>
            ) },
          ]} />

        {calls.length > 0 && (
          <>
            <div className="af-src-block-title">调用记录（含接口返回数据）</div>
            <Table size="small" rowKey="id" pagination={false} tableLayout="fixed" className="af-src-table"
              dataSource={calls.slice(0, 12)}
              columns={[
                { title: '接口', dataIndex: 'source_code', width: 58 },
                { title: '状态', dataIndex: 'status', width: 56 },
                { title: '耗时', dataIndex: 'duration_ms', width: 52, align: 'right', render: v => `${v}ms` },
                { title: '返回数据', dataIndex: 'values', render: v => {
                  const entries = Object.entries(v || {})
                  if (!entries.length) return '—'
                  const brief = entries.slice(0, 2).map(([k, x]) => `${k}：${x}`).join('；')
                  return (
                    <Tooltip title={<div className="af-src-values-tip">
                      {entries.map(([k, x]) => <div key={k}>{k}：{String(x)}</div>)}
                    </div>}>
                      <span className="af-src-values-brief af-nowrap-inline">
                        {brief}{entries.length > 2 ? ` …共 ${entries.length} 项` : ''}
                      </span>
                    </Tooltip>
                  )
                } },
                { title: '说明', dataIndex: 'message', width: 120, render: v => (
                  <Tooltip title={v || '—'}>
                    <span className="af-nowrap-inline">{v || '—'}</span>
                  </Tooltip>
                ) },
              ]} />
          </>
        )}
      </div>

      <Modal title="确认回填取数建议" open={!!pending} onCancel={() => setPending(null)}
        okText="确认回填" cancelText="取消"
        okButtonProps={{ className: 'af-history-apply-btn' }}
        cancelButtonProps={{ className: 'af-history-cancel-btn' }}
        onOk={() => { fillItem(pending); setPending(null) }}>
        {pending && <div className="af-src-confirm">
          将把「{pending.field}」的当前值 <b>{String(currentOf(pending))}</b> 替换为接口建议值
          <b>{String(pending.suggested)}</b>（来源：{pending.source_label || pending.source}）。
          <>差异 <b>{diffOf(pending).text}</b>{pending.threshold ? `（阈值 ${pending.threshold}）` : ''}。</>
          {pending.advice}
        </div>}
      </Modal>
    </div>
  )
}

export default function AnnualReportForm() {
  const nav = useNavigate()
  const location = useLocation()
  const { user, logout } = useAuth()
  const reportId = Number(new URLSearchParams(location.search).get('report')) || null
  const companyType = user?.companyTypeKey || user?.company_type || 'private_company'
  const typeLabel = typeLabelOf(companyType)

  const [report, setReport] = useState(null)
  // 已公示年报为只读：字段禁用、隐藏提交/取数来源、聊天禁止回填
  const readOnly = report?.status === 'published'
  const [groups, setGroups] = useState([])
  const [linkage, setLinkage] = useState([])
  const [allFields, setAllFields] = useState([])
  const [values, setValues] = useState({})
  const [errors, setErrors] = useState({})
  const [dirty, setDirty] = useState(false)
  const [savedAt, setSavedAt] = useState(null)
  const [leaveOpen, setLeaveOpen] = useState(false)
  const [loading, setLoading] = useState(true)

  // 已公示年报查看完整内容弹窗
  const [viewOpen, setViewOpen] = useState(false)
  // 填报中「预览完整表单」：复用查看弹窗的渲染，但消费本地表单数据
  const [previewOpen, setPreviewOpen] = useState(false)

  // 历史填报数据（相同编码的信息项）复制弹窗：按需打开，不再进入页面自动弹出
  const [historyMatches, setHistoryMatches] = useState([])
  // 单个信息项的多来源选择与回填
  const [singleSourceOpen, setSingleSourceOpen] = useState(false)
  const [singleSourceCode, setSingleSourceCode] = useState(null)
  const [singleSourceChoice, setSingleSourceChoice] = useState(0)
  const [historyOpen, setHistoryOpen] = useState(false)
  // 弹窗作用域：{ code: 'all' } 全报告；{ code: 步骤 code, name: 步骤名 } 仅该步骤
  const [historyScope, setHistoryScope] = useState({ code: 'all', name: '' })
  const [historyChecked, setHistoryChecked] = useState({})
  const [historyChoice, setHistoryChoice] = useState({})
  const [historyBusy, setHistoryBusy] = useState(false)
  // 重新拉取可复用数据时的加载态（重新取数后 / 打开弹窗时会触发）
  const [historyRefreshing, setHistoryRefreshing] = useState(false)
  // 弹窗内按步骤分组的展开状态（默认全部展开）
  const [historyCollapsed, setHistoryCollapsed] = useState({})

  // 表单步骤卡片的展开/收起状态（默认全部展开）
  const [collapsedGroups, setCollapsedGroups] = useState({})

  // 取数来源侧边面板与悬浮按钮位置
  const [sourceOpen, setSourceOpen] = useState(false)
  const [dockTop, setDockTop] = useState(() => {
    const h = window.innerHeight || 800
    return Math.round(Math.min(h - 160, Math.max(120, h * 0.38)))
  })
  const dockDragRef = useRef(null)
  const dockMovedRef = useRef(false)
  const dockBtnRef = useRef(null)

  // 回填字段高亮：code -> 时间戳，2.6 秒后自动移除
  const [flashFields, setFlashFields] = useState({})
  const flashTimersRef = useRef({})
  useEffect(() => () => {
    Object.values(flashTimersRef.current).forEach(clearTimeout)
  }, [])

  // 聊天
  const [models, setModels] = useState([])
  const [modelId, setModelId] = useState(null)
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const [pendingFile, setPendingFile] = useState(null)
  const [activeField, setActiveField] = useState(null)
  const [chatWidth, setChatWidth] = useState(() => {
    const saved = Number(localStorage.getItem('annualFormChatWidth'))
    return saved >= 360 && saved <= 820 ? saved : 580
  })
  const [chatMaxHeight, setChatMaxHeight] = useState(null)
  // 聊天中的接口推荐与回填确认
  const [chatFillPending, setChatFillPending] = useState(null)
  const chatRef = useRef(null)
  const chatPanelRef = useRef(null)
  const layoutRef = useRef(null)
  const fileRef = useRef(null)
  const saveTimerRef = useRef(null)
  const draggingRef = useRef(false)
  const chatAbortRef = useRef(null)

  /** 重新拉取可复用数据（历史表单 / 接口取数候选）。
   *  页面初始化、重新取数完成、每次打开弹窗都会调用，避免弹窗停留在旧快照。
   *  返回最新列表；接口不可用时返回 null，保留已有缓存不阻断填报。 */
  const refreshHistoryMatches = useCallback(async (rid, isStale) => {
    if (!rid) return null
    try {
      const hm = await apiClient.getAnnualReportHistoryMatches(rid)
      if (isStale && isStale()) return null   // 报告已切换，丢弃过期响应
      const matches = hm.data?.fields || []
      setHistoryMatches(matches)
      // 保留用户已做的勾选 / 来源选择；候选数变少时把索引收敛到有效范围
      setHistoryChecked(prev => {
        const next = {}
        matches.forEach(f => { next[f.code] = prev[f.code] ?? true })
        return next
      })
      setHistoryChoice(prev => {
        const next = {}
        matches.forEach(f => {
          const max = Math.max((f.candidates || []).length - 1, 0)
          next[f.code] = Math.min(prev[f.code] ?? 0, max)
        })
        return next
      })
      return matches
    } catch {
      return null
    }
  }, [])

  // ── 载入报告 / 模板信息项 / 规则 / 默认模型 ────────────────────────────
  useEffect(() => {
    let cancelled = false
    const load = async () => {
      // 未指定报告编号时先回到年度报告主页，由用户选择要填写的报告，
      // 不再默认打开第一份报告的表单详情页。
      if (!reportId) {
        nav('/u/reports', { replace: true })
        return
      }
      setLoading(true)
      try {
        const [reportRes, modelRes] = await Promise.all([
          apiClient.listAnnualReports(), apiClient.getFillingModels(),
        ])
        if (cancelled) return
        // 只打开 URL 中明确指定的报告；找不到时回列表页，不兜底到其它报告
        const found = (reportRes.data || []).find(r => r.id === reportId)
        if (!found) {
          message.warning('报告不存在，请选择年度报告')
          nav('/u/reports', { replace: true })
          return
        }
        setReport(found)
        const ms = (modelRes.data || []).filter(m =>
          ['text', 'chat'].includes(String(m.model_type || '').toLowerCase()))
        setModels(ms)
        setModelId(ms.find(m => m.is_default)?.id || ms[0]?.id || null)

        const [recordRes, versionRes] = await Promise.all([
          apiClient.getRecordFields(found.record_id),
          apiClient.getVersion(found.template_id),
        ])
        if (cancelled) return
        const versions = versionRes.data || []
        const version = versions.find(v => v.is_published) || versions[versions.length - 1] || {}
        const vf = version.fields || []
        const steps = vf.filter(f => f.field_type === 'step' || f.type === 'step')
        setLinkage(version.linkage || [])
        setAllFields(vf)

        const flatFields = vf.filter(f => f.field_type !== 'step' && f.type !== 'step')
        const builtGroups = steps.map((s, idx) => ({
          ...s,
          index: idx + 1,
          fields: flatFields.filter(f => f.parent_id === s.id || f.parent === s.code),
        }))
        // 未归属任何步骤的字段多为历史模板残留（与分组合并后字段重复），
        // 仅在模板完全没有分组时才兜底成「其他信息项」，避免同名字段被重复采集。
        const orphans = flatFields.filter(f =>
          !steps.some(s => f.parent_id === s.id || f.parent === s.code))
        if (orphans.length && !builtGroups.some(g => g.fields.length)) {
          builtGroups.push({ id: 'other', code: 'OTHER', name: '其他信息项',
            index: builtGroups.length + 1, fields: orphans })
        }
        setGroups(builtGroups)

        const recordRes2 = await apiClient.getRecord(found.record_id)
        if (cancelled) return
        const savedData = recordRes2.data?.data || {}
        const auto = {
          ANCHEYEAR: `${found.year}年度`,
          ENTNAME: user?.display_name || '',
          UNISCID: user?.unifiedCreditCode || user?.unified_credit_code || user?.username || '',
          NAME: user?.legalPerson || user?.legal_person || '',
          TEL: user?.businessPhone || user?.business_phone || user?.phone || '',
          EMAIL: user?.email || '',
          ADDR: user?.businessAddress || user?.business_address || '',
          POSTALCODE: user?.postalCode || user?.postal_code || '',
          BUSST: user?.operatingStatus || user?.operating_status || '1',
          HOLDINGSMSG: user?.holdingType || user?.holding_type || '3',
          EMPNUM: user?.empNum ?? user?.emp_num,
          WOMEMPNUM: user?.femaleEmpNum ?? user?.female_emp_num,
          FUNDAM: (user?.registeredCapital || user?.registered_capital)
            ? Number(String(user.registeredCapital || user.registered_capital).replace(/[^\d.]/g, '')) : undefined,
          MAINBUSIACT: user?.mainBusiness || '',
        }
        const merged = { ...auto }
        Object.keys(savedData).forEach((k) => {
          if (nonEmpty(savedData[k])) {
            merged[k] = normalizeFieldValue(allFields.find(f => f.code === k), savedData[k])
          }
        })
        setValues(merged)

        // 预加载可复用历史数据（相同编码的信息项），由进度栏 / 步骤栏按钮按需打开弹窗
        await refreshHistoryMatches(found.id, () => cancelled)
      } catch (e) {
        message.error(e?.message || '加载报告失败')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => { cancelled = true }
  }, [reportId, nav, user, refreshHistoryMatches])

  // ── 规则：按登录用户/表单字段决定分组可见性（仅来自所选模板） ─────────────
  // 模板中没有「附加填报事项」节点，因此忽略历史版本里由源资料派生的
  // USER.extraFlags 规则，所有分组一律以模板本身为准。
  const templateLinkage = useMemo(
    () => linkage.filter(r => r.trigger_field !== 'USER.extraFlags'),
    [linkage]
  )

  // 模板版本里可能存在没有子字段的「占位步骤」（如 step_basic 等空壳节点），
  // 这类空分组不应出现在填报页，否则会出现「0 项」的空卡片。
  const candidateGroups = useMemo(() => {
    const hasFields = groups.some(g => g.fields.length > 0)
    if (!hasFields) return groups
    return groups.filter(g => g.fields.length > 0
      || templateLinkage.some(r => r.target_field === g.code))
  }, [groups, templateLinkage])

  const visibleGroups = useMemo(() => candidateGroups
    .filter((g) => {
      const rules = templateLinkage.filter(r => r.target_field === g.code)
      if (!rules.length) return true
      return rules.every((r) => {
        const allowed = String(r.trigger_value || '').split(',').map(s => s.trim()).filter(Boolean)
        const trigger = String(r.trigger_field || '')
        let current = ''
        if (trigger === 'USER.companyTypeKey') current = companyType
        else if (trigger.startsWith('USER.')) current = String(user?.[trigger.slice(5)] ?? '')
        else current = String(values[trigger] ?? '')
        // trigger_value 为空表示「无适用主体」，该步骤对当前主体不展示
        return allowed.some(a => current === a || current.includes(a))
      })
    })
    // 步骤号按「当前实际可见的步骤」重新连续编号：企业类型/联动规则会隐藏
    // 部分步骤，若沿用模板原始序号会出现 1、5、9 这类跳跃。
    .map((g, i) => ({ ...g, index: i + 1 })),
  [candidateGroups, templateLinkage, companyType, user, values])

  // ── 进度 / 校验 ────────────────────────────────────────────────────────
  const progressInfo = useMemo(() => {
    const fields = visibleGroups.flatMap(g => g.fields)
    const required = fields.filter(f => f.required)
    const done = required.filter(f => nonEmpty(values[f.code])).length
    const total = fields.length
    const filled = fields.filter(f => nonEmpty(values[f.code])).length
    return {
      requiredDone: done, requiredTotal: required.length,
      done: filled, total,
      percent: total ? Math.round(filled / total * 100) : 0,
    }
  }, [visibleGroups, values])

  const validateField = (f, v) => {
    if (f.required && !nonEmpty(v)) return '此项为必填项'
    return validateValue(f.validation_rule, v)
  }

  const setField = (code, v, field) => {
    if (readOnly) return
    setValues((prev) => {
      const next = { ...prev, [code]: v }
      // 用户手动改动后，原先的回填来源不再成立
      if (Object.prototype.hasOwnProperty.call(next, `${code}__source`)) {
        delete next[`${code}__source`]
      }
      return next
    })
    setDirty(true)
    if (field) setErrors(prev => ({ ...prev, [code]: validateField(field, v) }))
  }

  // ── 步骤 / 信息项级「是否公示」：模板设为自行选择时按 code 存 {code}__public ──
  // 默认未记录即视为公示（'1'），关闭开关写 '0'；预览、查看年报、PDF 均据此过滤。
  const isFieldPublic = (code) => values[`${code}__public`] !== '0'
  const setFieldPublic = (code, checked) => {
    if (readOnly) return
    setValues(prev => ({ ...prev, [`${code}__public`]: checked ? '1' : '0' }))
    setDirty(true)
  }

  // ── 回填：字段高亮 + 来源标注（复用历史 / 取数接口共用） ────────────────
  const flashField = (code) => {
    setFlashFields(prev => ({ ...prev, [code]: Date.now() }))
    if (flashTimersRef.current[code]) clearTimeout(flashTimersRef.current[code])
    flashTimersRef.current[code] = setTimeout(() => {
      setFlashFields((prev) => {
        const next = { ...prev }
        delete next[code]
        return next
      })
      delete flashTimersRef.current[code]
    }, 2600)
  }

  const fillField = (code, value, sourceLabel) => {
    if (!code || readOnly) return
    const normalized = normalizeFieldValue(allFields.find(f => f.code === code), value)
    setValues(prev => ({ ...prev, [code]: normalized, [`${code}__source`]: sourceLabel || '接口回填' }))
    setDirty(true)
    setErrors(prev => ({ ...prev, [code]: undefined }))
    // 若该字段所在步骤被收起，自动展开并滚动到字段位置
    const g = visibleGroups.find(x => x.fields.some(f => f.code === code))
    if (g) setCollapsedGroups(prev => ({ ...prev, [g.code]: false }))
    flashField(code)
    setTimeout(() => {
      const el = document.querySelector(`.af-main .af-field[data-code="${code}"]`)
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }, 60)
  }

  /** 建议项 → 表单字段编码：优先编码，其次按清洗后的字段名匹配 */
  const resolveCode = (item) => {
    if (item?.code && allFields.some(f => f.code === item.code)) return item.code
    const name = cleanFieldName(item?.field || '')
    const byName = name && allFields.find(f => cleanFieldName(f.name || '') === name)
    return byName?.code || item?.code || null
  }

  // 拖拽上限按按钮实际高度计算（内容自适应，缩放/小屏下高度会变，不能写死）
  const dockMaxTop = useCallback(() => {
    const btnH = dockBtnRef.current?.offsetHeight || 120
    return Math.max(12, (window.innerHeight || 800) - btnH - 12)
  }, [])
  // 悬浮按钮上下拖拽：只改位置，位移超过 3px 不视为点击
  const onDockDrag = useCallback((e) => {
    const start = dockDragRef.current
    if (!start) return
    if (Math.abs(e.clientY - start.y) > 3) dockMovedRef.current = true
    if (!dockMovedRef.current) return
    // 悬浮按钮相对视口定位，拖拽范围按视口高度计算
    const max = dockMaxTop()
    setDockTop(Math.max(12, Math.min(start.top + e.clientY - start.y, max)))
  }, [dockMaxTop])
  const stopDockDrag = useCallback(() => {
    dockDragRef.current = null
    window.removeEventListener('mousemove', onDockDrag)
    window.removeEventListener('mouseup', stopDockDrag)
  }, [onDockDrag])
  const startDockDrag = (e) => {
    e.preventDefault()
    dockDragRef.current = { y: e.clientY, top: dockTop }
    dockMovedRef.current = false
    window.addEventListener('mousemove', onDockDrag)
    window.addEventListener('mouseup', stopDockDrag)
  }
  useEffect(() => {
    const onResize = () => {
      const max = dockMaxTop()
      setDockTop(t => Math.max(12, Math.min(t, max)))
    }
    // 挂载时按按钮真实高度 clamp 一次，保证首屏（尤其笔记本小屏）不越界
    onResize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      window.removeEventListener('mousemove', onDockDrag)
      window.removeEventListener('mouseup', stopDockDrag)
    }
  }, [onDockDrag, stopDockDrag, dockMaxTop])

  // ── 实时保存（含状态与进度） ───────────────────────────────────────────
  const saveNow = useCallback(async (nextValues = values, nextStatus = null, options = {}) => {
    // 已公示年报只读：不允许任何写库（含聊天前的同步保存），避免改变公示内容
    if (!report || readOnly) return false
    const groupsNow = visibleGroups
    const fields = groupsNow.flatMap(g => g.fields)
    const filled = fields.filter(f => nonEmpty(nextValues[f.code])).length
    const percent = fields.length ? Math.round(filled / fields.length * 100) : 0
    const status = nextStatus
      || (report.status === 'draft' && percent > 0 ? 'filling' : (report.status || 'draft'))
    try {
      await apiClient.saveRecord(report.record_id, { data: nextValues, progress: percent, status })
      await apiClient.updateAnnualReport(report.id, { progress: percent, status })
      setReport(prev => prev ? { ...prev, progress: percent, status } : prev)
      setDirty(false)
      setSavedAt(new Date())
      return true
    } catch (e) {
      if (!options.silent) message.error('保存失败，请稍后重试')
      return false
    }
  }, [report, values, visibleGroups, readOnly])

  useEffect(() => {
    if (!dirty || !report) return undefined
    if (saveTimerRef.current) clearTimeout(saveTimerRef.current)
    saveTimerRef.current = setTimeout(() => { saveNow() }, 900)
    return () => clearTimeout(saveTimerRef.current)
  }, [dirty, values, saveNow, report])

  // 刷新/关闭页面时提示未保存内容
  useEffect(() => {
    const handler = (e) => {
      if (!dirty) return
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [dirty])

  /** 离开页面前处理未保存内容：返回 false 表示取消离开。 */
  const confirmLeave = (okText = '保存并离开') => new Promise(resolve => {
    if (!dirty) { resolve(true); return }
    Modal.confirm({
      title: '有未保存的内容',
      content: '当前填报内容尚未保存，确定要离开吗？',
      okText, cancelText: '继续填写',
      onOk: async () => resolve(await saveNow()),
      onCancel: () => resolve(false),
    })
  })

  const goBack = async () => {
    if (!(await confirmLeave())) return
    nav('/u/reports')
  }

  /** 页面顶部外壳的退出登录：先处理未保存内容，再清除登录态 */
  const handleLogout = async () => {
    if (!(await confirmLeave('保存并退出'))) return
    logout()
    nav('/login')
  }

  const handleSubmit = async () => {
    const errs = {}
    let first = null
    // 按表单展示顺序收集，确保定位到「第一个」未通过的信息项
    for (const g of visibleGroups) {
      for (const f of g.fields) {
        const e = validateField(f, values[f.code])
        if (!e) continue
        errs[f.code] = e
        if (!first) first = { field: f, group: g, error: e }
      }
    }
    setErrors(errs)
    if (first) {
      const { field, group, error } = first
      const name = cleanFieldName(field.name)
      // 所在步骤若被收起，先展开再滚动，否则 DOM 上找不到该字段
      setCollapsedGroups(prev => ({ ...prev, [group.code]: false }))
      flashField(field.code)
      message.warning(`「${name}」${error}，已定位到该信息项`)
      setTimeout(() => {
        const el = document.querySelector(`.af-main .af-field[data-code="${field.code}"]`)
        if (!el) return
        el.scrollIntoView({ behavior: 'smooth', block: 'center' })
        const input = el.querySelector('input:not([type="hidden"]),textarea,select')
        if (input) setTimeout(() => {
          try { input.focus({ preventScroll: true }) } catch { input.focus() }
        }, 180)
      }, 80)
      return
    }
    if (await saveNow(values, 'published')) {
      message.success('年度报告已提交并公示')
      nav('/u/reports')
    }
  }

  // ── 历史填报数据复制（相同编码的信息项） ────────────────────────────────
  /** 按作用域取可复用项：全报告，或某个步骤下的信息项（按字段编码归类） */
  const matchesForScope = (scope, list = historyMatches) => {
    if (!scope || scope.code === 'all') return list
    const g = visibleGroups.find(x => String(x.code) === String(scope.code))
    if (!g) return []
    const codes = new Set(g.fields.map(f => f.code))
    return list.filter(m => codes.has(m.code))
  }
  /** 有 2 个及以上数据来源（历史表单 / 接口）的信息项：需要高亮并提供单字段来源选择 */
  const multiSourceCodes = useMemo(() => new Set(
    historyMatches.filter(m => (m.candidates || []).length > 1).map(m => m.code)
  ), [historyMatches])
  /** 可复用项按当前可见步骤归组：步骤顺序与表单一致，未归属的归入「其他信息项」 */
  const historyGroups = useMemo(() => {
    const groupOfCode = new Map()
    visibleGroups.forEach(g => g.fields.forEach(f => groupOfCode.set(f.code, g)))
    const buckets = new Map()
    const others = []
    historyMatches.forEach((m) => {
      const g = groupOfCode.get(m.code)
      if (!g) { others.push(m); return }
      if (!buckets.has(g.code)) {
        buckets.set(g.code, {
          code: g.code, index: g.index, name: cleanFieldName(g.name), items: [],
        })
      }
      buckets.get(g.code).items.push(m)
    })
    const list = visibleGroups.filter(g => buckets.has(g.code)).map(g => buckets.get(g.code))
    if (others.length) list.push({ code: '__others__', index: '', name: '其他信息项', items: others })
    return list
  }, [visibleGroups, historyMatches])

  const scopedHistoryGroups = useMemo(
    () => (historyScope.code === 'all'
      ? historyGroups
      : historyGroups.filter(g => String(g.code) === String(historyScope.code))),
    [historyGroups, historyScope]
  )
  const scopedHistoryMatches = useMemo(
    () => scopedHistoryGroups.flatMap(g => g.items),
    [scopedHistoryGroups]
  )
  /** 步骤栏图标上显示的本步骤可复用项数量 */
  const stepMatchCount = (g) => {
    const codes = new Set(g.fields.map(f => f.code))
    return historyMatches.filter(m => codes.has(m.code)).length
  }
  /** 按需打开弹窗：先重新拉取最新可复用数据（重新取数后的接口候选会同步更新），
   *  再按本作用域重置勾选与来源选择；刷新失败时退回已有缓存。 */
  const openHistory = async (scope = { code: 'all', name: '' }) => {
    setHistoryRefreshing(true)
    const latest = await refreshHistoryMatches(reportId)
    setHistoryRefreshing(false)
    const list = matchesForScope(scope, latest || historyMatches)
    if (!list.length) {
      message.info(scope.code === 'all'
        ? '暂无可复用的历史填报数据'
        : '本步骤暂无可复用的历史填报数据')
      return
    }
    setHistoryScope(scope)
    // 默认只勾选当前表单未填写的信息项，避免一键复用时覆盖已填内容
    setHistoryChecked(Object.fromEntries(
      list.map(f => [f.code, !nonEmpty(currentValueOf(f))])
    ))
    setHistoryChoice(Object.fromEntries(list.map(f => [f.code, 0])))
    setHistoryCollapsed({})
    setHistoryOpen(true)
  }

  const toggleGroup = (code) => setCollapsedGroups(prev => ({ ...prev, [code]: !prev[code] }))
  const allGroupsCollapsed = visibleGroups.length > 0
    && visibleGroups.every(g => collapsedGroups[g.code])
  const toggleAllGroups = () => setCollapsedGroups(
    allGroupsCollapsed ? {} : Object.fromEntries(visibleGroups.map(g => [g.code, true]))
  )
  const toggleHistoryGroup = (code) => setHistoryCollapsed(prev => ({ ...prev, [code]: !prev[code] }))

  const historyCandidate = (f) => f.candidates?.[historyChoice[f.code] ?? 0]
  const historyValue = (f) => historyCandidate(f)?.value
  /** select/radio 字段把存储值翻译成选项名称（"1"→"是"），其余原样显示 */
  const historyDisplayValue = (f, v) => {
    if (v === undefined || v === null || String(v).trim() === '') return '—'
    const def = allFields.find(x => x.code === f.code)
    const ft = def ? (def.field_type || def.type || '') : ''
    if (ft !== 'select' && ft !== 'radio') return String(v)
    const opt = parseOptions(def?.options).find(o => String(o.value) === String(v))
    return opt ? opt.label : String(v)
  }
  /** 单个候选的来源文案：接口显示来源标注，其他表单显示模板名与版本 */
  const historySourceOf = (c) => {
    if (!c) return '—'
    if (c.source_type === 'interface') {
      return `数据接口 · ${c.source_label || c.template_name || '接口取数'}`
    }
    return `历史表单 · ${c.template_name || '历史填报'}${c.template_version ? ` · 版本 ${c.template_version}` : ''}`
  }
const historySource = (f) => historySourceOf(historyCandidate(f))

  // 「预览完整表单」直接复用填报页的可见分组与连续编号，未保存的修改也能即时查看
  const previewDetail = useMemo(() => {
    const publicOf = (code, publicity) => {
      const p = String(publicity || '').trim()
      return p !== '不公示' && !(p === '自行选择' && values[`${code}__public`] === '0')
    }
    const stepHidden = (g) => !publicOf(g.code, g.publicity)
    // 全量保留：步骤级隐藏标记交给预览页的「显示不公示信息项」开关控制
    const all = visibleGroups
    const fs = all.flatMap(g => g.fields)
    return {
      version: report?.template_version || '',
      stats: {
        // 与填报页口径一致：含不公示步骤下的信息项
        total: fs.length,
        filled: fs.filter(f => nonEmpty(values[f.code])).length,
        hidden_steps: all.filter(stepHidden).length,
        hidden: fs.filter(f => !publicOf(f.code, f.publicity)).length,
      },
      groups: all.map(g => ({
        code: g.code,
        name: cleanFieldName(g.name),
        index: g.index,
        hidden: stepHidden(g),
        total: g.fields.length,
        filled: g.fields.filter(f => nonEmpty(values[f.code])).length,
        fields: g.fields.map(f => ({
          code: f.code,
          name: cleanFieldName(f.name),
          required: !!f.required,
          display: historyDisplayValue(f, values[f.code]),
          filled: nonEmpty(values[f.code]),
          // 与填报页「是否公示」开关同口径：模板不公示，或自行选择但用户已关闭
          hidden: !publicOf(f.code, f.publicity),
          source: values[`${f.code}__source`]
            ? cleanSourceText(values[`${f.code}__source`]) : '',
        })),
      })),
    }
  }, [report, visibleGroups, values])

  /** 「当前值」取表单实时值：历史记录里的 current 是进入页面时的快照 */
  const currentValueOf = (f) => (
    Object.prototype.hasOwnProperty.call(values, f.code) ? values[f.code] : f.current
  )
  /** 当前值与所选来源的历史值是否不同（切换来源时实时重算，用于弹窗行标注） */
  const historyDiff = (f) => {
    const cur = currentValueOf(f)
    const his = historyValue(f)
    const curEmpty = !nonEmpty(cur)
    const hisEmpty = his === undefined || his === null || String(his).trim() === ''
    if (curEmpty || hisEmpty) return curEmpty !== hisEmpty
    return String(cur) !== String(his)
  }
  const checkedCount = scopedHistoryMatches.filter(f => historyChecked[f.code]).length
  const allHistoryChecked = scopedHistoryMatches.length > 0 && checkedCount === scopedHistoryMatches.length

  const applyHistory = async () => {
    if (readOnly) return
    const patch = {}
    const sourcePatch = {}
    // 只复制当前弹窗作用域内、且被勾选的项，避免把其它步骤的勾选一并写入
    scopedHistoryMatches.forEach((f) => {
      if (!historyChecked[f.code]) return
      const v = historyValue(f)
      if (v !== undefined && v !== null && String(v).trim() !== '') {
        patch[f.code] = v
        const from = historyCandidate(f)?.source_type === 'interface' ? '复用接口' : '复用历史'
        sourcePatch[`${f.code}__source`] = `${from} · ${historySource(f)}`
      }
    })
    const codes = Object.keys(patch)
    if (!codes.length) { message.warning('请至少勾选一项历史数据'); return }
    const next = { ...values, ...patch, ...sourcePatch }
    setValues(next)
    setErrors(prev => {
      const e = { ...prev }
      codes.forEach(code => { e[code] = undefined })
      return e
    })
    setHistoryBusy(true)
    const ok = await saveNow(next)
    setHistoryBusy(false)
    if (ok) {
      setHistoryOpen(false)
      codes.forEach(code => flashField(code))
      message.success(`已复制 ${codes.length} 项历史填报数据到当前表单`)
    }
  }

  const selectOnlyEmpty = () => setHistoryChecked(
    Object.fromEntries(scopedHistoryMatches.map(f => [f.code, !nonEmpty(currentValueOf(f))]))
  )

  /** 弹窗内按步骤勾选：只影响该步骤下的信息项 */
  const toggleGroupChecked = (items, checked) => setHistoryChecked((prev) => {
    const next = { ...prev }
    items.forEach(f => { next[f.code] = checked })
    return next
  })

  // ── 单个信息项：多数据来源选择与回填 ───────────────────────────────────
  const openSingleSource = (code) => {
    if (readOnly) return
    const m = historyMatches.find(x => x.code === code)
    if (!m || !(m.candidates || []).length) return
    setSingleSourceCode(code)
    setSingleSourceChoice(0)
    setSingleSourceOpen(true)
  }
  const singleMatch = historyMatches.find(x => x.code === singleSourceCode)
  const singleCandidates = singleMatch?.candidates || []
  const applySingleSource = () => {
    if (readOnly || !singleSourceCode) return
    const c = singleCandidates[singleSourceChoice]
    if (!c) return
    const from = c.source_type === 'interface' ? '复用接口' : '复用历史'
    fillField(singleSourceCode, c.value, `${from} · ${historySourceOf(c)}`)
    setSingleSourceOpen(false)
    message.success(`已回填「${cleanFieldName(singleMatch?.name || singleSourceCode)}」并标注数据来源`)
  }

  // ── 字段控件 ───────────────────────────────────────────────────────────
  const renderField = (f) => {
    const val = values[f.code]
    const err = errors[f.code]
    const locked = f.auto === 'auto-locked'
    // 防御性清洗：历史数据里个别名称误带值域编码前缀（如 "0 xxx"）
    const fieldName = cleanFieldName(f.name || f.code || '')
    const ft = f.field_type || f.type || 'text'
    const common = {
      // InputNumber 只接受数值；历史数据里的数字字符串先归一化，避免显示/校验异常
      value: ft === 'number' ? (nonEmpty(val) ? normalizeFieldValue(f, val) : null) : val,
      onChange: (v) => setField(f.code, typeof v?.target !== 'undefined' ? v.target.value : v, f),
      placeholder: `请输入${fieldName}`,
      // 已公示年报：所有信息项禁用
      disabled: locked || readOnly,
      status: err ? 'error' : undefined,
      style: { width: '100%' },
      onFocus: () => setActiveField(f),
    }
    let ctrl = null
    if (ft === 'select' || ft === 'radio' || ft === 'checkbox') {
      const opts = parseOptions(f.options)
      // 存值可能是数字（JSON 解析后 0/1），选项 value 是字符串，直接传会导致
      // antd 找不到匹配项而把原始值（如 "0"）显示在下拉框里
      const strVal = (val === undefined || val === null || val === '') ? undefined : String(val)
      if (ft === 'select') {
        ctrl = <Select value={strVal} onChange={v => setField(f.code, v, f)}
          placeholder={`请选择${fieldName}`} style={{ width: '100%' }} allowClear
          disabled={locked || readOnly}
          status={err ? 'error' : undefined} onFocus={() => setActiveField(f)}>
          {opts.map(o => <Option key={String(o.value)} value={String(o.value)}>{o.label}</Option>)}
        </Select>
      } else if (ft === 'radio') {
        ctrl = <Radio.Group value={strVal} disabled={locked || readOnly}
          onChange={e => setField(f.code, e.target.value, f)}>
          {opts.map(o => <Radio key={String(o.value)} value={String(o.value)}>{o.label}</Radio>)}
        </Radio.Group>
      } else {
        ctrl = <Checkbox.Group value={Array.isArray(val) ? val.map(String) : (val == null || val === '' ? [] : [String(val)])}
          disabled={locked || readOnly}
          onChange={v => setField(f.code, v, f)}>
          {opts.map(o => <Checkbox key={String(o.value)} value={String(o.value)}>{o.label}</Checkbox>)}
        </Checkbox.Group>
      }
    } else if (ft === 'number') {
      ctrl = <InputNumber {...common} min={0} addonAfter={f.unit || undefined} />
    } else if (ft === 'date') {
      ctrl = <DatePicker value={val ? dayjs(val) : null}
        onChange={(_, ds) => setField(f.code, ds, f)}
        disabled={locked || readOnly}
        style={{ width: '100%' }} placeholder={`请选择${fieldName}`} />
    } else if (ft === 'textarea') {
      ctrl = <TextArea {...common} rows={2} />
    } else {
      ctrl = <Input {...common} />
    }

    const source = values[`${f.code}__source`]
    const multiCount = multiSourceCodes.has(f.code)
      ? (historyMatches.find(m => m.code === f.code)?.candidates?.length || 0) : 0
    const showMulti = !readOnly && multiCount > 1
    const publicityOf = String(f.publicity || '').trim()
    // 表单中仍可录入，但要明确标记当前不公示的信息项（模板固定或用户关闭）
    const fieldHidden = publicityOf === '不公示'
      || (publicityOf === '自行选择' && !isFieldPublic(f.code))
    return (
      <div
        className={`af-field ${locked ? 'af-field-locked' : ''} ${flashFields[f.code] ? 'af-field-flash' : ''} ${showMulti ? 'af-field-multi-source' : ''}`}
        data-code={f.code}
        key={f.code}
      >
        <label htmlFor={f.code}>
          {!!f.required && <span className="af-required">*</span>}
          <span className={showMulti ? 'af-multi-name' : undefined}>{fieldName}</span>
          {fieldHidden && <span className="af-hidden-tag">不公示</span>}
          {showMulti && (
            <Tooltip title="该信息项有多个数据来源可复用，点击选择并回填">
              <Button
                type="text" size="small"
                className="af-field-source-btn"
                icon={<SwapOutlined />}
                aria-label="选择数据来源"
                onClick={(e) => { e.preventDefault(); e.stopPropagation(); openSingleSource(f.code) }}
              />
            </Tooltip>
          )}
          {publicityOf === '自行选择' && (
            <span className="af-publicity" onClick={e => e.preventDefault()}>
              <span className="af-publicity-label">是否公示</span>
              <Switch size="small" checked={isFieldPublic(f.code)}
                disabled={locked || readOnly}
                onChange={checked => setFieldPublic(f.code, checked)} />
              <span className={`af-publicity-state ${isFieldPublic(f.code) ? '' : 'is-hidden'}`}>
                {isFieldPublic(f.code) ? '公示' : '不公示'}
              </span>
            </span>
          )}
          {locked && <span className="af-auto-tag"><LockOutlined /> 自动带入</span>}
          {f.auto === 'auto-editable' && <span className="af-auto-tag af-auto-edit"><EditOutlined /> 自动带入</span>}
          {f.unit && !['number'].includes(ft) && <em>（{f.unit}）</em>}
        </label>
        {ctrl}
        {err && <small className="af-field-error">{err}</small>}
        {source && <small className="af-field-source"><DatabaseOutlined /> 来源：{cleanSourceText(source)}</small>}
      </div>
    )
  }

  // ── 报告助手：与表单双向联动 ───────────────────────────────────────────
  const applyContextSync = (applied) => {
    // 已公示年报只读：聊天中的结构化同步/字段回填一律忽略
    if (readOnly) return
    const patch = { ...(applied?.current_filling?.data || {}) }
    const sources = {}
    ;(applied?.field_fills || []).forEach((f) => {
      if (f?.code && nonEmpty(f.value)) {
        patch[f.code] = normalizeFieldValue(allFields.find(x => x.code === f.code), f.value)
        if (f.source_label || f.source) sources[`${f.code}__source`] = `报告助手 · ${f.source_label || f.source}`
      }
    })
    if (Object.keys(patch).length || Object.keys(sources).length) {
      setValues(prev => ({ ...prev, ...patch, ...sources }))
      Object.keys(patch).forEach(flashField)
    }
    const progress = applied?.current_filling?.progress
    const status = applied?.current_filling?.status
    if (progress !== undefined && progress !== null || status) {
      setReport(prev => prev ? {
        ...prev,
        progress: progress ?? prev.progress,
        status: status || prev.status,
      } : prev)
    }
  }

  const pushAssistant = (content, extra = {}) => {
    setMessages(prev => [...prev, { role: 'assistant', content, ...extra }])
  }

  const sendQuestion = async (text, fileMeta = null) => {
    if (chatLoading) return
    if (!report?.record_id) { message.warning('报告尚未就绪'); return }
    const q = String(text || '').trim()
    if (!q && !fileMeta) return
    // 先把表单当前值同步到后端，保证智能体拿到最新数据；同时取接口建议作为推荐依据
    let recommendations = []
    try {
      const sug = await apiClient.integrationSuggestions({})
      recommendations = (sug.data?.items || [])
        .filter(item => resolveCode(item))
        .map(item => ({
          code: resolveCode(item),
          name: cleanFieldName(allFields.find(f => f.code === resolveCode(item))?.name || item.field),
          suggested: item.suggested,
          source: item.source_label || item.source || '接口取数',
          advice: item.advice || '',
          level: item.level,
        }))
    } catch { /* 接口不可用时仅影响推荐卡片，不阻断问答 */ }
    // 聊天前的同步保存失败不应阻断问答（如切换账号后报告归属不一致）
    await saveNow(values, null, { silent: true })
    setQuestion('')
    setMessages(prev => [
      ...prev,
      { role: 'user', content: q || '(上传文件)', fileMeta },
      { role: 'assistant', content: '', streaming: true },
    ])
    const controller = new AbortController()
    chatAbortRef.current = controller
    setChatLoading(true)
    try {
      await apiClient.fillingChatStream({
        record_id: report.record_id,
        question: q || '请识别上传文件并推荐当前报告的填报值',
        model_id: modelId || undefined,
        file_id: fileMeta?.file_id || '',
        report_id: report.id,
        context: {
          data: values,
          progress: progressInfo.percent,
          status: report.status,
          step: values.step,
          report_id: report.id,
          record_id: report.record_id,
          interface_suggestions: recommendations,
        },
      }, {
        onEvent: (ev) => {
          if (ev.type === 'context_sync') {
            applyContextSync(ev.applied || {})
            return
          }
        },
        onDelta: (delta) => setMessages(prev => {
          const p = [...prev]
          const last = p[p.length - 1]
          p[p.length - 1] = {
            ...last, content: stripSyncLines((last.content || '') + delta), streaming: true,
          }
          return p
        }),
        onDone: (payload) => {
          const sync = payload?.context_sync || {}
          applyContextSync(sync)
          const fills = readOnly ? [] : (payload?.field_fills || []).filter((f) =>
            f?.code && allFields.some(x => x.code === f.code) && nonEmpty(f.value))
          const wantsRecommendation = /推荐|接口|取数|填入建议|建议填/.test(q)
          setMessages(prev => {
            const p = [...prev]
            p[p.length - 1] = {
              role: 'assistant',
              content: stripSyncLines(payload?.answer || (readOnly
                ? '已公示年报为只读状态，仅提供查询与说明，不能回填表单。'
                : '已为你更新表单，请核对后继续填写。')),
              fieldFills: fills.map(f => ({
                code: f.code,
                name: allFields.find(x => x.code === f.code)?.name || f.code,
                value: f.value,
                source: f.source_label || f.source || '',
              })),
              interfaceRecommendations: wantsRecommendation ? recommendations : [],
              followUps: payload?.follow_up_options || [],
              nextStep: payload?.next_step || '',
              agentName: payload?.agent_name,
            }
            return p
          })
        },
        onError: (err) => {
          setMessages(prev => {
            const p = [...prev]
            p[p.length - 1] = { role: 'assistant', content: `出错了：${err || '请重试'}`, error: true }
            return p
          })
        },
        signal: controller.signal,
      })
    } catch (e) {
      // 用户主动停止：把流式的空消息收尾，不显示错误
      if (controller.signal.aborted) {
        setMessages(prev => {
          const p = [...prev]
          const last = p[p.length - 1]
          if (last?.streaming) {
            p[p.length - 1] = {
              ...last,
              content: (last.content || '') || '已停止生成',
              streaming: false,
              stopped: true,
            }
          }
          return p
        })
      } else {
        pushAssistant(`出错了：${e?.name === 'AbortError' ? '已停止生成' : (e?.message || '请重试')}`, { error: true })
      }
    } finally {
      chatAbortRef.current = null
      setChatLoading(false)
    }
  }

  const stopQuestion = () => {
    if (chatAbortRef.current) {
      chatAbortRef.current.abort()
      chatAbortRef.current = null
    }
  }

  const uploadFile = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      const res = await apiClient.uploadFile(file)
      const meta = { name: file.name, file_id: res.data?.file_id }
      setPendingFile(meta)
      message.success('文件已上传，可发送给报告助手')
    } catch (err) {
      message.error('文件上传失败')
    }
    e.target.value = ''
  }

  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight
  }, [messages])

  const quickQuestions = activeField
    ? [{ key: 'active', label: `帮我填写「${activeField.name}」`,
      text: `请根据用户信息和当前报告已填数据，为我推荐「${activeField.name}」的填报值并说明依据` },
      ...QUICK_QUESTIONS.slice(0, 3)]
    : QUICK_QUESTIONS

  // ── 右侧聊天区：按视口剩余高度动态计算，避免输入框被挤出屏幕 ──────────
  useLayoutEffect(() => {
    const updateHeight = () => {
      if (!chatPanelRef.current) return
      const top = chatPanelRef.current.getBoundingClientRect().top
      const available = window.innerWidth <= 1200
        ? 600
        : Math.floor(window.innerHeight - Math.max(top, 12) - 16)
      setChatMaxHeight(Math.max(420, available))
    }
    updateHeight()
    window.addEventListener('resize', updateHeight)
    window.addEventListener('scroll', updateHeight, true)
    return () => {
      window.removeEventListener('resize', updateHeight)
      window.removeEventListener('scroll', updateHeight, true)
    }
  }, [loading])

  const onResizeMove = useCallback((e) => {
    if (!draggingRef.current || !layoutRef.current) return
    const rect = layoutRef.current.getBoundingClientRect()
    const next = Math.round(rect.right - e.clientX)
    setChatWidth(Math.min(820, Math.max(360, next)))
  }, [])

  const stopResize = useCallback(() => {
    if (!draggingRef.current) return
    draggingRef.current = false
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
    window.removeEventListener('mousemove', onResizeMove)
    window.removeEventListener('mouseup', stopResize)
    setChatWidth(w => { localStorage.setItem('annualFormChatWidth', String(w)); return w })
  }, [onResizeMove])

  const startResize = useCallback((e) => {
    e.preventDefault()
    draggingRef.current = true
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'
    window.addEventListener('mousemove', onResizeMove)
    window.addEventListener('mouseup', stopResize)
  }, [onResizeMove, stopResize])

  useEffect(() => () => {
    window.removeEventListener('mousemove', onResizeMove)
    window.removeEventListener('mouseup', stopResize)
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
  }, [onResizeMove, stopResize])

  if (loading) return (
    <GovShell title="郴州市经营主体AI年报服务平台" titleSub="" englishTitle="Chenzhou Business Entity AI Annual Report Service Platform"
      user={user} onLogout={handleLogout}>
      <div className="af-loading">正在加载报告…</div>
    </GovShell>
  )

  return (
    <GovShell
      title="郴州市经营主体AI年报服务平台"
      titleSub=""
      englishTitle="Chenzhou Business Entity AI Annual Report Service Platform"
      user={user}
      onLogout={handleLogout}
      wide
    >
      <div className="af-layout" ref={layoutRef}
        style={{ '--chat-width': `${chatWidth}px` }}>
        <div className="gov-card af-main">
          <div className="af-head">
            <div>
              <h2>{report?.name || '年度报告填写'}</h2>
              <p>主体：{user?.display_name || '—'}　·　类型：{typeLabel}　·　模板版本：{report?.template_version || 'v1.0'}</p>
            </div>
            <div className="af-head-actions">
              <Button icon={<LeftOutlined />} onClick={goBack}>返回列表</Button>
              {!readOnly && <Button icon={<SaveOutlined />} onClick={() => saveNow()}>保存</Button>}
              {readOnly ? (
                <Button type="primary" icon={<FileTextOutlined />}
                  onClick={() => setViewOpen(true)}>查看完整年报</Button>
              ) : (
                <>
                  <Button icon={<EyeOutlined />} onClick={() => setPreviewOpen(true)}>预览</Button>
                  <Button type="primary" icon={<CheckCircleFilled />} onClick={handleSubmit}>提交年报</Button>
                </>
              )}
            </div>
          </div>

          <div className="af-progress-bar">
            <div className="af-progress-meta">
              <span>填报进度：<b>{progressInfo.percent}%</b>（{progressInfo.done}/{progressInfo.total} 项）</span>
              <span>必填项：{progressInfo.requiredDone}/{progressInfo.requiredTotal}</span>
              <span>填写状态：<Tag className={`gov-tag ${['submitted', 'published'].includes(report?.status) ? 'gold' : ''}`}>{STATUS_META[report?.status]?.label || '草稿'}</Tag></span>
              <span className="af-save-state">
                {dirty ? '有未保存修改…' : savedAt ? `已自动保存 ${savedAt.toLocaleTimeString()}` : '数据将自动保存'}
              </span>
            </div>
            <Progress percent={progressInfo.percent} strokeColor="#b8860b" trailColor="#efe6cd" showInfo={false} size="small" />
            <div className="af-progress-actions">
              {!readOnly && (
                <Button size="small" className="af-history-entry-btn"
                  icon={<HistoryOutlined />} loading={historyRefreshing}
                  onClick={() => openHistory()}>
                  查看可复用数据
                </Button>
              )}
              <Button size="small" className="af-history-entry-btn"
                icon={<DownOutlined rotate={allGroupsCollapsed ? 0 : 180} />}
                onClick={toggleAllGroups}>
                {allGroupsCollapsed ? '展开全部步骤' : '收起全部步骤'}
              </Button>
              <span className="af-history-empty">
                {historyMatches.length ? `共 ${historyMatches.length} 项历史数据可复用` : '暂无可复用的历史填报数据'}
              </span>
            </div>
          </div>

          {visibleGroups.map((g) => {
            const isCollapsed = !!collapsedGroups[g.code]
            const filledCount = g.fields.filter(f => nonEmpty(values[f.code])).length
            const stepPublicity = String(g.publicity || '').trim()
            const stepHidden = stepPublicity === '不公示'
              || (stepPublicity === '自行选择' && !isFieldPublic(g.code))
            return (
              <div className={`af-group ${isCollapsed ? 'af-group-collapsed' : ''}`} key={g.code}>
                <div
                  className="af-group-head"
                  role="button"
                  tabIndex={0}
                  aria-expanded={!isCollapsed}
                  title={isCollapsed ? '展开本步骤' : '收起本步骤'}
                  onClick={() => toggleGroup(g.code)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggleGroup(g.code) }
                  }}
                >
                  <DownOutlined className="af-group-caret" rotate={isCollapsed ? -90 : 0} />
                  <span className="af-group-no">{g.index}</span>
                  <h3>{cleanFieldName(g.name)}</h3>
                  {stepHidden && <span className="af-hidden-tag">不公示</span>}
                  {/* 步骤级「自行选择」公示：紧跟步骤名称，与信息项开关同口径 */}
                  {stepPublicity === '自行选择' && (
                    <span className="af-publicity af-group-publicity"
                      onClick={e => e.stopPropagation()}
                      onKeyDown={e => e.stopPropagation()}>
                      <span className="af-publicity-label">是否公示</span>
                      <Switch size="small" checked={isFieldPublic(g.code)}
                        disabled={readOnly}
                        onChange={checked => setFieldPublic(g.code, checked)} />
                      <span className={`af-publicity-state ${isFieldPublic(g.code) ? '' : 'is-hidden'}`}>
                        {isFieldPublic(g.code) ? '公示' : '不公示'}
                      </span>
                    </span>
                  )}
                  <span className="af-group-filled">已填 {filledCount}/{g.fields.length}</span>
                  <span className="af-group-count">{g.fields.length} 项</span>
                  {!readOnly && (
                    <Tooltip title={`查看本步骤可复用数据（${stepMatchCount(g)} 项）`}>
                      <Button
                        type="text"
                        size="small"
                        className="af-group-history-btn"
                        icon={<HistoryOutlined />}
                        aria-label="查看本步骤可复用数据"
                        onClick={(e) => {
                          e.stopPropagation()
                          openHistory({ code: g.code, name: cleanFieldName(g.name) })
                        }}
                      />
                    </Tooltip>
                  )}
                </div>
                {!isCollapsed && (
                  <div className={`af-fields ${g.fields.length > 10 ? 'af-fields-3' : ''}`}>
                    {g.fields.map(renderField)}
                  </div>
                )}
              </div>
            )
          })}
        </div>

        <div className="af-resizer" role="separator" aria-orientation="vertical"
          title="拖动调整表单与助手宽度" onMouseDown={startResize}>
          <span />
        </div>

        <aside className="gov-card af-chat" ref={chatPanelRef}
          style={{ height: chatMaxHeight ? `${chatMaxHeight}px` : undefined }}>
          <div className="af-chat-head">
            <div><RobotOutlined /> 报告助手</div>
            <span>仅解答当前报告相关问题</span>
          </div>

          <div className="af-quick">
            {quickQuestions.map(q => (
              <button key={q.key} className="af-quick-card" onClick={() => sendQuestion(q.text)}
                disabled={chatLoading}>{q.label}</button>
            ))}
          </div>

          <div className="af-chat-messages" ref={chatRef}>
            {messages.length === 0 && (
              <div className="af-chat-empty">
                <RobotOutlined />
                <p>我是本报告的智能填报助手，可以帮你：</p>
                <ul>
                  <li>推荐信息项填报值</li>
                  <li>检查已填内容与进度</li>
                  <li>引导下一步填报操作</li>
                  <li>识别上传的材料并回填</li>
                </ul>
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`af-msg ${m.role}`}>
                <div className="af-msg-bubble">
                  {m.content || (m.streaming ? '…' : null)}
                  {m.streaming && <span className="af-cursor">▍</span>}
                  {m.fileMeta && <div className="af-msg-file"><PaperClipOutlined /> {m.fileMeta.name}</div>}
                  {!!m.fieldFills?.length && (
                    <div className="af-fills">
                      <div className="af-fills-title">已为你填入表单：</div>
                      {m.fieldFills.map((f, j) => (
                        <div key={j}>
                          <span>{cleanFieldName(f.name)}</span>
                          <b>{String(f.value)}</b>
                          {!!f.source && <small className="af-fill-source">来源：{f.source}</small>}
                        </div>
                      ))}
                    </div>
                  )}
                  {!!m.interfaceRecommendations?.length && (
                    <div className="af-chat-recommends">
                      <div className="af-fills-title">接口数据推荐{readOnly ? '：' : '（点击填入）：'}</div>
                      {m.interfaceRecommendations.map((r, j) => (
                        <div className="af-chat-recommend" key={j}>
                          <div className="af-chat-recommend-main">
                            <b>{r.name}</b>
                            <span className="af-chat-recommend-value">{String(r.suggested)}</span>
                            <small><DatabaseOutlined /> 来源：{r.source}</small>
                            {r.advice && <small className="af-chat-recommend-advice">{r.advice}</small>}
                          </div>
                          {!readOnly && (
                            <Button size="small" className="af-history-entry-btn af-src-fill-btn"
                              onClick={() => setChatFillPending(r)}>填入</Button>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                  {!!m.followUps?.length && (
                    <div className="af-followups">
                      <div className="af-followups-title">你还可以这样问</div>
                      {m.followUps.map((opt, k) => (
                        <button key={k} className="af-followup-btn"
                          disabled={chatLoading}
                          onClick={() => sendQuestion(opt)}>{opt}</button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="af-chat-input">
            {pendingFile && (
              <div className="af-file-chip"><PaperClipOutlined /> {pendingFile.name}
                <DeleteOutlined onClick={() => setPendingFile(null)} /></div>
            )}
            <div className="af-input-row">
              <TextArea rows={2} value={question} onChange={e => setQuestion(e.target.value)}
                placeholder="询问当前报告的填报问题…"
                onPressEnter={(e) => {
                  if (!e.shiftKey) { e.preventDefault(); sendQuestion(question, pendingFile); setPendingFile(null) }
                }} />
              <input ref={fileRef} type="file" hidden onChange={uploadFile} />
              <Button icon={<PaperClipOutlined />} title="上传材料" disabled={chatLoading}
                onClick={() => fileRef.current?.click()} />
              {chatLoading ? (
                <Button danger icon={<StopOutlined />} title="停止生成"
                  onClick={stopQuestion}>停止</Button>
              ) : (
                <Button type="primary" icon={<SendOutlined />}
                  onClick={() => { sendQuestion(question, pendingFile); setPendingFile(null) }}>发送</Button>
              )}
            </div>
            <div className="af-chat-tip">
              模型：{models.find(m => m.id === modelId)?.display_name || models.find(m => m.id === modelId)?.name || '默认文本模型'}
              {readOnly && <span className="af-chat-readonly">已公示年报只读，助手不会回填表单</span>}
            </div>
          </div>
        </aside>

        {!readOnly && (
          <SourcePanel
            open={sourceOpen}
            onClose={() => setSourceOpen(false)}
            onFill={fillField}
            values={values}
            resolveCode={resolveCode}
            entityId={report?.credit_code || user?.credit_code}
            onFetched={() => refreshHistoryMatches(reportId)}
          />
        )}
      </div>

      {/* 已公示（只读）年报隐藏取数来源入口；悬浮按钮相对视口固定，滚动时始终可见 */}
      {!readOnly && (
        <button
          ref={dockBtnRef}
          type="button"
          className={`af-source-dock ${sourceOpen ? 'af-source-dock-active' : ''}`}
          style={{ top: dockTop }}
          title="拖拽调整位置，点击展开取数来源"
          onMouseDown={startDockDrag}
          onClick={() => { if (!dockMovedRef.current) setSourceOpen(v => !v) }}
        >
          <HolderOutlined className="af-source-dock-grip" />
          <DatabaseOutlined className="af-source-dock-icon" />
          {/* 逐字堆叠渲染，不用 writing-mode：笔记本高缩放下竖排文字行高度量取整不稳会折列错位 */}
          <span className="af-source-dock-text" aria-label="取数来源">
            {'取数来源'.split('').map((ch, i) => <i key={i}>{ch}</i>)}
          </span>
        </button>
      )}

      <Modal
        title="确认回填接口推荐值"
        open={!!chatFillPending && !readOnly}
        okText="确认回填"
        cancelText="取消"
        okButtonProps={{ className: 'af-history-apply-btn' }}
        cancelButtonProps={{ className: 'af-history-cancel-btn' }}
        onCancel={() => setChatFillPending(null)}
        onOk={() => {
          if (chatFillPending && !readOnly) {
            fillField(chatFillPending.code, chatFillPending.suggested,
              `接口取数 · ${chatFillPending.source}`)
            message.success(`已回填「${chatFillPending.name}」并标注来源`)
          }
          setChatFillPending(null)
        }}
      >
        {chatFillPending && <div className="af-src-confirm">
          将把「{chatFillPending.name}」填入接口建议值
          <b>{String(chatFillPending.suggested)}</b>（来源：{chatFillPending.source}）。
          {chatFillPending.advice && <> {chatFillPending.advice}</>}
        </div>}
      </Modal>

      <Modal
        className="af-history-modal"
        open={historyOpen}
        title={<span><HistoryOutlined /> {historyScope.code === 'all'
          ? '可复用的历史填报数据'
          : `「${historyScope.name}」可复用数据`}</span>}
        onCancel={() => setHistoryOpen(false)}
        maskClosable={false}
        width={1180}
        style={{ maxWidth: '96vw' }}
        footer={[
          <Button key="skip" className="af-history-cancel-btn" onClick={() => setHistoryOpen(false)}>暂不复制</Button>,
          <Button key="apply" type="primary" className="af-history-apply-btn" loading={historyBusy} onClick={applyHistory}>
            复制到当前表单（{checkedCount}）
          </Button>,
        ]}
      >
        <div className="af-history-tip">
          {historyScope.code === 'all' ? (
            <>检测到 <b>{scopedHistoryMatches.length}</b> 个可复用信息项（来源：其他表单 / 接口取数）。</>
          ) : (
            <>在步骤「<b>{historyScope.name}</b>」中检测到 <b>{scopedHistoryMatches.length}</b> 个可复用信息项。</>
          )}
          默认勾选当前未填写的信息项；可在历史值下拉中切换来源，一键复制会覆盖已勾选的当前值。红色标记表示当前值与所选历史值不同。
        </div>
        <div className="af-history-toolbar">
          <Checkbox
            checked={allHistoryChecked}
            indeterminate={checkedCount > 0 && !allHistoryChecked}
            onChange={e => setHistoryChecked(
              Object.fromEntries(scopedHistoryMatches.map(f => [f.code, e.target.checked])))}>
            全选
          </Checkbox>
          <Button size="small" onClick={selectOnlyEmpty}>仅选择当前未填写项</Button>
          <Button size="small" icon={<ReloadOutlined />} loading={historyRefreshing}
            onClick={async () => {
              setHistoryRefreshing(true)
              await refreshHistoryMatches(reportId)
              setHistoryRefreshing(false)
            }}>刷新数据</Button>
          <span className="af-history-count">已选 {checkedCount} / {scopedHistoryMatches.length} 项</span>
        </div>
        <div className="af-history-table">
          <div className="af-history-tr af-history-th">
            <span>信息项</span><span>选择</span><span>当前值</span>
            <span>数据来源（切换来源）</span><span>历史值</span>
          </div>
          {scopedHistoryGroups.map((g) => {
            const collapsed = !!historyCollapsed[g.code]
            const groupChecked = g.items.filter(f => historyChecked[f.code]).length
            return (
              <div className="af-history-group" key={g.code}>
                <div
                  className={`af-history-group-head ${collapsed ? 'collapsed' : ''}`}
                  role="button"
                  tabIndex={0}
                  aria-expanded={!collapsed}
                  onClick={() => toggleHistoryGroup(g.code)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggleHistoryGroup(g.code) }
                  }}
                >
                  <DownOutlined className="af-history-caret" rotate={collapsed ? -90 : 0} />
                  {g.index ? <span className="af-history-group-no">{g.index}</span> : null}
                  <b className="af-history-group-name">{g.name}</b>
                  <span className="af-history-group-count">{g.items.length} 项可复用</span>
                  <span className="af-history-group-checked">已选 {groupChecked}</span>
                  <span onClick={e => e.stopPropagation()} className="af-history-group-all">
                    <Checkbox
                      checked={groupChecked === g.items.length && g.items.length > 0}
                      indeterminate={groupChecked > 0 && groupChecked < g.items.length}
                      onChange={e => toggleGroupChecked(g.items, e.target.checked)}
                    >
                      全选本步骤
                    </Checkbox>
                  </span>
                </div>
                {!collapsed && g.items.map(f => {
                  const diff = historyDiff(f)
                  return (
                  <div className={`af-history-tr ${historyChecked[f.code] ? 'on' : ''} ${diff ? 'af-history-tr-diff' : ''}`} key={f.code}>
                    <div className="af-history-name">
                      <b>{cleanFieldName(f.name)}{diff && <span className="af-history-diff-tag">有差异</span>}</b><small>{f.code}</small>
                    </div>
                    <Checkbox checked={!!historyChecked[f.code]}
                      onChange={e => setHistoryChecked(prev => ({ ...prev, [f.code]: e.target.checked }))} />
                    <div className="af-history-cur">
                      {nonEmpty(currentValueOf(f)) ? historyDisplayValue(f, currentValueOf(f)) : '未填写'}
                    </div>
                    <Select size="small" className="af-history-source-select"
                      style={{ width: '100%' }}
                      value={historyChoice[f.code] ?? 0}
                      onChange={v => setHistoryChoice(prev => ({ ...prev, [f.code]: v }))}>
                      {f.candidates.map((c, i) => (
                        <Option key={i} value={i}>{historySourceOf(c)}</Option>
                      ))}
                    </Select>
                    <div className="af-history-value"
                      title={historyDisplayValue(f, historyValue(f))}>
                      {historyDisplayValue(f, historyValue(f))}
                    </div>
                  </div>
                  )
                })}
              </div>
            )
          })}
        </div>
      </Modal>

      {/* 单个信息项：多数据来源选择 + 回填 */}
      <Modal
        className="af-single-source-modal"
        title={<span><SwapOutlined /> 选择数据来源 · {cleanFieldName(singleMatch?.name || singleSourceCode || '')}</span>}
        open={singleSourceOpen && !readOnly}
        onCancel={() => setSingleSourceOpen(false)}
        maskClosable={false}
        width={620}
        okText="回填到表单"
        cancelText="取消"
        okButtonProps={{ className: 'af-history-apply-btn', disabled: !singleCandidates.length }}
        cancelButtonProps={{ className: 'af-history-cancel-btn' }}
        onOk={applySingleSource}
      >
        <div className="af-single-tip">
          该信息项共有 <b>{singleCandidates.length}</b> 个数据来源可复用，当前表单值：
          <b>{nonEmpty(values[singleSourceCode]) ? String(values[singleSourceCode]) : '未填写'}</b>。
          选中来源后点击「回填到表单」将覆盖当前值并标注数据来源。
        </div>
        <Radio.Group className="af-single-list" value={singleSourceChoice}
          onChange={e => setSingleSourceChoice(e.target.value)}>
          {singleCandidates.map((c, i) => (
            <div className={`af-single-item ${singleSourceChoice === i ? 'on' : ''}`} key={i}
              onClick={() => setSingleSourceChoice(i)}>
              <Radio value={i} />
              <div className="af-single-item-main">
                <div className="af-single-source"><DatabaseOutlined /> {historySourceOf(c)}</div>
                <div className="af-single-value">
                  建议值：<b>{historyDisplayValue(singleMatch || {}, c.value)}</b>
                </div>
                {c.advice && <div className="af-single-advice">{c.advice}</div>}
              </div>
            </div>
          ))}
        </Radio.Group>
      </Modal>

      {/* 已公示年报：查看完整内容（与列表页共用同一弹窗组件） */}
      <CompletedReportModal
        open={viewOpen}
        report={report}
        onCancel={() => setViewOpen(false)}
      />

      {/* 填报中：预览完整表单（本地数据，含未保存修改） */}
      <CompletedReportModal
        open={previewOpen}
        report={report}
        preview
        detail={previewDetail}
        onCancel={() => setPreviewOpen(false)}
      />

    </GovShell>
  )
}
