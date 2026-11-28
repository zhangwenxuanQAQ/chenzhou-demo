import React, { useState, useEffect, useRef, useCallback } from 'react'
import {
  Card, Row, Col, Tag, Typography, Button, Space,
  Upload, Progress, message, Empty, Input, Select, Modal,
  Table, Popconfirm, Popover, Checkbox,
} from 'antd'
import {
  FileTextOutlined, SendOutlined, UploadOutlined,
  FolderOpenOutlined, CheckCircleOutlined, LoadingOutlined,
  MessageOutlined, RollbackOutlined, RedoOutlined, HistoryOutlined,
  PlusOutlined, DeleteOutlined, SearchOutlined,
} from '@ant-design/icons'
import { apiClient } from '../services/api'
import { normalizeOptions } from '../data/formOptions'
import './FillingPage.css'

const { Text } = Typography
const { Search } = Input

/** 屏蔽 Hermes 同步指令行，避免流式输出中露出结构化 JSON */
const stripSyncLines = (text) => {
  const s = String(text || '')
  const idx = s.search(/(?:PLATFORM_SYNC_JSON|FIELD_FILLS_JSON)\s*:/)
  return idx >= 0 ? s.slice(0, idx).trimEnd() : s
}

// 模板版本号：兼容后端返回的 dict（current_version 为版本对象）/ 字符串两种结构
const versionOf = (t) => {
  const v = t?.current_version
  if (!v) return ''
  return typeof v === 'string' ? v : (v.version || '')
}

const FLOW_STATUS = {
  untouched: { label: '未填报', color: 'default' },
  filling:   { label: '填报中', color: 'blue' },
  pending:   { label: '待提交', color: 'orange' },
  submitted: { label: '已提交', color: 'green' },
}

// 根据 progress 推导状态
const flowStatusOf = (flow) => {
  const p = flow.progress ?? 0
  if (flow.status === 'submitted') return 'submitted'
  if (p >= 100) return 'pending'
  if (p > 0) return 'filling'
  return 'untouched'
}

// 「使用已有数据填充表单」发送的聊天消息文案
const BACKFILL_PROMPT = '使用已有数据填充表单'

// 填报进度：已填信息项数量 / 信息项总数
// 信息项以 fields.code 为准，step 占位行不计入
const calcProgress = (fields, data) => {
  const items = (fields || []).filter((f) => (f.field_type || f.type || '') !== 'step' && f.code)
  const total = items.length
  if (!total) return 0
  const D = (typeof data === 'string' ? (() => { try { return JSON.parse(data) } catch (e) { return {} } })() : data) || {}
  const filled = items.filter((f) => {
    const v = D[f.code]
    return v !== null && v !== undefined && String(v).trim() !== ''
  }).length
  return Math.min(100, Math.floor((filled / total) * 100))
}

// 展示用：按 code 取信息项名称
const buildFieldNameMap = (fields) =>
  Object.fromEntries((fields || []).map((f) => [f.code, f.name]))

const { TextArea } = Input

export default function FillingPage() {
  const [view, setView] = useState('flow') // 'flow' | 'template' | 'filling'
  const [flows, setFlows] = useState([])
  const [flowSearch, setFlowSearch] = useState({ name: '', status: '' })
  const [flowSelected, setFlowSelected] = useState([])
  const [flowLoading, setFlowLoading] = useState(false)
  const [newFlowModal, setNewFlowModal] = useState(false)
  const [newFlowForm, setNewFlowForm] = useState({
    name: '', description: '', form_id: undefined, form_version: undefined,
  })
  const [formVersions, setFormVersions] = useState([])
  const [savingFlow, setSavingFlow] = useState(null) // flow_id during "保存" click

  const [templates, setTemplates] = useState([])
  const [selectedTemplate, setSelectedTemplate] = useState(null)
  const [record, setRecord] = useState(null)
  const [flow, setFlow] = useState(null)
  const [html, setHtml] = useState('')
  const [formVersion, setFormVersion] = useState('')
  const [models, setModels] = useState([])
  const [modelId, setModelId] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [pendingFile, setPendingFile] = useState(null)
  const iframeRef = useRef(null)
  const chatRef = useRef(null)
  const formValuesRef = useRef({})
  const messagesRef = useRef([])

  // 撤销栈 / 初始数据 / 高亮集合（历史回填标记）/ 历史填报 Modal
  const historyStackRef = useRef([])
  const initialDataRef = useRef({})
  const highlightedCodesRef = useRef(new Set())
  const [historyVersion, setHistoryVersion] = useState(0) // 触发按钮 disable 状态重渲染
  const [backfillChecked, setBackfillChecked] = useState([])
  const [formInfoVisible, setFormInfoVisible] = useState(false)
  const [formFields, setFormFields] = useState([])
  const formFieldsRef = useRef([])
  const [fieldNameMap, setFieldNameMap] = useState({})
  useEffect(() => {
    formFieldsRef.current = formFields
    setFieldNameMap(buildFieldNameMap(formFields))
  }, [formFields])

  // 把登录用户信息暴露给表单布局 iframe，供 USER.* 触发的规则使用
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('user') || '{}')
      const custom = typeof saved.custom_fields === 'string'
        ? JSON.parse(saved.custom_fields || '{}') : (saved.custom_fields || {})
      window.__FORM_USER__ = { ...saved, ...custom }
    } catch (e) {
      window.__FORM_USER__ = {}
    }
  }, [])

  useEffect(() => { messagesRef.current = messages }, [messages])
  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight
  }, [messages])

  // 浏览器刷新/关闭时确认（始终注册，运行时判断有无已填数据）
  useEffect(() => {
    const handler = (e) => {
      if (view === 'filling' && record && Object.keys(formValuesRef.current || {}).length > 0) {
        e.preventDefault()
        e.returnValue = ''
      }
    }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [view, record?.id])

  // 挂载时加载已发布模板列表 & 模型库模型
  useEffect(() => {
    Promise.all([apiClient.getTemplates(), apiClient.getFillingModels()])
      .then(([tplRes, modelRes]) => {
        setTemplates((tplRes.data || []).filter((t) => t.is_published))
        const ms = (modelRes.data || []).filter((m) => m.is_active)
        setModels(ms)
        if (ms.length) setModelId(ms.find((m) => m.is_default)?.id || ms[0].id)
      })
      .catch(console.error)
  }, [])

  // 流程列表
  const refreshFlows = useCallback(async () => {
    try {
      setFlowLoading(true)
      const res = await apiClient.listFillingFlows({
        name: flowSearch.name || '',
        status: flowSearch.status || '',
      })
      setFlows(res.data || [])
    } catch (e) {
      console.error(e)
      message.error('加载流程失败')
    } finally {
      setFlowLoading(false)
    }
  }, [flowSearch])

  useEffect(() => { refreshFlows() }, [refreshFlows])

  // ==================== 表单保存 / 进度同步 ====================
  // 每填写一个信息项（iframe postMessage 回值）同步计算并保存进度
  // 发送前把 record.data（已保存的全部字段）与本次 dataMap 合并，防止进度回退
  // 进度由前端按当前字段填写情况计算后，随数据一起保存到后端
  const saveProgress = async (dataMap, status = 'filling') => {
    if (!record) return
    try {
      setSaving(true)
      const recData = (typeof record.data === 'string' ? JSON.parse(record.data || '{}') : record.data) || {}
      const mergedData = { ...recData, ...(dataMap || {}) }
      const progressStatus = status === 'submitted' ? 'submitted' : 'filling'
      const progress = progressStatus === 'submitted' ? 100 : calcProgress(formFieldsRef.current, mergedData)
      const res = await apiClient.saveRecord(record.id, {
        data: mergedData,
        progress,
        ...(status && { status }),
      })
      const next = res.data || {}
      setRecord(next)
      // 保存成功后清空增量，更新初始快照（返回/刷新时无未保存改动）
      const savedData = (typeof next.data === 'string' ? JSON.parse(next.data || '{}') : next.data) || mergedData
      initialDataRef.current = { ...savedData }
      formValuesRef.current = {}
      // 同步 flow（如果有 flow_id）
      if (flow) {
        try {
          const messages = messagesRef.current
          await apiClient.saveFillingFlow(flow.id, {
            data: mergedData,
            progress,
            model_id: modelId,
            messages: messages.map((m) => ({
              role: m.role, content: m.content,
              metadata: { fieldFills: m.fieldFills, filled: m.filled,
                          fieldOptions: m.fieldOptions, nextStep: m.nextStep,
                          nextAction: m.nextAction, progress: m.progress },
            })),
          })
        } catch (e) {
          console.warn('保存流程失败', e)
        }
      }
    } catch (e) {
      console.error(e)
    } finally {
      setSaving(false)
    }
  }

  // 保存按钮：强制同步一次（进度 + 数据 + 对话）
  const handleSaveNow = async (fid) => {
    const id = fid ?? flow?.id
    if (!id) return
    setSavingFlow(id)
    try {
      const recData = (typeof record?.data === 'string' ? JSON.parse(record.data || '{}') : record?.data) || {}
      const mergedData = { ...recData, ...(formValuesRef.current || {}) }
      const status = record?.status || 'filling'
      const progress = status === 'submitted' ? 100 : calcProgress(formFieldsRef.current, mergedData)
      // 1. 保存 record（合并已存数据 + 本次填写）
      if (record?.id) {
        const res = await apiClient.saveRecord(record.id, {
          data: mergedData,
          progress,
          status,
        })
        const next = res.data || record
        setRecord(next)
        // 保存成功后更新初始快照（返回/刷新时无未保存改动）
        const savedData = (typeof next.data === 'string' ? JSON.parse(next.data || '{}') : next.data) || mergedData
        initialDataRef.current = { ...savedData }
      }
      // 2. 保存 flow（最新数据 + 进度 + 对话）
      await apiClient.saveFillingFlow(id, {
        data: mergedData,
        progress,
        model_id: modelId,
        messages: messagesRef.current.map((m) => ({
          role: m.role, content: m.content,
          metadata: { fieldFills: m.fieldFills, filled: m.filled,
                      fieldOptions: m.fieldOptions, nextStep: m.nextStep,
                      nextAction: m.nextAction, progress: m.progress },
        })),
      })
      formValuesRef.current = {}
      message.success('已保存')
      refreshFlows()
    } catch (e) {
      message.error('保存失败：' + e.message)
    } finally {
      setSavingFlow(null)
    }
  }

  // 从流程列表打开流程 → 加载 html / 历史消息 / 数据
  const handleOpenFlow = async (f) => {
    try {
      const flowRes = await apiClient.getFillingFlow(f.id)
      const fl = flowRes.data || {}
      const rec = fl.form_record || {}
      if (!rec.id) return message.error('流程关联的填报记录不存在')
      setFlow(fl)
      setRecord(rec)
      setSelectedTemplate({
        id: fl.form_id, name: fl.form_name, description: fl.description,
        current_version: fl.form_version,
      })
      const fRes = await apiClient.getRecordFields(rec.id)
      const d = fRes.data || {}
      setFormVersion(fl.form_version || d.version || '')
      setHtml(d.html || '')
      setFormFields(d.fields || [])
      formValuesRef.current = {}
      // 用 record.data（最权威）合并 flow.data，以 record 优先
      const recData = (typeof rec.data === 'string' ? JSON.parse(rec.data || '{}') : rec.data) || {}
      const data = { ...(fl.data || {}), ...recData }
      initialDataRef.current = { ...data }
      historyStackRef.current = []
      highlightedCodesRef.current = new Set()
      setHistoryVersion((v) => v + 1)
      window.__FORM_DATA__ = data
      // 历史消息
      try {
        const mRes = await apiClient.getFillingFlowMessages(f.id)
        const list = (mRes.data || []).map((m) => ({
          role: m.role, content: m.content,
          filled: m.filled, fieldOptions: m.fieldOptions,
          nextStep: m.nextStep, nextAction: m.nextAction, progress: m.progress,
          streaming: false, error: false,
          ts: Date.now() + parseInt(Math.random() * 1000),
        }))
        setMessages(list)
        messagesRef.current = list
      } catch (err) {
        console.warn('加载历史消息失败', err)
      }
      setView('filling')
    } catch (e) {
      message.error('打开流程失败：' + e.message)
    }
  }

  // 监听 iframe 表单 value 事件（手动填写触发时自动保存；聊天填充不触发自动保存）
  const aiFilledAtRef = useRef({}) // code -> timestamp，近期由聊天/AI 填充的字段不自动保存
  useEffect(() => {
    let timer = null
    const onMsg = (e) => {
      const d = e.data
      if (!d || d.type !== 'form-value') return
      formValuesRef.current[d.code] = d.value
      const aiAt = aiFilledAtRef.current[d.code] || 0
      if (Date.now() - aiAt < 3000) return
      clearTimeout(timer)
      timer = setTimeout(() => saveProgress(formValuesRef.current, record?.status), 800)
    }
    window.addEventListener('message', onMsg)
    return () => {
      window.removeEventListener('message', onMsg)
      clearTimeout(timer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [record?.id])

  // AI 联动填充：postMessage 注入 iframe 并保存进度；同时在撤销栈压入当前状态
  const pushHistory = () => {
    const snap = { ...formValuesRef.current }
    historyStackRef.current.push(snap)
    if (historyStackRef.current.length > 50) historyStackRef.current.shift()
    setHistoryVersion((v) => v + 1)
  }

  const fillFormField = (fieldFills) => {
    if (!fieldFills?.length) return
    const win = iframeRef.current?.contentWindow
    pushHistory()
    const ts = Date.now()
    const highlightCodes = []
    fieldFills.forEach((f) => {
      if (!win || !f.code) return
      const value = typeof f.value === 'string' ? f.value : JSON.stringify(f.value)
      formValuesRef.current[f.code] = value
      aiFilledAtRef.current[f.code] = ts
      win.postMessage({ type: 'form-set-value', code: f.code, value }, '*')
      highlightCodes.push(f.code)
    })
    // 高亮聊天填充的信息项
    highlightedCodesRef.current = new Set(highlightCodes)
    win?.postMessage({ type: 'form-highlight', codes: highlightCodes }, '*')
  }

  // 用户点击 field_options 内 chip 后，写入该字段（聊天操作，不自动保存，高亮提示）
  const applyFieldOption = (code, value) => {
    const win = iframeRef.current?.contentWindow
    if (!win || !code || value === undefined || value === null || value === '') return
    pushHistory()
    const strVal = typeof value === 'string' ? value : JSON.stringify(value)
    win.postMessage({ type: 'form-set-value', code, value: strVal }, '*')
    formValuesRef.current[code] = strVal
    aiFilledAtRef.current[code] = Date.now()
    // 高亮该字段
    highlightedCodesRef.current.add(code)
    win.postMessage({ type: 'form-highlight', codes: [code] }, '*')
    // 聊天路径不会触发 iframe 自动保存，由前端计算进度并保存
    saveProgress(formValuesRef.current, record?.status || 'filling')
  }

  // ==================== 回退 / 重置 ====================
  const handleUndo = () => {
    const stack = historyStackRef.current
    if (!stack.length) return
    const prev = stack.pop()
    setHistoryVersion((v) => v + 1)
    const win = iframeRef.current?.contentWindow
    if (win) {
      // 先标记当前所有 keys
      const nextKeys = Object.keys(prev)
      Object.keys(formValuesRef.current).forEach((k) => {
        if (!(k in prev)) win.postMessage({ type: 'form-set-value', code: k, value: '' }, '*')
      })
      nextKeys.forEach((k) => {
        const val = prev[k]
        const strVal = typeof val === 'string' ? val : (val === undefined || val === null ? '' : JSON.stringify(val))
        win.postMessage({ type: 'form-set-value', code: k, value: strVal }, '*')
      })
      // 回退后清空高亮（仅保留当前高亮的子集）
      win.postMessage({ type: 'form-highlight', clear: true }, '*')
      win.postMessage({ type: 'form-highlight', codes: Array.from(highlightedCodesRef.current) }, '*')
    }
    formValuesRef.current = prev
    saveProgress(prev)
    message.success('已回退到上一次填写状态')
  }

  const handleReset = () => {
    if (!record) return
    Modal.confirm({
      title: '重置表单',
      content: '确定要重置表单到进入页面时的初始数据吗？此操作无法恢复。',
      okText: '重置',
      okType: 'danger',
      cancelText: '取消',
      onOk: () => {
        const initial = initialDataRef.current || {}
        const win = iframeRef.current?.contentWindow
        if (win) {
          const nextKeys = Object.keys(initial)
          Object.keys(formValuesRef.current).forEach((k) => {
            if (!(k in initial)) win.postMessage({ type: 'form-set-value', code: k, value: '' }, '*')
          })
          nextKeys.forEach((k) => {
            const val = initial[k]
            const strVal = typeof val === 'string' ? val : (val === undefined || val === null ? '' : JSON.stringify(val))
            win.postMessage({ type: 'form-set-value', code: k, value: strVal }, '*')
          })
          win.postMessage({ type: 'form-highlight', clear: true }, '*')
        }
        formValuesRef.current = { ...initial }
        historyStackRef.current = []
        highlightedCodesRef.current = new Set()
        setHistoryVersion((v) => v + 1)
        saveProgress(initial)
        message.success('表单已重置')
      },
    })
  }

  // ==================== 历史填报回填（复用已有数据 - 聊天消息内勾选） ====================
  const confirmBackfillFromChat = (backfillMsgItems, checkedCodes) => {
    const data = Object.fromEntries(
      backfillMsgItems.filter((it) => checkedCodes.has(it.code)).map((it) => [it.code, it.value]),
    )
    if (!Object.keys(data).length) return message.warning('请至少选择一个信息项')
    highlightedCodesRef.current = new Set(Object.keys(data))
    setHistoryVersion((v) => v + 1)
    pushHistory()
    const win = iframeRef.current?.contentWindow
    Object.entries(data).forEach(([code, value]) => {
      if (!win || !code) return
      const strVal = typeof value === 'string' ? value : (value === undefined || value === null ? '' : JSON.stringify(value))
      formValuesRef.current[code] = strVal
      win.postMessage({ type: 'form-set-value', code, value: strVal }, '*')
    })
    if (win) {
      win.postMessage({ type: 'form-highlight', codes: Array.from(highlightedCodesRef.current) }, '*')
    }
    saveProgress(formValuesRef.current, record?.status || 'filling')
    // 标记该消息为"已处理"，不再显示勾选区，并记录回填数量（用于展示）
    const backfilled = Object.keys(data).length
    setMessages((prev) => prev.map((m) =>
      m.backfillPrompt ? { ...m, backfillConfirmed: true, backfillCount: backfilled } : m,
    ))
    message.success(`已回填 ${Object.keys(data).length} 个信息项`)
  }

  // ==================== 聊天顶部功能按钮 ====================
  // 「使用已有数据填充表单」：以聊天消息发送，由模型通过服务端 tools 获取用户资料和历史填报，再生成 field_fills
  const handleToolbarBackfill = () => {
    if (!selectedTemplate) return message.warning('请选择表单后再使用已有数据')
    sendChat(BACKFILL_PROMPT)
  }

  // ==================== 选择填报表单（模板列表 → 创建流程 → 进入填表） ====================
  const handleSelectForm = async (t, versionHint = null) => {
    try {
      // 1) 调 select-form 拿 record（会创建/复用一个 draft form_record）
      const res = await apiClient.selectForm(t.id)
      const rec = res.data || {}
      // 2) 拉当前版本的详情，作为 selection
      const vRes = versionHint
        ? { data: versionHint }
        : { data: { version: (t.current_version && typeof t.current_version === 'string') ? t.current_version : (t.current_version || {}), form_name: t.name } }
      // 3) 创建填报流程
      const flowRes = await apiClient.createFillingFlow({
        name: `${t.name}-填报流程`,
        description: t.description || '',
        form_id: t.id,
        form_version: (typeof vRes.data?.version === 'string') ? vRes.data.version : (vRes.data?.version || ''),
        form_version_id: vRes.data?.id,
        form_name: t.name,
      })
      const newFlowId = flowRes.data?.id
      setRecord(rec)
      setFlow(flowRes.data)
      setSelectedTemplate(t)
      setMessages([])
      formValuesRef.current = {}
      // 新建流程：从空白开始，不继承旧数据
      initialDataRef.current = {}
      historyStackRef.current = []
      highlightedCodesRef.current = new Set()
      setHistoryVersion((v) => v + 1)
      window.__FORM_DATA__ = {}
      const fRes = await apiClient.getRecordFields(rec.id)
      const d = fRes.data || {}
      setFormFields(d.fields || [])
      setFormVersion(d.version || versionOf(t))
      setHtml(d.html || '')
      setView('filling')
      // 流程保存草稿（新建流程 data 从空白开始）
      try {
        await apiClient.saveFillingFlow(newFlowId, {
          data: {}, progress: 0,
        })
      } catch (e) {
        console.warn('流程初始保存失败', e)
      }
    } catch (e) {
      message.error('创建流程失败：' + e.message)
    }
  }

  // ==================== 模型聊天（SSE，流式 + 表单联动） ====================
  const sendChat = async (text, fileMeta = null) => {
    if (!record || (!text && !fileMeta)) return
    if (!modelId) { message.warning('请先选择一个模型'); return }
    setLoading(true)
    setMessages((prev) => [
      ...prev,
      { role: 'user', content: text || '(文件)', time: '', fileMeta: fileMeta || null },
      { role: 'assistant', content: '', streaming: true },
    ])
    try {
      await apiClient.fillingChatStream({
        record_id: record.id,
        question: text || '请识别上传文件并填写表单',
        model_id: modelId,
        file_id: fileMeta?.file_id || '',
        flow_id: flow?.id || null,
      }, {
        onDelta: (delta) => {
          setMessages((prev) => {
            const p = [...prev]
            const last = p[p.length - 1]
            p[p.length - 1] = {
              ...last, content: stripSyncLines((last.content || '') + delta), streaming: true,
            }
            return p
          })
        },
        onDone: (payload) => {
          const answer = stripSyncLines(payload?.answer ?? '')
          const fieldOptions = payload?.field_options || []
          const nextStep = payload?.next_step || ''
          const nextAction = payload?.next_action || ''
          const progress = payload?.progress
          const isBackfillRequest = text && text.includes(BACKFILL_PROMPT)
          // 仅接受属于当前表单的信息项，过滤模型可能误返回的其它模板 code
          const validCodes = new Set(formFieldsRef.current.map((f) => f.code).filter(Boolean))
          const fieldFills = (payload?.field_fills || [])
            .filter((f) => f?.code && validCodes.has(f.code)
              && f.value != null && String(f.value).trim() !== '')
          if (isBackfillRequest && fieldFills.length) {
            // 「使用已有数据」：不直接写入，存为勾选确认消息
            const items = fieldFills.map((f) => ({
              code: f.code,
              name: formFieldsRef.current.find((ff) => ff.code === f.code)?.name || f.code,
              value: f.value,
              valueText: typeof f.value === 'object' ? JSON.stringify(f.value) : String(f.value ?? ''),
              selected: true,
            }))
            setMessages((prev) => {
              const p = [...prev]
              p[p.length - 1] = {
                role: 'assistant',
                content: answer,
                kind: 'backfill_prompt',
                backfillPrompt: true,
                backfillItems: items,
                backfillConfirmed: false,
              }
              return p
            })
            setBackfillChecked(items.map((it) => it.code))
          } else {
            fillFormField(fieldFills)
            // 聊天填充会抑制 iframe 自动保存，这里由前端计算进度并保存到后端
            if (fieldFills.length) saveProgress(formValuesRef.current, record?.status || 'filling')
            const nameOf = (code) => fieldNameMap[code] || formFieldsRef.current.find((ff) => ff.code === code)?.name || code
            const filledNames = fieldFills.map((f) => nameOf(f.code))
            setMessages((prev) => {
              const p = [...prev]
              p[p.length - 1] = {
                role: 'assistant',
                content: answer,
                filled: fieldFills.length || undefined,
                filledNames,
                progress,
                fieldOptions,
                nextStep,
                nextAction,
              }
              return p
            })
          }
        },
        onError: (err) => {
          message.error('对话失败：' + err.message)
          setMessages((prev) => {
            const p = [...prev]
            p[p.length - 1] = { role: 'assistant', content: p[p.length - 1].content || '(请求失败)', error: true }
            return p
          })
        },
      })
    } catch (e) {
      message.error('对话请求失败：' + e.message)
      setMessages((prev) => {
        const p = [...prev]
        p[p.length - 1] = { role: 'assistant', content: p[p.length - 1].content || '(请求失败)', error: true }
        return p
      })
    } finally {
      setLoading(false)
    }
  }

  const handleSend = () => {
    const text = input.trim()
    const fileMeta = pendingFile
    setInput('')
    setPendingFile(null)
    sendChat(text, fileMeta)
  }

  const handleFileSelect = async (file) => {
    try {
      setPendingFile({ name: file.name, size: (file.size / 1024).toFixed(1) + ' KB', loading: true })
      const res = await apiClient.uploadFile(file)
      setPendingFile({
        name: file.name,
        size: (file.size / 1024).toFixed(1) + ' KB',
        file_id: res.data?.file_id,
      })
      message.success('文件已上传，可发送对话')
    } catch (e) {
      message.error('文件上传失败')
    }
    return false // 阻止 antd 自动上传
  }

  // ==================== 选择填报表单视图 ====================
  const renderSelectionView = () => (
    <div className="template-selection">
      <div className="selection-header">
        <FileTextOutlined className="selection-icon" />
        <div>
          <h3>选择填报表单</h3>
          <p>请选择需要填报的年报表单模板，选择后可进入智能填报界面</p>
        </div>
      </div>
      <Row gutter={[16, 16]}>
        {templates.map((t) => (
          <Col xs={24} sm={12} lg={8} xl={6} key={t.id}>
            <Card hoverable className="template-card" onClick={() => handleSelectForm(t)}>
              <div className="template-card-header">
                <FileTextOutlined className="icon" />
                <Tag color={t.entity_type === '私营公司' ? 'blue' : t.entity_type === '股份有限公司' ? 'purple' : 'default'}>
                  {t.entity_type}
                </Tag>
              </div>
              <h4 className="template-name">{t.name}</h4>
              <p className="template-desc">{t.description}</p>
              <div className="template-meta">
                <Tag color="green">{versionOf(t)}</Tag>
                <span className="version-text">表单版本</span>
                <span className="field-count">
                  {t.field_count ? `共 ${t.field_count} 个信息项` : (t.current_version?.fields?.length ? `共 ${t.current_version.fields.length} 个信息项` : '')}
                </span>
              </div>
              {saving && <div className="template-loading">保存中…</div>}
            </Card>
          </Col>
        ))}
      </Row>
      {templates.length === 0 && (
        <Empty description="暂无已发布的填报表单模板，请先在表单管理中发布" />
      )}
    </div>
  )

  // ==================== 填报视图（HTML 渲染 + 模型聊天） ====================
  const renderFillingView = () => (
    <>
      <Row className="filling-row" gutter={[16, 16]}>
      {/* 左侧：表单 HTML 渲染 */}
      <Col className="filling-form-col" xs={24} md={14} lg={15}>
        <Card
          title={
            <Space>
              <Text strong>{record?.template_name || selectedTemplate?.name}</Text>
              {formVersion && <Tag color="green">{formVersion}</Tag>}
            </Space>
          }
          extra={
            <Space>
              {record && (
                <Tag color={record.progress >= 100 ? 'green' : record.progress > 0 ? 'blue' : 'default'}>
                  进度 {record.progress || 0}%
                </Tag>
              )}
              <Button size="small" type="primary"
                icon={savingFlow ? <LoadingOutlined /> : <CheckCircleOutlined />}
                loading={savingFlow !== null && savingFlow !== undefined}
                onClick={() => handleSaveNow()}
                disabled={!record}>
                保存
              </Button>
              <Button size="small" icon={<RollbackOutlined />}
                disabled={historyStackRef.current.length === 0}
                onClick={handleUndo}>
                回退
              </Button>
              <Button size="small" danger icon={<RedoOutlined />}
                onClick={handleReset}>
                重置
              </Button>
              <Button size="small" icon={<FileTextOutlined />}
                onClick={() => setFormInfoVisible(true)}>
                表单信息
              </Button>
              <Button size="small" icon={<FolderOpenOutlined />}
                onClick={() => {
                  // 判断是否有未保存的改动（formValuesRef 非空但与初始数据不同）
                  const curVals = formValuesRef.current || {}
                  const initVals = initialDataRef.current || {}
                  const hasChanges = Object.keys(curVals).some((k) =>
                    (curVals[k] || '') !== (initVals[k] || '')
                  ) || Object.keys(initVals).some((k) =>
                    curVals[k] === undefined && (initVals[k] || '') !== ''
                  )
                  const doLeave = () => {
                    setSelectedTemplate(null)
                    setRecord(null)
                    setHtml('')
                    setFormVersion('')
                    setMessages([])
                    setModelId(null)
                    setInput('')
                    setBackfillChecked([])
                    formValuesRef.current = {}
                    historyStackRef.current = []
                    initialDataRef.current = {}
                    highlightedCodesRef.current = new Set()
                    delete window.__FORM_DATA__
                    delete window.__BACKFILL_CODES__
                    setFlow(null)
                    setView('flow')
                    refreshFlows()
                  }
                  if (hasChanges) {
                    Modal.confirm({
                      title: '离开填报页面',
                      content: '表单填写内容尚未保存，确定要离开吗？未保存的数据将会丢失。',
                      okText: '离开',
                      okType: 'danger',
                      cancelText: '取消',
                      onOk: doLeave,
                    })
                  } else {
                    doLeave()
                  }
                }}>
                返回流程列表
              </Button>
            </Space>
          }
          bodyStyle={{ padding: 0 }}
        >
          {record && (
            <div className="form-header-wrap" style={{ padding: '12px 16px 0' }}>
              <Progress
                percent={record.progress || 0}
                strokeColor={{ from: '#108ee9', to: '#87d068' }}
                size={['100%', 8]}
              />
            </div>
          )}
          {html ? (
            <div className="form-iframe-wrap">
              <iframe
                ref={iframeRef}
                title="form-layout"
                className="form-iframe"
                sandbox="allow-scripts allow-same-origin allow-forms allow-modals"
                // eslint-disable-next-line react/no-danger
                srcDoc={html}
              />
            </div>
          ) : (
            <Empty
              description="该表单模板尚未生成渲染 HTML，请先在表单管理页生成并重新发布该版本"
              style={{ padding: '48px 0' }}
            />
          )}
        </Card>
      </Col>

      {/* 右侧：报告助手聊天（模型选择 + 表单联动） */}
      <Col className="filling-chat-col" xs={24} md={10} lg={9}>
        <Card
          title={
            <Space>
              <Text strong>报告助手</Text>
              {record && (
                <Tag color={record.status === 'submitted' ? 'green' : 'blue'}>
                  {record.status === 'submitted' ? '已提交' : '填报中'}
                </Tag>
              )}
            </Space>
          }
          bodyStyle={{ padding: 0 }}
        >
          <div className="chat-card">
            {/* 模型选择（模型库） */}
            <div className="chat-model-bar">
              <span className="chat-model-label">模型</span>
              <Select
                size="small"
                style={{ flex: 1 }}
                placeholder="选择对话模型"
                value={modelId ?? undefined}
                onChange={(v) => setModelId(v)}
                options={models.map((m) => ({
                  label: m.display_name || m.name,
                  value: m.id,
                }))}
              />
            </div>

            {/* 功能按钮：使用已有数据填充表单 */}
            <div className="chat-toolbar">
              <Button
                size="small"
                icon={<HistoryOutlined />}
                disabled={!record || !selectedTemplate}
                onClick={handleToolbarBackfill}
              >
                使用已有数据填充表单
              </Button>
              <Button
                size="small"
                icon={<DeleteOutlined />}
                disabled={messages.length === 0}
                onClick={() => {
                  setMessages([])
                  setBackfillChecked([])
                  historyStackRef.current = []
                  formValuesRef.current = {}
                }}
              >
                清空
              </Button>
            </div>

            {/* 消息区 */}
            <div className="chat-messages" ref={chatRef}>
              {messages.length === 0 ? (
                <div className="chat-empty">
                  <MessageOutlined style={{ fontSize: 32 }} />
                  <p>你好！我可以帮你解答填报问题，并根据回答自动填充表单信息。</p>
                </div>
              ) : (
                messages.map((m, i) => (
                  <div
                    key={i}
                    className={`chat-msg ${m.role}`}
                  >
                    <div className="chat-msg-bubble">
                      {m.content || (m.streaming ? '' : null)}
                      {m.streaming && <span className="chat-cursor">▍</span>}
                    </div>
                    {m.fileMeta && (
                      <div className="chat-file-meta">
                        <FileTextOutlined style={{ fontSize: 11, marginRight: 4 }} />
                        {m.fileMeta.name} {m.fileMeta.size}
                      </div>
                    )}
                    {/* 用户资料卡片（四象限） */}
                    {m.kind === 'user_card' && m.userCard && (
                      <div className="chat-user-card">
                        <div className="chat-user-card-grid">
                          <div className="chat-card-cell">
                            <span className="chat-card-cell-label">姓名</span>
                            <span className="chat-card-cell-value">{m.userCard.display_name || '-'}</span>
                          </div>
                          <div className="chat-card-cell">
                            <span className="chat-card-cell-label">公司</span>
                            <span className="chat-card-cell-value" title={m.userCard.company_name}>{m.userCard.company_name || '-'}</span>
                          </div>
                          <div className="chat-card-cell">
                            <span className="chat-card-cell-label">联系方式</span>
                            <span className="chat-card-cell-value">{[m.userCard.phone, m.userCard.email].filter(Boolean).join(' / ') || '-'}</span>
                          </div>
                          <div className="chat-card-cell">
                            <span className="chat-card-cell-label">统一信用码</span>
                            <span className="chat-card-cell-value" title={m.userCard.unified_credit_code}>{m.userCard.unified_credit_code || '-'}</span>
                          </div>
                          <div className="chat-card-cell">
                            <span className="chat-card-cell-label">注册资本 / 企业类型</span>
                            <span className="chat-card-cell-value">{[m.userCard.registered_capital, m.userCard.company_type].filter(Boolean).join(' / ') || '-'}</span>
                          </div>
                          <div className="chat-card-cell">
                            <span className="chat-card-cell-label">成立日期 / 法人</span>
                            <span className="chat-card-cell-value">{[m.userCard.established_date, m.userCard.legal_person].filter(Boolean).join(' / ') || '-'}</span>
                          </div>
                        </div>
                      </div>
                    )}
                    {m.filled > 0 && (
                      <div className="chat-field-fills" title={Array.isArray(m.filledNames) ? m.filledNames.join('、') : undefined}>
                        <CheckCircleOutlined style={{ marginRight: 4, color: '#52c41a', fontSize: 11 }} />已自动填入 {m.filled} 个信息项
                        {Array.isArray(m.filledNames) && m.filledNames.length > 0 && (
                          <span style={{ color: '#8c8c8c', marginLeft: 4 }}>
                            {m.filledNames.join('、')}
                          </span>
                        )}
                        {typeof m.progress === 'number' && <em>，进度 {m.progress}%</em>}
                      </div>
                    )}
                    {m.backfillPrompt && (
                      <div className="chat-backfill-prompt">
                        {m.backfillConfirmed ? (
                          <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#52c41a', fontSize: 12, marginTop: 6 }}>
                            <CheckCircleOutlined />
                            已确认回填{typeof m.backfillCount === 'number' ? ` ${m.backfillCount} 个信息项，进度已同步更新` : ''}
                          </div>
                        ) : (
                          <div style={{ marginTop: 8, border: '1px solid #f0f0f0', borderRadius: 6, padding: 10, background: '#fafafa', maxHeight: 240, overflowY: 'auto' }}>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 6 }}>
                              <span style={{ fontSize: 11, color: '#8c8c8c' }}>勾选需要回填的信息项（当前已选 {backfillChecked.length} 项）</span>
                              <Checkbox.Group
                                value={backfillChecked}
                                onChange={(vals) => setBackfillChecked(vals)}
                                style={{ display: 'none' }}
                              />
                              <Button
                                size="small"
                                type="primary"
                                disabled={backfillChecked.length === 0 || !m.backfillItems?.length}
                                onClick={() => confirmBackfillFromChat(m.backfillItems || [], new Set(backfillChecked))}
                              >确认回填</Button>
                            </div>
                            {(m.backfillItems || []).map((it) => (
                              <div
                                key={it.code}
                                style={{ display: 'flex', gap: 8, padding: '4px 0', borderBottom: '1px dashed #f5f5f5', alignItems: 'flex-start' }}
                              >
                                <Checkbox
                                  checked={backfillChecked.includes(it.code)}
                                  onChange={(e) => setBackfillChecked((prev) => e.target.checked ? [...prev, it.code] : prev.filter((c) => c !== it.code))}
                                  style={{ marginTop: 1 }}
                                />
                                <div style={{ flex: 1, display: 'flex', gap: 8, fontSize: 12 }}>
                                  <span style={{ flex: '0 0 180px', color: '#595959' }}>{it.name || it.code}</span>
                                  <span style={{ flex: 1, wordBreak: 'break-all', fontVariantNumeric: 'tabular-nums' }}>{it.valueText}</span>
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                    {m.nextAction && m.nextAction !== '' && !m.error && (
                      <div className="chat-next-action">
                        <span className="chat-next-action-label">下一步操作：</span>
                        <Button
                          size="small"
                          className="chat-next-action-btn"
                          onClick={async () => {
                            if (!modelId) {
                              message.warning('请先选择模型')
                              return
                            }
                            // 空字串防止 answer 里已经写过相同字段，把这句直接发给后端让其继续
                            await sendChat(m.nextAction)
                          }}
                        >
                          <SendOutlined style={{ fontSize: 11 }} />
                          {m.nextAction}
                        </Button>
                      </div>
                    )}
                    {m.fieldOptions?.length > 0 && (
                      <div className="chat-field-options">
                        {m.fieldOptions.map((opt, j) => (
                          <div key={j} className="chat-field-opt-group">
                            <span className="chat-field-opt-name">{opt.field_name || opt.code}</span>
                            <div className="chat-field-opt-chips">
                              {normalizeOptions(opt.options).map(({ label, value }, k) => (
                                  <Tag
                                    key={k}
                                    className="chat-field-opt-chip"
                                    onClick={() => applyFieldOption(opt.code, value)}
                                  >
                                    {label}
                                  </Tag>
                                ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                    {m.nextStep && m.nextStep !== '' && !m.error && (
                      <Button
                        type="primary"
                        size="small"
                        className="chat-next-step-btn"
                        onClick={async () => {
                          try {
                            await apiClient.saveRecord(record.id, { data: { ...formValuesRef.current } })
                            // 简单：refresh record；后续可加真正的 step 跳转接口
                            const rec = await apiClient.getRecord(record.id)
                            setRecord(rec.data || rec)
                          } catch (e) {
                            message.error('保存失败')
                          }
                        }}
                      >
                        下一步：{m.nextStep} →
                      </Button>
                    )}
                    {m.error && (
                      <div className="chat-error">出错了，请重试</div>
                    )}
                  </div>
                ))
              )}
            </div>

            {/* 输入区：随卡片 flex 流，固定在卡片底部 */}
            <div className="chat-input-area">
              <div
                className="chat-input-box"
                onMouseEnter={(e) => (e.currentTarget.style.borderColor = '#1677ff')}
                onMouseLeave={(e) => (e.currentTarget.style.borderColor = '#d9d9d9')}
              >
                <Input.TextArea
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="询问填报问题或粘贴企业信息，Enter 发送 / Shift+Enter 换行"
                  variant="borderless"
                  autoSize={{ minRows: 2, maxRows: 5 }}
                  onPressEnter={(e) => {
                    if (!e.shiftKey && !loading) { e.preventDefault(); handleSend() }
                  }}
                  style={{ padding: 0, resize: 'none', background: 'transparent' }}
                />
                {/* 已选文件提示（置入输入框内，可移除） */}
                {pendingFile && (
                  <div className="chat-file-chip">
                    <span>{pendingFile.name}</span>
                    {pendingFile.size && <em>{pendingFile.size}</em>}
                    <span className="chat-file-clear" onClick={() => setPendingFile(null)}>✕</span>
                  </div>
                )}
                <div
                  className="chat-input-actions"
                  style={{ visibility: loading ? 'hidden' : 'visible' }}
                >
                  {/* 上传文件按钮（左） */}
                  <Upload
                    beforeUpload={(f) => handleFileSelect(f)}
                    showUploadList={false}
                    accept=".txt,.pdf,.doc,.docx,.xls,.xlsx,.md,.csv,.jpg,.png"
                    maxCount={1}
                  >
                    <Button size="small" icon={<UploadOutlined />}>上传文件</Button>
                  </Upload>
                  {/* 发送按钮（右） */}
                  <Button
                    type="primary"
                    size="small"
                    icon={loading ? <LoadingOutlined /> : <SendOutlined />}
                    loading={loading}
                    disabled={loading || (!input.trim() && !pendingFile)}
                    onClick={handleSend}
                  >
                    发送
                  </Button>
                </div>
              </div>
            </div>
          </div>
        </Card>
      </Col>
    </Row>
    </>
  )

  // ==================== 首页：填报流程列表 ====================
  const renderFlowLayout = () => {
    const columns = [
      {
        title: '表单名称',
        dataIndex: 'form_name',
        key: 'form_name',
        render: (v, r) => (
          <a onClick={() => handleOpenFlow(r)} style={{ fontWeight: 500 }}>
            {r.form_name || v || '(表单)'}
          </a>
        ),
      },
      {
        title: '版本号',
        dataIndex: 'form_version', key: 'form_version',
        render: (v) => v ? <Tag color="green">{v}</Tag> : '-',
        width: 100,
      },
      {
        title: '进度',
        dataIndex: 'progress', key: 'progress', width: 120,
        render: (p = 0) => (
          <Progress percent={p} size="small" style={{ width: 100, margin: 0 }} />
        ),
      },
      {
        title: '填写状态',
        key: '_status', width: 100,
        render: (_, r) => {
          const st = flowStatusOf(r)
          return <Tag color={FLOW_STATUS[st]?.color || 'default'}>{FLOW_STATUS[st]?.label || st}</Tag>
        },
      },
      {
        title: '创建人', dataIndex: 'created_by_name', key: 'created_by_name', width: 120,
        render: (v) => v || '-',
      },
      {
        title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 160,
        render: (v) => (v || '').replace('T', ' ').split('.')[0],
      },
      {
        title: '操作', key: '_op', width: 80, align: 'center',
        render: (_, r) => (
          <Popconfirm
            title="确认删除此流程？"
            okText="删除"
            cancelText="取消"
            onConfirm={(e) => {
              e?.stopPropagation()
              apiClient.deleteFillingFlows([r.id])
                .then(() => { message.success('已删除'); refreshFlows() })
                .catch((e2) => message.error(e2.message))
            }}
          >
            <Button danger type="link" size="small" icon={<DeleteOutlined />}
              onClick={(e) => e.stopPropagation()} />
          </Popconfirm>
        ),
      },
    ]
    return (
      <div>
        <Card title={
          <Space>
            <HistoryOutlined />
            <span>填报流程</span>
            {flows.length > 0 && <Tag>{flows.length}</Tag>}
          </Space>
        } extra={
          <Space>
            {flowSelected.length > 0 && (
              <Popconfirm title={`删除 ${flowSelected.length} 条？`} onConfirm={async () => {
                try {
                  await apiClient.deleteFillingFlows(flowSelected)
                  setFlowSelected([])
                  refreshFlows()
                  message.success('已删除')
                } catch (e) { message.error(e.message) }
              }}>
                <Button danger icon={<DeleteOutlined />} size="small">批量删除 ({flowSelected.length})</Button>
              </Popconfirm>
            )}
            <Button type="primary" icon={<PlusOutlined />} size="small" onClick={() => setNewFlowModal(true)}>
              新增流程
            </Button>
          </Space>
        } bodyStyle={{ padding: 16 }}
        >
          <Space style={{ marginBottom: 12 }} wrap>
            <Search
              placeholder="按名称搜索"
              allowClear
              style={{ width: 220 }}
              onSearch={(v) => setFlowSearch({ ...flowSearch, name: v })}
            />
            <Select
              placeholder="状态"
              allowClear
              style={{ width: 130 }}
              value={flowSearch.status || undefined}
              onChange={(v) => setFlowSearch({ ...flowSearch, status: v || '' })}
              options={[
                { value: 'untouched', label: '未填报' },
                { value: 'filling', label: '填报中' },
                { value: 'pending', label: '待提交' },
                { value: 'submitted', label: '已提交' },
              ]}
            />
          </Space>
          <Table
            rowKey="id"
            loading={flowLoading}
            dataSource={flows}
            columns={columns}
            size="small"
            rowSelection={{
              selectedRowKeys: flowSelected,
              onChange: (keys) => setFlowSelected(keys),
            }}
            pagination={{ pageSize: 10, size: 'small' }}
            onRow={(r) => ({
              onClick: () => handleOpenFlow(r),
              style: { cursor: 'pointer' },
            })}
          />
        </Card>
      </div>
    )
  }

  return (
    <div className="filling-page">
      {view === 'flow'
        ? renderFlowLayout()
        : selectedTemplate
          ? renderFillingView()
          : renderSelectionView()}

      <Modal
        open={newFlowModal}
        title="新增填报流程"
        width={560}
        onCancel={() => setNewFlowModal(false)}
        onOk={async () => {
          try {
            if (!newFlowForm.name || !newFlowForm.form_id) return message.warning('请填写流程名称和选择表单')
            const tpl = templates.find((t) => t.id === newFlowForm.form_id)
            const res = await apiClient.createFillingFlow({
              name: newFlowForm.name, description: newFlowForm.description,
              form_id: newFlowForm.form_id,
              form_version: newFlowForm.form_version,
              form_name: tpl?.name || '',
            })
            const fid = res.data?.id
            if (fid) {
              await refreshFlows()
              handleOpenFlow({ id: fid, ...res.data })
            }
            setNewFlowModal(false)
            setNewFlowForm({ name: '', description: '', form_id: undefined, form_version: undefined })
          } catch (e) {
            message.error('创建失败：' + e.message)
          }
        }}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: '12px 0' }}>
          <div>
            <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>
              <span style={{ color: '#ff4d4f' }}>*</span> 流程名称
            </div>
            <Input value={newFlowForm.name} placeholder="如：2025年度报表填报"
              onChange={(e) => setNewFlowForm((f) => ({
                ...f, name: e.target.value,
                // 用户首次编辑时强制覆盖
              }))} />
          </div>
          <div>
            <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>
              <span style={{ color: '#ff4d4f' }}>*</span> 填报表单
            </div>
            <Select
              style={{ width: '100%' }}
              placeholder="选择填报表单"
              value={newFlowForm.form_id}
              onChange={(v) => {
                const tpl = templates.find((t) => t.id === v)
                setNewFlowForm((f) => ({
                  ...f, form_id: v,
                  form_version: undefined,
                  name: f.name || (tpl ? `${tpl.name}-填报流程` : ''),
                }))
                // 拉该模板的版本列表
                if (v) {
                  apiClient.listTemplateVersions(v)
                    .then((res) => {
                      const list = res.data || []
                      setFormVersions(list)
                      // 默认选 latest published
                      const pub = list.find((vv) => vv.is_published)
                      if (pub) {
                        setNewFlowForm((f) => ({ ...f, form_version: pub.version }))
                      }
                    })
                    .catch(() => {})
                } else {
                  setFormVersions([])
                }
              }}
              options={templates.map((t) => ({ value: t.id, label: t.name }))}
            />
          </div>
          <div>
            <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>
              <span style={{ color: '#ff4d4f' }}>*</span> 表单版本
            </div>
            <Select
              style={{ width: '100%' }}
              placeholder="选择表单后加载版本列表"
              value={newFlowForm.form_version}
              disabled={!newFlowForm.form_id}
              onChange={(v) => setNewFlowForm((f) => ({ ...f, form_version: v }))}
              options={formVersions.map((vv) => ({
                value: vv.version,
                label: `${vv.version}${vv.is_published ? '（当前发布）' : ''}`,
              }))}
            />
            <div style={{ fontSize: 11, color: '#999', marginTop: 4 }}>创建后不可更改</div>
          </div>
          <div>
            <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>描述</div>
            <TextArea rows={2} value={newFlowForm.description} placeholder="可选"
              onChange={(e) => setNewFlowForm({ ...newFlowForm, description: e.target.value })} />
          </div>
        </div>
      </Modal>

      {/* 表单信息：模板名 / 版本 / 信息项总数 / 已填项 / 当前进度 / 最后保存时间 */}
      {(() => {
        const items = (formFields || []).filter((f) => (f.field_type || f.type || '') !== 'step' && f.code)
        const total = items.length
        const base = (typeof record?.data === 'string'
          ? (() => { try { return JSON.parse(record.data || '{}') } catch (e) { return {} } })()
          : record?.data) || {}
        const merged = { ...base, ...(formValuesRef.current || {}) }
        const filledCnt = items.filter((f) => {
          const v = merged[f.code]
          return v !== null && v !== undefined && String(v).trim() !== ''
        }).length
        const pct = total ? Math.floor((filledCnt / total) * 100) : 0
        return (
          <Modal
            open={formInfoVisible}
            title="表单信息"
            width={460}
            okText="关闭"
            onOk={() => setFormInfoVisible(false)}
            onCancel={() => setFormInfoVisible(false)}
          >
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: '12px 0' }}>
              <div>
                <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>模板名称</div>
                <Text>{record?.template_name || selectedTemplate?.name || '-'}</Text>
              </div>
              <div>
                <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>表单版本</div>
                {formVersion ? <Tag color="green">{formVersion}</Tag> : <Text>-</Text>}
              </div>
              <div>
                <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>信息项总数</div>
                <Text>{total} 项</Text>
              </div>
              <div>
                <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>已填项</div>
                <Text>{filledCnt} 项</Text>
              </div>
              <div>
                <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>当前进度</div>
                <Progress percent={pct} size="small" />
              </div>
              <div>
                <div style={{ marginBottom: 4, fontSize: 13, color: '#595959' }}>最后保存时间</div>
                <Text>{record?.updated_at ? String(record.updated_at).replace('T', ' ').split('.')[0] : '-'}</Text>
              </div>
            </div>
          </Modal>
        )
      })()}
    </div>
  )
}
