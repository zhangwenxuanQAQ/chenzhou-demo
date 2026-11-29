import React, { useState, useEffect, useLayoutEffect, useMemo, useRef, useCallback } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import {
  Button, Input, Select, Radio, Checkbox, DatePicker, InputNumber,
  Progress, Tag, Modal, message, Upload,
} from 'antd'
import {
  LeftOutlined, SaveOutlined, CheckCircleFilled, LockOutlined, EditOutlined,
  RobotOutlined, SendOutlined, PaperClipOutlined, DeleteOutlined,
  FileTextOutlined, HistoryOutlined,
} from '@ant-design/icons'
import dayjs from 'dayjs'
import { useAuth } from '../../context'
import apiClient from '../../services/api'
import GovShell from './GovShell'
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
}

const QUICK_QUESTIONS = [
  { key: 'progress', label: '我现在填到哪一步了？', text: '请告诉我当前报告的填报进度和下一步应该填写哪些信息项' },
  { key: 'missing', label: '还有哪些必填项没填？', text: '请列出当前报告中还未填写的必填信息项，并说明填写要求' },
  { key: 'guide', label: '帮我推荐从业人数的填写值', text: '请根据用户信息和已填数据，推荐「从业人数」的合理填报值并说明依据' },
  { key: 'check', label: '帮我检查已填信息是否有误', text: '请检查当前报告已填写的信息项是否符合校验要求，指出需要修改的内容' },
]

/**
 * 源表值域项 → { label, value }。
 * 兼容对象与带编码前缀的字符串（"1 是" → label "是" / value "1"），
 * 避免把编码一起显示在下拉/单选的名称里。
 */
const parseOptions = normalizeOptions

const nonEmpty = (v) => v !== undefined && v !== null && String(v).trim() !== ''

/** 流式输出过程中屏蔽结构化同步指令，避免用户看到 JSON 指令行 */
const stripSyncLines = (text) => {
  const s = String(text || '')
  const idx = s.search(/(?:PLATFORM_SYNC_JSON|FIELD_FILLS_JSON)\s*:/)
  return idx >= 0 ? s.slice(0, idx).trimEnd() : s
}

export default function AnnualReportForm() {
  const nav = useNavigate()
  const location = useLocation()
  const { user } = useAuth()
  const reportId = Number(new URLSearchParams(location.search).get('report')) || null
  const companyType = user?.companyTypeKey || user?.company_type || 'private_company'
  const typeLabel = typeLabelOf(companyType)

  const [report, setReport] = useState(null)
  const [groups, setGroups] = useState([])
  const [linkage, setLinkage] = useState([])
  const [allFields, setAllFields] = useState([])
  const [values, setValues] = useState({})
  const [errors, setErrors] = useState({})
  const [dirty, setDirty] = useState(false)
  const [savedAt, setSavedAt] = useState(null)
  const [leaveOpen, setLeaveOpen] = useState(false)
  const [loading, setLoading] = useState(true)

  // 历史填报数据（相同编码的信息项）复制弹窗
  const [historyMatches, setHistoryMatches] = useState([])
  const [historyOpen, setHistoryOpen] = useState(false)
  const [historyChecked, setHistoryChecked] = useState({})
  const [historyChoice, setHistoryChoice] = useState({})
  const [historyBusy, setHistoryBusy] = useState(false)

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
    return saved >= 360 && saved <= 820 ? saved : 500
  })
  const [chatMaxHeight, setChatMaxHeight] = useState(null)
  const chatRef = useRef(null)
  const chatPanelRef = useRef(null)
  const layoutRef = useRef(null)
  const fileRef = useRef(null)
  const saveTimerRef = useRef(null)
  const draggingRef = useRef(false)

  // ── 载入报告 / 模板信息项 / 规则 / 默认模型 ────────────────────────────
  useEffect(() => {
    let cancelled = false
    const load = async () => {
      setLoading(true)
      try {
        const [reportRes, modelRes] = await Promise.all([
          apiClient.listAnnualReports(), apiClient.getFillingModels(),
        ])
        if (cancelled) return
        const found = (reportRes.data || []).find(r => r.id === reportId)
          || (reportRes.data || [])[0]
        if (!found) {
          message.warning('请先创建年度报告')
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
          if (nonEmpty(savedData[k])) merged[k] = savedData[k]
        })
        setValues(merged)

        // 进入填写页：比对历史填报数据中相同编码的信息项，提示用户复制
        try {
          const hm = await apiClient.getAnnualReportHistoryMatches(found.id)
          const matches = hm.data?.fields || []
          if (!cancelled && matches.length) {
            setHistoryMatches(matches)
            setHistoryChecked(Object.fromEntries(matches.map(f => [f.code, true])))
            setHistoryChoice(Object.fromEntries(matches.map(f => [f.code, 0])))
            setHistoryOpen(true)
          }
        } catch { /* 历史数据不可用不阻断填报 */ }
      } catch (e) {
        message.error(e?.message || '加载报告失败')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => { cancelled = true }
  }, [reportId, nav, user])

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
    setValues(prev => ({ ...prev, [code]: v }))
    setDirty(true)
    if (field) setErrors(prev => ({ ...prev, [code]: validateField(field, v) }))
  }

  // ── 实时保存（含状态与进度） ───────────────────────────────────────────
  const saveNow = useCallback(async (nextValues = values, nextStatus = null) => {
    if (!report) return false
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
      message.error('保存失败，请稍后重试')
      return false
    }
  }, [report, values, visibleGroups])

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

  const goBack = async () => {
    if (dirty && !(await new Promise(resolve => {
      Modal.confirm({
        title: '有未保存的内容',
        content: '当前填报内容尚未保存，确定要离开吗？',
        okText: '保存并离开', cancelText: '继续填写',
        onOk: async () => resolve(await saveNow()),
        onCancel: () => resolve(false),
      })
    }))) return
    nav('/u/reports')
  }

  const handleSubmit = async () => {
    const errs = {}
    visibleGroups.forEach(g => g.fields.forEach((f) => {
      const e = validateField(f, values[f.code])
      if (e) errs[f.code] = e
    }))
    setErrors(errs)
    if (Object.keys(errs).length) { message.warning('请先完成必填项并修正格式错误'); return }
    if (await saveNow(values, 'submitted')) {
      message.success('年度报告已提交')
      nav('/u/reports')
    }
  }

  // ── 历史填报数据复制（相同编码的信息项） ────────────────────────────────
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
  const historySource = (f) => {
    const c = historyCandidate(f)
    return c ? `${c.template_name || '历史填报'} · ${c.updated_at || ''}` : '—'
  }
  const checkedCount = historyMatches.filter(f => historyChecked[f.code]).length
  const allHistoryChecked = historyMatches.length > 0 && checkedCount === historyMatches.length

  const applyHistory = async () => {
    const patch = {}
    historyMatches.forEach((f) => {
      if (!historyChecked[f.code]) return
      const v = historyValue(f)
      if (v !== undefined && v !== null && String(v).trim() !== '') patch[f.code] = v
    })
    if (!Object.keys(patch).length) { message.warning('请至少勾选一项历史数据'); return }
    const next = { ...values, ...patch }
    setValues(next)
    setHistoryBusy(true)
    const ok = await saveNow(next)
    setHistoryBusy(false)
    if (ok) {
      setHistoryOpen(false)
      message.success(`已复制 ${Object.keys(patch).length} 项历史填报数据到当前表单`)
    }
  }

  const selectOnlyEmpty = () => setHistoryChecked(
    Object.fromEntries(historyMatches.map(f => [f.code, !nonEmpty(f.current)]))
  )

  // ── 字段控件 ───────────────────────────────────────────────────────────
  const renderField = (f) => {
    const val = values[f.code]
    const err = errors[f.code]
    const locked = f.auto === 'auto-locked'
    // 防御性清洗：历史数据里个别名称误带值域编码前缀（如 "0 xxx"）
    const fieldName = cleanFieldName(f.name || f.code || '')
    const common = {
      value: val,
      onChange: (v) => setField(f.code, typeof v?.target !== 'undefined' ? v.target.value : v, f),
      placeholder: `请输入${fieldName}`,
      disabled: locked,
      status: err ? 'error' : undefined,
      style: { width: '100%' },
      onFocus: () => setActiveField(f),
    }
    let ctrl = null
    const ft = f.field_type || f.type || 'text'
    if (ft === 'select' || ft === 'radio' || ft === 'checkbox') {
      const opts = parseOptions(f.options)
      // 存值可能是数字（JSON 解析后 0/1），选项 value 是字符串，直接传会导致
      // antd 找不到匹配项而把原始值（如 "0"）显示在下拉框里
      const strVal = (val === undefined || val === null || val === '') ? undefined : String(val)
      if (ft === 'select') {
        ctrl = <Select value={strVal} onChange={v => setField(f.code, v, f)}
          placeholder={`请选择${fieldName}`} style={{ width: '100%' }} allowClear
          status={err ? 'error' : undefined} onFocus={() => setActiveField(f)}>
          {opts.map(o => <Option key={String(o.value)} value={String(o.value)}>{o.label}</Option>)}
        </Select>
      } else if (ft === 'radio') {
        ctrl = <Radio.Group value={strVal} onChange={e => setField(f.code, e.target.value, f)}>
          {opts.map(o => <Radio key={String(o.value)} value={String(o.value)}>{o.label}</Radio>)}
        </Radio.Group>
      } else {
        ctrl = <Checkbox.Group value={Array.isArray(val) ? val.map(String) : (val == null || val === '' ? [] : [String(val)])}
          onChange={v => setField(f.code, v, f)}>
          {opts.map(o => <Checkbox key={String(o.value)} value={String(o.value)}>{o.label}</Checkbox>)}
        </Checkbox.Group>
      }
    } else if (ft === 'number') {
      ctrl = <InputNumber {...common} min={0} addonAfter={f.unit || undefined} />
    } else if (ft === 'date') {
      ctrl = <DatePicker value={val ? dayjs(val) : null}
        onChange={(_, ds) => setField(f.code, ds, f)}
        style={{ width: '100%' }} placeholder={`请选择${fieldName}`} />
    } else if (ft === 'textarea') {
      ctrl = <TextArea {...common} rows={2} />
    } else {
      ctrl = <Input {...common} />
    }

    return (
      <div className={`af-field ${locked ? 'af-field-locked' : ''}`} key={f.code}>
        <label htmlFor={f.code}>
          {!!f.required && <span className="af-required">*</span>}
          {fieldName}
          {locked && <span className="af-auto-tag"><LockOutlined /> 自动带入</span>}
          {f.auto === 'auto-editable' && <span className="af-auto-tag af-auto-edit"><EditOutlined /> 自动带入</span>}
          {f.unit && !['number'].includes(ft) && <em>（{f.unit}）</em>}
        </label>
        {ctrl}
        {err && <small className="af-field-error">{err}</small>}
      </div>
    )
  }

  // ── 报告助手：与表单双向联动 ───────────────────────────────────────────
  const applyContextSync = (applied) => {
    const patch = { ...(applied?.current_filling?.data || {}) }
    ;(applied?.field_fills || []).forEach((f) => {
      if (f?.code && nonEmpty(f.value)) patch[f.code] = f.value
    })
    if (Object.keys(patch).length) {
      setValues(prev => ({ ...prev, ...patch }))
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
    // 先把表单当前值同步到后端，保证智能体拿到最新数据
    await saveNow()
    setQuestion('')
    setMessages(prev => [
      ...prev,
      { role: 'user', content: q || '(上传文件)', fileMeta },
      { role: 'assistant', content: '', streaming: true },
    ])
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
          const fills = (payload?.field_fills || []).filter((f) =>
            f?.code && allFields.some(x => x.code === f.code) && nonEmpty(f.value))
          setMessages(prev => {
            const p = [...prev]
            p[p.length - 1] = {
              role: 'assistant',
              content: stripSyncLines(payload?.answer || '已为你更新表单，请核对后继续填写。'),
              fieldFills: fills.map(f => ({
                name: allFields.find(x => x.code === f.code)?.name || f.code,
                value: f.value,
              })),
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
      })
    } catch (e) {
      pushAssistant(`出错了：${e?.message || '请重试'}`, { error: true })
    } finally {
      setChatLoading(false)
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

  if (loading) return <GovShell title="郴州AI年报平台" titleSub="" englishTitle="Chenzhou AI Annual Report Platform" user={user}><div className="af-loading">正在加载报告…</div></GovShell>

  return (
    <GovShell
      title="郴州AI年报平台"
      titleSub=""
      englishTitle="Chenzhou AI Annual Report Platform"
      user={user}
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
              <Button icon={<SaveOutlined />} onClick={() => saveNow()}>保存</Button>
              <Button type="primary" icon={<CheckCircleFilled />} onClick={handleSubmit}>提交年报</Button>
            </div>
          </div>

          <div className="af-progress-bar">
            <div className="af-progress-meta">
              <span>填报进度：<b>{progressInfo.percent}%</b>（{progressInfo.done}/{progressInfo.total} 项）</span>
              <span>必填项：{progressInfo.requiredDone}/{progressInfo.requiredTotal}</span>
              <span>填写状态：<Tag className={`gov-tag ${report?.status === 'submitted' ? 'gold' : ''}`}>{STATUS_META[report?.status]?.label || '草稿'}</Tag></span>
              <span className="af-save-state">
                {dirty ? '有未保存修改…' : savedAt ? `已自动保存 ${savedAt.toLocaleTimeString()}` : '数据将自动保存'}
              </span>
            </div>
            <Progress percent={progressInfo.percent} strokeColor="#b8860b" trailColor="#efe6cd" showInfo={false} size="small" />
          </div>

          {visibleGroups.map((g) => (
            <div className="af-group" key={g.code}>
              <div className="af-group-head">
                <span className="af-group-no">{g.index}</span>
                <h3>{cleanFieldName(g.name)}</h3>
                <span className="af-group-count">{g.fields.length} 项</span>
              </div>
              <div className={`af-fields ${g.fields.length > 10 ? 'af-fields-3' : ''}`}>
                {g.fields.map(renderField)}
              </div>
            </div>
          ))}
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
                        <div key={j}><span>{cleanFieldName(f.name)}</span><b>{String(f.value)}</b></div>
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
              <Button icon={<PaperClipOutlined />} title="上传材料" onClick={() => fileRef.current?.click()} />
              <Button type="primary" icon={<SendOutlined />} loading={chatLoading}
                onClick={() => { sendQuestion(question, pendingFile); setPendingFile(null) }} />
            </div>
            <div className="af-chat-tip">模型：{models.find(m => m.id === modelId)?.display_name || models.find(m => m.id === modelId)?.name || '默认文本模型'}</div>
          </div>
        </aside>
      </div>

      <Modal
        className="af-history-modal"
        open={historyOpen}
        title={<span><HistoryOutlined /> 发现可复用的历史填报数据</span>}
        onCancel={() => setHistoryOpen(false)}
        maskClosable={false}
        width={920}
        footer={[
          <Button key="skip" onClick={() => setHistoryOpen(false)}>暂不复制</Button>,
          <Button key="apply" type="primary" loading={historyBusy} onClick={applyHistory}>
            复制到当前表单（{checkedCount}）
          </Button>,
        ]}
      >
        <div className="af-history-tip">
          在您的历史填报记录中检测到 <b>{historyMatches.length}</b> 个与当前报告编码相同的信息项。
          勾选后可一键复制历史值；复制将覆盖当前表单中已有的值。
        </div>
        <div className="af-history-toolbar">
          <Checkbox
            checked={allHistoryChecked}
            indeterminate={checkedCount > 0 && !allHistoryChecked}
            onChange={e => setHistoryChecked(
              Object.fromEntries(historyMatches.map(f => [f.code, e.target.checked])))}>
            全选
          </Checkbox>
          <Button size="small" onClick={selectOnlyEmpty}>仅选择当前未填写项</Button>
          <span className="af-history-count">已选 {checkedCount} / {historyMatches.length} 项</span>
        </div>
        <div className="af-history-table">
          <div className="af-history-tr af-history-th">
            <span>选择</span><span>信息项</span><span>历史值（可切换来源）</span>
            <span>数据来源</span><span>当前值</span>
          </div>
          {historyMatches.map(f => (
            <div className={`af-history-tr ${historyChecked[f.code] ? 'on' : ''}`} key={f.code}>
              <Checkbox checked={!!historyChecked[f.code]}
                onChange={e => setHistoryChecked(prev => ({ ...prev, [f.code]: e.target.checked }))} />
              <div className="af-history-name">
                <b>{cleanFieldName(f.name)}</b><small>{f.code}</small>
              </div>
              <Select size="small" style={{ width: '100%' }}
                value={historyChoice[f.code] ?? 0}
                onChange={v => setHistoryChoice(prev => ({ ...prev, [f.code]: v }))}>
                {f.candidates.map((c, i) => (
                  // select 字段显示选项名称（如「是/否」），其余字段显示原始值
                  <Option key={i} value={i}>{historyDisplayValue(f, c.value)}</Option>
                ))}
              </Select>
              <div className="af-history-src">
                <FileTextOutlined /> {historySource(f)}
              </div>
              <div className="af-history-cur">
                {nonEmpty(f.current) ? historyDisplayValue(f, f.current) : '未填写'}
              </div>
            </div>
          ))}
        </div>
      </Modal>
    </GovShell>
  )
}
