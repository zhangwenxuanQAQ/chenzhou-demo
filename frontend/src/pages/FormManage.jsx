import React, { useState, useEffect, useMemo, useCallback, useRef } from 'react'
import {
  Tabs, Table, Button, Space, Tag, Modal, Form, Input,
  message, Popconfirm, Card, Row, Col,
  Tooltip, Select, Spin, Typography, Drawer, Upload, Checkbox
} from 'antd'
import CodeMirror from '@uiw/react-codemirror'
import { html } from '@codemirror/lang-html'
import {
  PlusOutlined, ReloadOutlined, DeleteOutlined,
  EditOutlined, FileTextOutlined, TableOutlined,
  ArrowLeftOutlined, EyeOutlined, SendOutlined,
  RobotOutlined, ThunderboltOutlined, SaveOutlined,
  LoadingOutlined, FileOutlined, CloudUploadOutlined,
  CheckCircleOutlined, FileTextOutlined as IconFileText,
  CloseCircleFilled
} from '@ant-design/icons'
import apiClient from '../services/api'
import SearchBar from '../components/SearchBar'
import { VALIDATION_RULES, ruleLabelOf } from '../data/validationRules'
import { normalizeOptions } from '../data/formOptions'

const { Text } = Typography
const { TextArea } = Input

// 联动规则可使用的登录用户信息字段（触发项以 USER. 开头）
const USER_INFO_RULE_FIELDS = [
  { code: 'USER.companyTypeKey', label: '企业类型标识' },
  { code: 'USER.companyType', label: '企业类型' },
  { code: 'USER.operatingStatus', label: '经营状态' },
  { code: 'USER.holdingType', label: '控股情况' },
  { code: 'USER.empNum', label: '从业人数' },
  { code: 'USER.unified_credit_code', label: '统一社会信用代码' },
  { code: 'USER.business_address', label: '企业通讯地址' },
  { code: 'USER.display_name', label: '企业名称' },
  { code: 'USER.legal_person', label: '法定代表人' },
  { code: 'USER.registered_capital', label: '注册资本' },
  { code: 'USER.phone', label: '联系电话' },
  { code: 'USER.extraFlags', label: '附加事项标识' },
]

// ── Constants ──────────────────────────────────────────────────────────────
const ITEM_CATEGORIES = [
  { label: '基本信息', value: 'basic' },
  { label: '财务状况', value: 'finance' },
  { label: '社保信息', value: 'social_security' },
  { label: '税务信息', value: 'tax' },
  { label: '资产信息', value: 'asset' },
  { label: '其他信息', value: 'other' },
]

const ITEM_TYPES = [
  { label: '文本', value: 'text' },
  { label: '数字', value: 'number' },
  { label: '金额', value: 'amount' },
  { label: '日期', value: 'date' },
  { label: '下拉选择', value: 'select' },
  { label: '复选框', value: 'checkbox' },
  { label: '是/否', value: 'boolean' },
  { label: '步骤', value: 'step' },
]

// 信息项级「是否公示」：公示 / 不公示 / 自行选择（默认公示）
const PUBLICITY_OPTIONS = [
  { label: '公示', value: '公示' },
  { label: '不公示', value: '不公示' },
  { label: '自行选择', value: '自行选择' },
]
const PUBLICITY_DEFAULT = '公示'

const CAT_LABEL = Object.fromEntries(ITEM_CATEGORIES.map(c => [c.value, c.label]))
const TYPE_LABEL = Object.fromEntries(ITEM_TYPES.map(t => [t.value, t.label]))

// ── Build grouped options for model/agent selector ─────────────────────────
function buildAiOptions(models = [], agents = []) {
  const modelOpts = models.map(m => ({ label: m.name, value: `model_${m.id}` }))
  const agentOpts = agents.map(a => ({ label: a.name || a.agent_name, value: `agent_${a.name || a.agent_name}` }))
  const opts = []
  if (modelOpts.length) opts.push({ label: '模型', options: modelOpts })
  if (agentOpts.length) opts.push({ label: '智能体', options: agentOpts })
  return opts
}

// ── Resizable Split Pane ───────────────────────────────────────────────────
function ResizableSplit({ children: [left, right], initialLeftPercent = 55 }) {
  const containerRef = useRef(null)
  const [leftPercent, setLeftPercent] = useState(initialLeftPercent)
  const draggingRef = useRef(false)

  const onHandleMouseDown = useCallback((e) => {
    e.preventDefault()
    draggingRef.current = true
    const container = containerRef.current
    if (!container) return

    const onMove = (me) => {
      if (!draggingRef.current || !container) return
      const rect = container.getBoundingClientRect()
      const x = me.clientX - rect.left
      const pct = Math.max(25, Math.min(75, (x / rect.width) * 100))
      setLeftPercent(pct)
    }
    const onUp = () => {
      draggingRef.current = false
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
    }
    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'
  }, [])

  return (
    <div ref={containerRef}
      style={{ display: 'flex', height: '100%', minHeight: 520, flex: 1 }}>
      <div style={{ width: `${leftPercent}%`, overflow: 'auto', padding: '0 6px 0 0' }}>
        {left}
      </div>
      <div
        onMouseDown={onHandleMouseDown}
        style={{
          width: 5, background: '#f0f0f0', borderRadius: 3,
          cursor: 'col-resize', flexShrink: 0, transition: 'background 0.15s',
          display: 'flex', alignItems: 'center', justifyContent: 'center'
        }}
        onMouseEnter={e => e.target.style.background = '#1677ff'}
        onMouseLeave={e => { if (!draggingRef.current) e.target.style.background = '#f0f0f0' }}
      >
        <div style={{ width: 2, height: 30, background: '#bbb', borderRadius: 1 }} />
      </div>
      <div style={{ width: `${100 - leftPercent}%`, overflow: 'auto', padding: '0 0 0 6px' }}>
        {right}
      </div>
    </div>
  )
}

// ── AI Recognize Drawer ────────────────────────────────────────────────────
function AiRecognizeDrawer({
  open, onClose,
  title, placeholder,
  onResult,          // 兼容保留，layout 变体使用
  onLayoutEdit,      // layout 变体流式：(instruction, files, target) => void
  currentHtml = '',  // layout 变体：当前表单 HTML（供智能编辑）
  models = [], agents = [],
  defaultTarget = null,
  existingCodes = [], // codes already in DB, to highlight/skip
  onSaveResult,       // (selectedItems) => void
  variant = 'items',  // 'items' => 流式识别信息项; 'layout' => 非流式生成布局
}) {
  const [messages, setMessages] = useState([
    { role: 'assistant', content: '请输入需求描述或上传文件，AI 将自动识别信息项。' }
  ])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [aiTarget, setAiTarget] = useState(defaultTarget || null)
  const [selectedCodes, setSelectedCodes] = useState(new Set())
  const [aiItems, setAiItems] = useState([])  // items from AI
  const [fileList, setFileList] = useState([]) // antd Upload fileList, keep originFileObj
  const containerRef = useRef(null)

  useEffect(() => {
    if (open) {
      // reset on open
      setMessages([{ role: 'assistant', content: title ||
        '请输入需求描述或上传文件，AI 将自动识别。支持上传多个文件（txt/md/csv/pdf/docx）。' }])
      setInput('')
      setAiItems([])
      setSelectedCodes(new Set())
      setFileList([])
    }
  }, [open])

  useEffect(() => {
    const c = containerRef.current
    if (c) c.scrollTop = c.scrollHeight
  }, [messages, sending])

  // handleSend — multipart + SSE 流式
  const handleSend = useCallback(async () => {
    const text = input.trim()
    if ((!text && fileList.length === 0) || sending) return
    const target = aiTarget
    if (!target) {
      message.warning('请选择模型或智能体')
      return
    }

    const fileNames = fileList.map(f => f.name).filter(Boolean)
    setMessages(prev => [...prev,
      { role: 'user', content: text, files: fileNames },
      { role: 'assistant', content: '', streaming: true }
    ])

    setInput('')
    const qcFiles = fileList.map(f => f.originFileObj || f).filter(Boolean)
    setFileList([])

    const fd = new FormData()
    fd.append('question', text)
    if (target.type === 'model') fd.append('model_id', String(target.id))
    if (target.type === 'agent') fd.append('agent_name', target.name)
    for (const f of qcFiles) fd.append('files', f, f.name)

    // 增量追加文本
    const append = (token, tag = '') => {
      if (!token) return
      setMessages(prev => {
        const i = prev.length - 1
        const last = prev[i]
        if (last?.role !== 'assistant') return prev
        const next = [...prev]
        next[i] = { ...last, content: (last.content || '') + tag + token }
        return next
      })
    }

    // 标记末条 assistant 流结束
    setSending(true)
    try {
      if (variant === 'layout') {
        // 布局编辑：SSE 流式，模型返回编辑指令，后端应用后回传新 HTML
        if (!currentHtml) {
          append('\n\n请先用「根据信息项生成」生成布局，再进行智能编辑。')
          setMessages(prev => {
            const i = prev.length - 1
            const next = [...prev]
            next[i] = { ...next[i], streaming: false }
            return next
          })
        } else {
          const fileContent = qcFiles.map(f => `[文件 ${f.name}]`).join('\n')
          const body = {
            html: currentHtml,
            instruction: fileContent ? `${text}\n\n附件：${fileContent}` : text,
          }
          if (target.type === 'model') body.model_id = target.id
          else body.agent_name = target.name
          await apiClient.aiEditLayoutStream(body, {
            onDelta: (token) => append(token),
            onReason: (token) => append(token, '\n*'),
            onEvent: (ev) => {
              if (ev.edits !== undefined && ev.html) {
                onLayoutEdit?.(ev.html)
                const applied = ev.applied != null ? ev.applied : 0
                const total = ev.total != null ? ev.total : 0
                const note = ev.note ? `\n${ev.note}` : ''
                append(`\n\n✅ 已应用 ${applied}/${total} 处修改，布局已实时更新。${note}`)
              } else if (ev.message) {
                const raw = ev.raw ? `\n\n<details open><summary>模型原始响应（含细节）</summary><pre style="font-size:12px;max-height:240px;overflow:auto;background:#f5f5f5;padding:8px;border-radius:4px;margin:6px 0 0">${ev.raw}</pre></details>` : ''
                append(`\n\n⚠️ ${ev.message}${raw}`)
              }
              setMessages(prev => {
                const i = prev.length - 1
                const next = [...prev]
                next[i] = { ...next[i], streaming: false }
                return next
              })
            },
            onError: (err) => {
              append(`\n\n❌ 编辑异常：${err.message || err}`)
              setMessages(prev => {
                const i = prev.length - 1
                const next = [...prev]
                next[i] = { ...next[i], streaming: false }
                return next
              })
            },
            onDone: () => {
              setMessages(prev => {
                const i = prev.length - 1
                const next = [...prev]
                next[i] = { ...next[i], streaming: false }
                return next
              })
            },
          })
        }
      } else {
        await apiClient.aiRecognizeItemsStream(fd, {
          onDelta: (token) => append(token),
          onReason: (token) => append(token, '\n*'),
          onItems: (items) => {
            const list = items || []
            setAiItems(list)
            setSelectedCodes(new Set(list.map(i => i.code)))
            append(list.length
              ? `\n\n✅ 识别完成，请勾选保存。`
              : `\n\n⚠️ 未识别到有效信息项，请调整描述或更换模型。`)
            setMessages(prev => {
              const i = prev.length - 1
              const next = [...prev]
              next[i] = { ...next[i], streaming: false }
              return next
            })
          },
          onError: (err) => {
            append(`\n\n❌ 识别异常：${err.message || err}`)
            setMessages(prev => {
              const i = prev.length - 1
              const next = [...prev]
              next[i] = { ...next[i], streaming: false }
              return next
            })
          },
          onDone: () => {
            setMessages(prev => {
              const i = prev.length - 1
              const next = [...prev]
              next[i] = { ...next[i], streaming: false }
              return next
            })
          },
        })
      }
    } catch (e) {
      append(`\n\n❌ 请求失败：${e.message || e}`)
      setMessages(prev => {
        const i = prev.length - 1
        const next = [...prev]
        next[i] = { ...next[i], streaming: false }
        return next
      })
    } finally {
      setSending(false)
      const c = containerRef.current
      if (c) c.scrollTop = c.scrollHeight
    }
  }, [input, fileList, sending, aiTarget, variant, currentHtml])

  const toggleItem = (code) => {
    setSelectedCodes(prev => {
      const next = new Set(prev)
      next.has(code) ? next.delete(code) : next.add(code)
      return next
    })
  }

  const handleSave = async () => {
    const toSave = aiItems.filter(i => selectedCodes.has(i.code))
    if (toSave.length === 0) {
      message.warning('未选择任何信息项')
      return
    }
    await onSaveResult(toSave)
    message.success(`已保存 ${toSave.length} 个信息项`)
    setAiItems([])
    setSelectedCodes(new Set())
    onClose()
  }

  // Build AI target value from models/agents
  const aiTargetOptions = useMemo(() => {
    const modelOpts = models.map(m => ({ label: `模型：${m.name}`, value: `model_${m.id}` }))
    const agentOpts = agents.map(a => ({ label: `智能体：${a.name || a.agent_name}`, value: `agent_${a.name || a.agent_name}` }))
    return {
      label: '模型/智能体',
      options: [...modelOpts, ...agentOpts],
    }
  }, [models, agents])

  const [targetValue, setTargetValue] = useState(null)

  const handleTargetChange = (v) => {
    setTargetValue(v)
    if (v?.startsWith('model_')) setAiTarget({ type: 'model', id: parseInt(v.slice(6)) })
    else if (v?.startsWith('agent_')) setAiTarget({ type: 'agent', name: v.slice(6) })
    else setAiTarget(null)
  }

  // 默认选中第一个文本模型（仅在未显式指定 defaultTarget 时）
  useEffect(() => {
    if (open && !defaultTarget) {
      if (models.length > 0) {
        setTargetValue(`model_${models[0].id}`)
        setAiTarget({ type: 'model', id: models[0].id })
      }
    } else if (defaultTarget) {
      setTargetValue(
        defaultTarget.type === 'model'
          ? `model_${defaultTarget.id}`
          : `agent_${defaultTarget.name}`
      )
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, models.length, defaultTarget])

  return (
    <Drawer
      title={
        <Space>
          <RobotOutlined style={{ color: '#1677ff' }} />
          {title || 'AI 智能识别'}
        </Space>
      }
      open={open}
      onClose={onClose}
      width={640}
      getContainer={false}
      rootStyle={{ position: 'absolute' }}
      styles={{ body: { padding: 0, display: 'flex', flexDirection: 'column' } }}
    >
      <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
        {/* Target selector */}
        <div style={{
          padding: '10px 16px', borderBottom: '1px solid #f0f0f0',
          display: 'flex', alignItems: 'center', gap: 8
        }}>
          <span style={{ fontSize: 13, color: '#666', fontWeight: 500 }}>使用</span>
          <Select
            size="small"
            style={{ flex: 1, minWidth: 200 }}
            value={targetValue}
            onChange={handleTargetChange}
            placeholder="选择模型或智能体"
            options={[aiTargetOptions]}
          />
        </div>

        {/* Messages */}
        <div
          ref={containerRef}
          style={{ flex: 1, overflowY: 'auto', padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: 10 }}
        >
          {messages.map((m, i) => (
            <div key={i} style={{
              alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
              maxWidth: '85%', display: 'flex', flexDirection: 'column', alignItems: m.role === 'user' ? 'flex-end' : 'flex-start',
            }}>
              {/* 文件附件区（与文字分离） */}
              {m.role === 'user' && Array.isArray(m.files) && m.files.length > 0 && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginBottom: 4, justifyContent: 'flex-end' }}>
                  {m.files.map((f, j) => (
                    <span key={j} style={{
                      fontSize: 11, background: '#fff', border: '1px solid #d6e4ff',
                      borderRadius: 4, padding: '2px 6px', color: '#1677ff',
                      display: 'inline-flex', alignItems: 'center', gap: 3
                    }}>
                      <FileOutlined style={{ fontSize: 10 }} /> {f}
                    </span>
                  ))}
                </div>
              )}
              {/* 文字内容区 */}
              {m.role === 'user' && m.content ? (
                <div style={{
                  padding: '8px 12px', borderRadius: 10,
                  background: '#e6f4ff',
                  fontSize: 13, whiteSpace: 'pre-wrap', wordBreak: 'break-word',
                }}>
                  {m.content}
                </div>
              ) : null}
              {m.role === 'assistant' && (
                <div style={{
                  padding: '8px 12px', borderRadius: 10,
                  background: '#f5f5f5',
                  fontSize: 13, whiteSpace: 'pre-wrap', wordBreak: 'break-word',
                }}>
                  {m.loading
                    ? <span style={{ color: '#999' }}><LoadingOutlined /> 正在识别…</span>
                    : (m.streaming
                        ? <span>{m.content}<span style={{ opacity: 0.4 }}> ▍</span></span>
                        : m.content)}
                </div>
              )}
            </div>
          ))}

          {/* AI Items result checklist */}
          {aiItems.length > 0 && (
            <div style={{
              border: '1px solid #d6e4ff',
              borderRadius: 8,
              background: '#f0f7ff',
              padding: '12px',
              marginTop: 8
            }}>
              <div style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                marginBottom: 10
              }}>
                <Text strong style={{ fontSize: 13 }}>
                  <CheckCircleOutlined style={{ color: '#1677ff', marginRight: 6 }} />
                  识别结果（{aiItems.length} 项，已选 {selectedCodes.size} 项）
                </Text>
                <Space size={4}>
                  <Button
                    size="small"
                    onClick={() => setSelectedCodes(new Set(aiItems.map(i => i.code)))}>全选</Button>
                  <Button
                    size="small"
                    onClick={() => setSelectedCodes(new Set())}>清空</Button>
                  <Button
                    size="small"
                    type="primary"
                    icon={<SaveOutlined />}
                    onClick={handleSave}
                    disabled={selectedCodes.size === 0}>
                    保存所选
                  </Button>
                </Space>
              </div>
              <div style={{ maxHeight: 280, overflowY: 'auto' }}>
                {aiItems.map(item => {
                  const alreadyExists = existingCodes.includes(item.code)
                  return (
                    <div key={item.code}
                      style={{
                        padding: '6px 0',
                        borderBottom: '1px solid #e6f0ff',
                        display: 'flex',
                        alignItems: 'center',
                        gap: 8
                      }}>
                      <Checkbox
                        checked={selectedCodes.has(item.code)}
                        disabled={alreadyExists}
                        onChange={() => toggleItem(item.code)}
                      />
                      <code style={{ fontSize: 11, minWidth: 140, flexShrink: 0 }}>{item.code}</code>
                      <span style={{ fontSize: 13, fontWeight: 500, flex: 1 }}>{item.name}</span>
                      <Tag style={{ fontSize: 11 }}>{TYPE_LABEL[item.field_type] || item.field_type}</Tag>
                      <Tag color="blue" style={{ fontSize: 11 }}>{CAT_LABEL[item.category] || item.category}</Tag>
                      {item.required
                        ? <Tag color="red" style={{ fontSize: 11 }}>必填</Tag>
                        : null}
                      {alreadyExists && <Tag color="default" style={{ fontSize: 11 }}>已存在</Tag>}
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </div>

        {/* Input box (with upload + send inside) */}
        <div style={{ padding: '10px 16px' }}>
          <div style={{
            border: '1px solid #d9d9d9', borderRadius: 8, background: '#fff',
            transition: 'border-color 0.2s',
          }}
            onMouseEnter={e => e.currentTarget.style.borderColor = '#1677ff'}
            onMouseLeave={e => e.currentTarget.style.borderColor = '#d9d9d9'}>
            <TextArea
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSend()}
              placeholder={placeholder || '输入需求描述，支持 Enter 发送 / Shift+Enter 换行 / 点击左侧上传文件'}
              disabled={sending}
              autoSize={{ minRows: 2, maxRows: 5 }}
              variant="borderless"
              style={{ padding: '10px 12px 4px', resize: 'none', background: 'transparent' }}
            />
            {/* 已上传文件名（可删除） */}
            {fileList.length > 0 && (
              <div style={{ padding: '0 12px 4px', display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {fileList.map((f, i) => (
                  <span key={f.uid || i} style={{
                    fontSize: 11, background: '#f0f0f0', borderRadius: 4,
                    padding: '2px 6px', color: '#555',
                    display: 'inline-flex', alignItems: 'center', gap: 4,
                  }}>
                    <FileOutlined style={{ fontSize: 10 }} />
                    {f.name}
                    <CloseCircleFilled
                      style={{ fontSize: 11, color: '#999', cursor: 'pointer' }}
                      onClick={() => setFileList(prev => prev.filter(x => (x.uid ?? -1) !== (f.uid ?? -1)))}
                    />
                  </span>
                ))}
              </div>
            )}
            {/* 底部：上传按钮 + 发送按钮 */}
            <div style={{
              display: 'flex', alignItems: 'center', justifyContent: 'space-between',
              padding: '4px 8px 8px'
            }}>
              <Upload
                multiple
                beforeUpload={() => false}
                onChange={({ fileList: fl }) => {
                  // 只保留有真实文件的，最多 10 个
                  const kept = fl.filter(f => f.originFileObj || typeof f === 'object')
                  setFileList(kept.slice(-10).map(f => ({
                    uid: f.uid,
                    name: f.name,
                    size: f.size,
                    originFileObj: f.originFileObj || f,
                  })))
                }}
                onRemove={(f) => {
                  setFileList(prev => prev.filter(x => x.uid !== f.uid))
                }}
                showUploadList={false}
                accept="*"
              >
                <Button size="small" type="text" icon={<CloudUploadOutlined />}
                  style={{ color: '#555' }} disabled={sending}>
                  上传文件
                </Button>
              </Upload>
              <Button
                type="primary"
                size="small"
                icon={sending ? <LoadingOutlined /> : <SendOutlined />}
                loading={sending}
                onClick={handleSend}
                disabled={sending}
              >
                发送
              </Button>
            </div>
          </div>
        </div>
      </div>
    </Drawer>
  )
}

// ── Preview Modal ──────────────────────────────────────────────────────────
function PreviewModal({ open, onClose, html, title }) {
  return (
    <Modal
      title={title || '预览表单'}
      open={open}
      onCancel={onClose}
      footer={null}
      width="68%"
      centered
      getContainer={false}
      rootStyle={{ position: 'absolute' }}
    >
      <iframe
        title="form-preview"
        srcDoc={html || '<p style="text-align:center;color:#999;padding:40px">暂无布局内容</p>'}
        style={{ width: '100%', height: '68vh', border: 'none', borderRadius: 4 }}
      />
    </Modal>
  )
}

// ===========================================================================
// Main Component
// ===========================================================================
export default function FormManage() {
  const [currentTmpl, setCurrentTmpl] = useState(null)

  // ── Items ─────────────────────────────────────────────────────────────────
  const [items, setItems] = useState([])
  const [itemsLoading, setItemsLoading] = useState(true)
  const [itemFilter, setItemFilter] = useState()
  const [itemModal, setItemModal] = useState(false)
  const [editingItem, setEditingItem] = useState(null)
  const [itemForm] = Form.useForm()
  const [optionsRows, setOptionsRows] = useState([]) // key-value option rows

  // add option row
  const addOptionRow = () => setOptionsRows(prev => [...prev, { label: '', value: '' }])

  // update one option row
  const updateOptionRow = (idx, key, val) => setOptionsRows(prev => prev.map((r, i) => i === idx ? { ...r, [key]: val } : r))

  // delete one option row
  const removeOptionRow = (idx) => setOptionsRows(prev => prev.filter((_, i) => i !== idx))
  // 信息项列表搜索：当前分类 / 关键词，供刷新、增删改后复用
  const itemFilterRef = useRef('')
  const itemKeywordRef = useRef('')
  const lastItemSearchRef = useRef({ kw: '', at: 0 })

  // ── Templates ─────────────────────────────────────────────────────────────
  const [templates, setTemplates] = useState([])
  const [tmplLoading, setTmplLoading] = useState(true)
  const [tmplModal, setTmplModal] = useState(false)
  const [editingTmpl, setEditingTmpl] = useState(null)
  const [tmplForm] = Form.useForm()
  // 当前已生效的搜索词：刷新 / 增删改后复用，保证列表与搜索条件一致
  const tmplKeywordRef = useRef('')
  // 搜索栏失焦与点击按钮会连续提交，短时间内的相同关键词只请求一次
  const lastTmplSearchRef = useRef({ kw: null, at: 0 })

  // ── Detail: versions / layout ─────────────────────────────────────────────
  const [versions, setVersions] = useState([])
  const [versionsLoading, setVersionsLoading] = useState(false)
  const [activeVersionId, setActiveVersionId] = useState(null)
  const [linkageRows, setLinkageRows] = useState([])
  const [detailTab, setDetailTab] = useState('items')
  const [layoutHtml, setLayoutHtml] = useState('')
  const [htmlCode, setHtmlCode] = useState('')
  const [previewOpen, setPreviewOpen] = useState(false)
  const [ruleDrawerOpen, setRuleDrawerOpen] = useState(false)
  const [selectedItems, setSelectedItems] = useState([])
  const [publishOpen, setPublishOpen] = useState(false)
  const [publishVersion, setPublishVersion] = useState('')

  // ── AI state ──────────────────────────────────────────────────────────────
  const [models, setModels] = useState([])
  const [agents, setAgents] = useState([])
  const [aiItemsDrawerOpen, setAiItemsDrawerOpen] = useState(false)
  const [aiLayoutDrawerOpen, setAiLayoutDrawerOpen] = useState(false)

  // ── Load models and agents ────────────────────────────────────────────────
  useEffect(() => {
    apiClient.getModels().then(res => {
      setModels((res.data || []).filter(m => ['text', 'chat'].includes(m.model_type)))
    }).catch(() => {})
    apiClient.getAgents().then(res => {
      setAgents(res.data || [])
    }).catch(() => {})
  }, [])

  // ── Load data ─────────────────────────────────────────────────────────────
  // 搜索走服务端接口：keyword 显式传入；不传时复用当前已生效的搜索词
  const loadTemplates = useCallback(async (keyword) => {
    const kw = keyword === undefined ? tmplKeywordRef.current : String(keyword || '')
    tmplKeywordRef.current = kw
    setTmplLoading(true)
    try {
      const res = await apiClient.getTemplates({ keyword: kw })
      setTemplates(res.data || [])
    } catch (e) {
      console.error(e)
      message.error('表单列表加载失败')
    }
    finally { setTmplLoading(false) }
  }, [])

  // 信息项查询走服务端：category / keyword 显式传入；不传时复用当前条件
  const loadItems = useCallback(async (category, keyword) => {
    const cat = category === undefined ? itemFilterRef.current : String(category || '')
    const kw = keyword === undefined ? itemKeywordRef.current : String(keyword || '')
    itemFilterRef.current = cat
    itemKeywordRef.current = kw
    setItemsLoading(true)
    try {
      const tid = currentTmpl ? currentTmpl.id : null
      const res = await apiClient.getFormItems({
        category: cat || undefined,
        template_id: tid,
        keyword: kw,
      })
      setItems(res.data || [])
    } catch (e) {
      console.error(e)
      message.error('信息项列表加载失败')
    }
    finally { setItemsLoading(false) }
  }, [currentTmpl])

  const loadVersions = useCallback(async (templateId) => {
    setVersionsLoading(true)
    try {
      const vRes = await apiClient.getVersion(templateId)
      let vList = vRes.data || []
      // 若该模板还没有任何版本，自动创建一条草稿版本（v1.0）
      if (!vList.length) {
        try {
          const cRes = await apiClient.createTemplateVersion(templateId, {
            version: 'v1.0',
            fields: [],
            layout: {},
            linkage: [],
          })
          vList = cRes.data || []
        } catch (e) {
          console.warn('auto create version failed', e)
        }
      }
      setVersions(vList)
      const draft = vList.find(v => !v.is_published)
      const active = draft || vList[0] || null
      setActiveVersionId(active ? active.id : null)
      if (active) {
        let layoutObj = {}
        try {
          layoutObj = typeof active.layout === 'string'
            ? (JSON.parse(active.layout) || {}) : (active.layout || {})
        } catch { layoutObj = { html: active.layout } }
        const html = layoutObj.html || ''
        setLayoutHtml(html)
        setHtmlCode(html)
      } else {
        setLayoutHtml('')
        setHtmlCode('')
      }
      let l = []
      try {
        l = typeof active?.linkage === 'string'
          ? JSON.parse(active.linkage || '[]') : (active?.linkage || [])
      } catch { l = [] }
      setLinkageRows(Array.isArray(l) ? l : [])
    } catch (e) { console.error(e) }
    finally { setVersionsLoading(false) }
  }, [])

  useEffect(() => { loadTemplates() }, [loadTemplates])
  useEffect(() => { loadItems() }, [loadItems])

  // ── Helpers ───────────────────────────────────────────────────────────────
  // 主页搜索：点击「搜索」/回车/失焦时请求 /forms/templates?keyword=...，
  // 列表直接展示服务端返回的结果，不再做前端本地过滤。
  const handleTmplSearch = (values) => {
    const kw = String((values || {}).name || '')
    const now = Date.now()
    const last = lastTmplSearchRef.current
    if (last.kw === kw && now - last.at < 400) return
    lastTmplSearchRef.current = { kw, at: now }
    loadTemplates(kw)
  }

  const handleTmplReset = () => {
    lastTmplSearchRef.current = { kw: null, at: 0 }
    loadTemplates('')
  }

  // 信息项搜索：请求 /forms/items?keyword=...，列表直接展示服务端结果。
  // 「按名称 + 按编码」两个词用空格拼接，服务端按 AND 匹配。
  const handleItemSearch = (values) => {
    const s = values || {}
    const kw = [s.name, s.code].filter(Boolean).map(String).join(' ')
    const now = Date.now()
    const last = lastItemSearchRef.current
    if (last.kw === kw && now - last.at < 400) return
    lastItemSearchRef.current = { kw, at: now }
    loadItems(itemFilterRef.current, kw)
  }

  const handleItemReset = () => {
    lastItemSearchRef.current = { kw: '', at: 0 }
    loadItems(itemFilterRef.current, '')
  }

  const activeVersion = versions.find(v => v.id === activeVersionId) || null

  // 比较当前编辑器 HTML 与已保存版本的 HTML，判断是否有未保存的变更
  const isLayoutDirty = useMemo(() => {
    if (!activeVersion) return false
    try {
      const layoutObj = typeof activeVersion.layout === 'string'
        ? (JSON.parse(activeVersion.layout || '{}') || {}) : (activeVersion.layout || {})
      const saved = layoutObj.html || ''
      return saved !== (htmlCode || '')
    } catch (e) { return false }
  }, [activeVersion, htmlCode])

  // 有未保存的布局修改时，切换 tab 或离开页面弹一次确认
  useEffect(() => {
    if (!isLayoutDirty) return
    let warned = false
    const warn = (e) => {
      if (warned) return
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [isLayoutDirty])
  const existingCodes = useMemo(() => items.map(i => i.code), [items])

  // ── items 树形数据：父项 = 步骤(step) 或 有 parent_id 的项；其余为顶层 ──
  const stepItems = useMemo(() => (items || []).filter(i => i.field_type === 'step'), [items])
  const itemsTree = useMemo(() => {
    const map = new Map((items || []).map(i => [i.id, { ...i, children: [] }]))
    const roots = []
    ;(items || []).forEach(it => {
      const node = map.get(it.id)
      const parent = it.parent_id ? map.get(it.parent_id) : null
      if (parent && parent !== node) parent.children.push(node)
      else roots.push(node)
    })
    const strip = (arr) => arr.map(({ children, ...rest }) =>
      children.length ? { ...rest, children: strip(children) } : rest)
    return strip(roots)
  }, [items])

  // 智能生成：把 AI 应用编辑后的新 HTML 写回，并持久化到当前版本
  const handleAiLayout = useCallback(async (newHtml) => {
    if (!currentTmpl || !newHtml) return
    setHtmlCode(newHtml)
    setLayoutHtml(newHtml)
    if (activeVersion) {
      try {
        const layoutObj = typeof activeVersion.layout === 'string'
          ? JSON.parse(activeVersion.layout || '{}') : (activeVersion.layout || {})
        layoutObj.html = newHtml
        await apiClient.createTemplateVersion(currentTmpl.id, {
          version: activeVersion.version,
          fields: activeVersion.fields || [],
          layout: layoutObj,
          linkage: activeVersion.linkage || [],
        })
      } catch (e) {
        message.error(e?.response?.data?.detail || 'AI 布局保存失败：' + (e.message || e))
      }
    }
  }, [currentTmpl, activeVersion])

  // 根据信息项生成：默认规则 — 顺序一项一行，连续 step 合并为步骤条，子项挂在父项下
  const handleGenerateLayoutFromItems = useCallback(async () => {
    const list = (items || []).filter(i => i.field_type !== 'step' || i.id)
    const topLevel = (items || []).filter(i => !i.parent_id || i.field_type === 'step')
    if (!topLevel.length) {
      message.warning('请先添加信息项')
      return
    }
    // 给后端带完整的信息项列表（含层级），让它能感知父子关系
    const fullItems = (items || []).filter(i => i.id)
    if (!fullItems.length) {
      message.warning('请先添加信息项')
      return
    }
    try {
      // 给后端带完整的信息项列表 + 联动规则 + 模板标题
      const curLayout = activeVersion && activeVersion.layout
      const versionLink = activeVersion && !!activeVersion.linkage
        ? (typeof activeVersion.linkage === 'string'
          ? JSON.parse(activeVersion.linkage || '[]') : activeVersion.linkage)
        : (curLayout && curLayout.linkage || [])
      const currentLinkage = (linkageRows && linkageRows.length) ? linkageRows : (versionLink || [])
      const res = await apiClient.generateLayoutFromItems(fullItems, {
        title: currentTmpl?.name || '企业年度数据填报',
        linkage: currentLinkage,
      })
      const html = res?.data?.html || ''
      if (html) {
        setHtmlCode(html)
        setLayoutHtml(html)
        // 同步把 linkage 持久化到当前版本的 layout，避免后续被清空
        if (currentTmpl && activeVersion && currentLinkage.length) {
          apiClient.createTemplateVersion(currentTmpl.id, {
            version: activeVersion.version,
            fields: activeVersion.fields || [],
            layout: { ...(typeof curLayout === 'string' ? JSON.parse(curLayout || '{}') : (curLayout || {})),
                       html, linkage: currentLinkage },
            linkage: currentLinkage,
          }).catch(() => {})
        }
        message.success('已根据信息项生成布局（含规则联动）')
      } else {
        message.warning(res?.message || '未生成有效布局')
      }
    } catch (e) {
      message.error('生成失败：' + (e?.response?.data?.detail || e.message || e))
    }
  }, [items, activeVersion, currentTmpl, linkageRows])

  const saveAiItems = useCallback(async (toSave) => {
    // 1) 先确定已有步骤 code→id 映射（避免重复创建）
    const stepIdByCode = {}
    const steps = toSave.filter(i => i.field_type === 'step')
    const children = toSave.filter(i => i.field_type !== 'step')
    const prepared = []
    for (const item of steps) {
      if (existingCodes.includes(item.code)) {
        const exist = (items || []).find(x => x.code === item.code)
        if (exist) stepIdByCode[item.code] = exist.id
        continue
      }
      prepared.push({
        code: item.code,
        name: item.name,
        field_type: 'step',
        required: 0,
        placeholder: '',
        description: item.description || '',
        category: item.category || 'other',
        options: [],
      })
    }
    // 2) 构造普通子信息项；尚未落库的 step 暂时没有 id，
    //    需用后端批量接口创建后回填 parent_id。先记录 step_parent 的 code → 待替换。
    for (const item of children) {
      if (existingCodes.includes(item.code)) continue
      const stepCode = item.step_parent
      prepared.push({
        code: item.code,
        name: item.name,
        field_type: item.field_type || 'text',
        required: item.required || 0,
        placeholder: item.placeholder || '',
        description: item.description || '',
        verification: item.verification || '',
        category: item.category || 'other',
        options: item.options || [],
        default_value: item.default_value || '',
        step_parent_code: stepCode || null,
      })
    }
    if (!prepared.length) {
      loadItems(itemFilter)
      return
    }
    // 3) 一次批量保存（步骤先、子项后，后端按 parent_id 直接写库）
    const res = await apiClient.createFormItemsBatch(prepared, currentTmpl?.id)
    const created = res?.data || []
    // 后端返回顺序与 prepared 一致，按顺序建立 step_code → 新 id
    let idx = 0
    for (const item of steps) {
      const skip = existingCodes.includes(item.code)
      if (skip) { idx += 0; continue }
      const c = created[idx]; idx += 1
      if (c?.id) stepIdByCode[item.code] = c.id
    }
    // 4) 对引用了刚刚创建步骤的子项，按 step_parent_code 批量更新 parent_id
    const updates = []
    for (const p of prepared) {
      if (p.step_parent_code && p.parent_id == null) {
        const newParentId = stepIdByCode[p.step_parent_code]
        if (newParentId) {
          // 找到该子项在新 created 里的 id
          const c = created.find(x => x.code === p.code && x.field_type !== 'step')
          if (c?.id) updates.push([c.id, newParentId])
        }
      }
    }
    await Promise.all(updates.map(([id, pid]) =>
      apiClient.updateFormItem(id, { parent_id: pid })
        .then(r => { if (r?.code !== 0) console.warn('update parent_id failed', r) })
        .catch(() => {})))
    loadItems(itemFilter)
  }, [existingCodes, loadItems, itemFilter, items, currentTmpl])

  // ── Items operations ──────────────────────────────────────────────────────
  const openItemCreate = () => {
    setEditingItem(null); itemForm.resetFields(); setOptionsRows([])
    itemForm.setFieldsValue({ publicity: PUBLICITY_DEFAULT })
    setItemModal(true)
  }
  const openItemEdit = (r) => {
    setEditingItem(r)
    const formVal = { ...r, publicity: r.publicity || PUBLICITY_DEFAULT }
    delete formVal.options
    // 编辑 step 时，回填当前已挂在它下面的子信息项（按 parent_id 关联）
    if (r.field_type === 'step') {
      formVal.step_children = (items || [])
        .filter(i => i.parent_id === r.id)
        .map(i => i.id)
    } else {
      delete formVal.step_children
    }
    itemForm.setFieldsValue(formVal)
    // set optionsRows from array（兼容 {label,value} 与历史字符串 "1 是"）
    setOptionsRows(Array.isArray(r.options) && r.options.length
      ? normalizeOptions(r.options).map(o => ({ label: o.label, value: o.value }))
      : [])
    setItemModal(true)
  }

  const handleItemSubmit = async () => {
    try {
      const values = await itemForm.validateFields()
      // Build options array from optionsRows
      values.options = optionsRows
        .filter(r => r.label.trim() || r.value.trim())
        .map(r => ({ label: r.label.trim(), value: r.value.trim() }))
      // 保存 step_children 用于后续同步，再删除非持久化字段
      const stepChildren = values.step_children || []
      delete values.category
      delete values.step_children
      if (!values.publicity) values.publicity = PUBLICITY_DEFAULT
      // 未选择"所属步骤"时置空
      if (values.parent_id === undefined) values.parent_id = null
      if (editingItem) { await apiClient.updateFormItem(editingItem.id, values); message.success('已更新') }
      else { await apiClient.createFormItem({ ...values, template_id: currentTmpl?.id }); message.success('创建成功') }
      const targetId = editingItem ? editingItem.id : undefined

      // 编辑 step 时，同步 step_children：调一次 update 对每个子项设 parent_id
      if (values.field_type === 'step' && stepChildren.length > 0) {
        // 先拉取当前已挂在 targetId 下的子项 id
        const res = await apiClient.getFormItems()
        const all = res?.data || []
        const currentChildIds = new Set(
          all.filter(i => i.parent_id === targetId).map(i => i.id)
        )
        const toReattach = stepChildren.filter(id => !currentChildIds.has(id))
        await Promise.all(toReattach.map(cid =>
          apiClient.updateFormItem(cid, { parent_id: targetId }).catch(() => {})
        ))
      }
      setItemModal(false)
      loadItems(itemFilter)
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleItemDelete = async (id) => {
    try { await apiClient.deleteFormItem(id); message.success('已删除'); loadItems(itemFilter) }
    catch (e) { message.error(e.response?.data?.detail || '删除失败') }
  }
  const handleBatchDeleteItems = async () => {
    if (!selectedItems.length) return
    // 只删"子节点"（非 step）；父节点所有子节点都被选中时，也删父
    const allCodes = new Set((items || []).map(i => i.code))
    const steps = (items || []).filter(i => i.field_type === 'step' && i.id && selectedItems.includes(i.id))
    const childrenToDelete = selectedItems.filter(id => {
      const item = (items || []).find(i => i.id === id)
      return item && item.field_type !== 'step'
    })
    const allToDelete = [...childrenToDelete]
    for (const step of steps) {
      const siblings = (items || []).filter(i => i.parent_id === step.id)
      if (siblings.length === 0 || siblings.every(s => selectedItems.includes(s.id))) {
        allToDelete.push(step.id)
      }
    }
    if (allToDelete.length === 0) {
      message.warning('没有可删除的子信息项')
      return
    }
    try {
      for (const id of allToDelete) {
        await apiClient.deleteFormItem(id)
      }
      message.success(`已删除 ${allToDelete.length} 项`)
      setSelectedItems([])
      loadItems(itemFilter)
    } catch (e) { message.error(`删除失败：${e.message || e}`) }
  }

  // ── Templates operations ──────────────────────────────────────────────────
  const openTmplCreate = () => { setEditingTmpl(null); tmplForm.resetFields(); setTmplModal(true) }
  const openTmplEdit = (r) => { setEditingTmpl(r); tmplForm.setFieldsValue(r); setTmplModal(true) }

  const handleTmplSubmit = async () => {
    try {
      const values = await tmplForm.validateFields()
      const saveData = { ...values }
      delete saveData.version
      delete saveData.linkage
      if (editingTmpl) {
        await apiClient.updateTemplate(editingTmpl.id, saveData)
        message.success('已更新')
        setTmplModal(false)
        loadTemplates()
      } else {
        const res = await apiClient.createTemplate(saveData)
        message.success('创建成功')
        setTmplModal(false)
        loadTemplates()
      }
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleTmplDelete = async (id) => {
    try { await apiClient.deleteTemplate(id); message.success('已删除'); loadTemplates() }
    catch (e) { message.error(e.response?.data?.detail || '删除失败') }
  }

  // ── Detail open ───────────────────────────────────────────────────────────
  const openDetail = async (record) => {
    setDetailTab('items')
    // 切换表单时清空上一份表单的筛选条件（SearchBar 用 key 强制重置输入框）
    setItemFilter(undefined)
    itemFilterRef.current = ''
    itemKeywordRef.current = ''
    lastItemSearchRef.current = { kw: '', at: 0 }
    setLinkageRows([])
    setSelectedItems([]) // 切换表单时清空勾选残留
    setLayoutHtml(''); setHtmlCode('')
    const tmpl = await apiClient.getTemplate(record.id).then(r => r.data.data || r.data).catch(() => record)
    setCurrentTmpl(tmpl)
    loadVersions(record.id)
  }

  // ── Version switch ────────────────────────────────────────────────────────
  const handleVersionChange = useCallback((versionId) => {
    setActiveVersionId(versionId)
    const v = (versions || []).find(x => x.id === versionId)
    if (v) {
      let layoutObj = {}
      try {
        layoutObj = typeof v.layout === 'string'
          ? (JSON.parse(v.layout) || {}) : (v.layout || {})
      } catch { layoutObj = { html: v.layout } }
      setLayoutHtml(layoutObj.html || '')
      setHtmlCode(layoutObj.html || '')
      let l = []
      try { l = typeof v.linkage === 'string' ? JSON.parse(v.linkage || '[]') : (v.linkage || []) }
      catch { l = [] }
      setLinkageRows(Array.isArray(l) ? l : [])
    }
  }, [versions])

  const handlePublish = useCallback(() => {
    if (!currentTmpl || !activeVersion) { message.warning('请先选择版本'); return }
    // 版本号不合法会 toast
    const next = `v${(parseFloat(activeVersion.version.replace(/^v/i, '')) || 0) + 0.1}`.replace('.0', '')
    setPublishVersion(next)
    setPublishOpen(true)
  }, [currentTmpl, activeVersion])

  const doPublish = useCallback(async () => {
    const newVersion = publishVersion.trim()
    if (!newVersion) { message.warning('请填写版本名称'); return }
    try {
      // 1) 用新 version 名 upsert（拷贝当前 activeVersion 的字段/布局/联动）
      await apiClient.createTemplateVersion(currentTmpl.id, {
        version: newVersion,
        fields: activeVersion.fields || [],
        layout: activeVersion.layout || {},
        linkage: activeVersion.linkage || [],
      })
      // 2) 翻 is_published=1
      await apiClient.publishTemplate(currentTmpl.id, newVersion)
      message.success(`版本 ${newVersion} 发布成功`)
      setPublishOpen(false)
      loadVersions(currentTmpl.id)
    } catch (e) {
      message.error(e.response?.data?.detail || '发布失败：' + (e.message || e))
    }
  }, [publishVersion, currentTmpl, activeVersion, loadVersions])

  // ── Linkage ───────────────────────────────────────────────────────────────
  const addLinkageRow = () =>
    setLinkageRows(prev => [...prev, {
      trigger_field: '', trigger_value: '', target_field: '', action: 'show', value: ''
    }])
  const updateLinkageRow = (idx, field, value) =>
    setLinkageRows(prev => prev.map((r, i) => i === idx ? { ...r, [field]: value } : r))
  const removeLinkageRow = (idx) => setLinkageRows(prev => prev.filter((_, i) => i !== idx))

  const handleLinkageSave = async () => {
    if (!currentTmpl || !activeVersion) return
    try {
      const layoutObj = typeof activeVersion.layout === 'string'
        ? JSON.parse(activeVersion.layout || '{}') : (activeVersion.layout || {})

      // 只替换 HTML 中的规则脚本，不改动布局
      let nextHtml = htmlCode || layoutObj.html || ''
      if (nextHtml) {
        try {
          const r = await apiClient.refreshLayoutRules(nextHtml, linkageRows)
          nextHtml = r?.data?.html || nextHtml
          layoutObj.html = nextHtml
          setHtmlCode(nextHtml)
          setLayoutHtml(nextHtml)
        } catch (e) {
          console.warn('refresh layout rules failed', e)
        }
      }

      await apiClient.createTemplateVersion(currentTmpl.id, {
        version: activeVersion.version,
        fields: activeVersion.fields || [],
        layout: layoutObj,
        linkage: linkageRows,
      })
      message.success('规则已保存并同步到表单')
      loadVersions(currentTmpl.id)
    } catch (e) { message.error(e.response?.data?.detail || '保存失败') }
  }

  // ── Layout save ───────────────────────────────────────────────────────────
  const handleLayoutSave = async () => {
    if (!currentTmpl || !activeVersion) { message.warning('请先选择版本'); return }
    try {
      const layoutObj = typeof activeVersion.layout === 'string'
        ? JSON.parse(activeVersion.layout || '{}') : (activeVersion.layout || {})
      layoutObj.html = htmlCode
      await apiClient.createTemplateVersion(currentTmpl.id, {
        version: activeVersion.version,
        fields: activeVersion.fields || [],
        layout: layoutObj,
        linkage: linkageRows,
      })
      setLayoutHtml(htmlCode)
      message.success('布局已保存')
      loadVersions(currentTmpl.id)
    } catch (e) { message.error(e.response?.data?.detail || '保存失败') }
  }

  // ── Columns ───────────────────────────────────────────────────────────────
  const tmplColumns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    {
      title: '表单名称', dataIndex: 'name', key: 'name', width: 240,
      render: (t, r) => (
        <Space>
          <FileTextOutlined style={{ color: '#1677ff' }} />
          <a onClick={e => { e.stopPropagation(); openDetail(r) }} style={{ fontWeight: 500 }}>{t}</a>
        </Space>
      )
    },
    {
      title: '状态', dataIndex: 'is_published', key: 'status', width: 90,
      filters: [
        { text: '启用', value: true },
        { text: '停用', value: false },
      ],
      onFilter: (v, r) => (!!r.is_published === (v ? 1 : 0) ? true : !!r.is_published === (v ? 1 : 0)),
      render: s => s === 1 ? <Tag color="success">启用</Tag> : <Tag>停用</Tag>
    },
    {
      title: '当前版本', dataIndex: 'current_version', key: 'cv', width: 110,
      render: t => t ? <Tag>{t}</Tag> : <Text type="secondary">—</Text>
    },
    { title: '更新时间', dataIndex: 'updated_at', key: 'updated_at', width: 170 },
    {
      title: '操作', key: 'actions', width: 120, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="详情">
            <Button type="text" size="small" icon={<TableOutlined />}
              onClick={e => { e.stopPropagation(); openDetail(r) }} />
          </Tooltip>
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />}
              onClick={e => { e.stopPropagation(); openTmplEdit(r) }} />
          </Tooltip>
          <Popconfirm title="确定删除？" onConfirm={(e) => { e?.stopPropagation?.(); handleTmplDelete(r.id) }}>
            <Button type="text" size="small" danger icon={<DeleteOutlined />}
              onClick={e => e.stopPropagation()} />
          </Popconfirm>
        </Space>
      )
    },
  ]

  const itemColumns = [
    { title: '名称', dataIndex: 'name', key: 'name', width: 260, render: (t, r) => {
        const isStep = r.field_type === 'step'
        return (
          <span style={{ fontWeight: isStep ? 600 : 400 }}>
            {isStep && <span style={{ color: '#1677ff', marginRight: 4 }}>▾</span>}
            {t}
          </span>
        )
      } },
    { title: '编码', dataIndex: 'code', key: 'code', width: 180,
      render: t => <code style={{ fontSize: 12 }}>{t}</code> },
    {
      title: '类型', dataIndex: 'field_type', key: 'type', width: 90,
      filters: ITEM_TYPES.map(t => ({ text: t.label, value: t.value })),
      onFilter: (v, r) => r.field_type === v,
      render: t => <Tag color={t === 'step' ? 'purple' : undefined}>{TYPE_LABEL[t] || t}</Tag>
    },
    {
      title: '必填', dataIndex: 'required', key: 'req', width: 70, align: 'center',
      render: v => v ? <Tag color="red">必填</Tag> : <Tag>选填</Tag>
    },
    {
      title: '是否公示', dataIndex: 'publicity', key: 'publicity', width: 100, align: 'center',
      render: v => {
        const p = v || PUBLICITY_DEFAULT
        const color = p === '不公示' ? 'default' : (p === '自行选择' ? 'orange' : 'green')
        return <Tag color={color}>{p}</Tag>
      }
    },
    {
      title: '校验规则', dataIndex: 'validation_rule', key: 'validation', width: 150,
      filters: VALIDATION_RULES.filter(r => r.value).map(r => ({ text: r.label, value: r.value })),
      onFilter: (v, r) => r.validation_rule === v,
      render: v => v ? <Tag color="blue">{ruleLabelOf(v)}</Tag> : <Text type="secondary">—</Text>
    },
    {
      title: '说明', dataIndex: 'description', key: 'desc', ellipsis: true,
      render: t => t || '—'
    },
    {
      title: '操作', key: 'actions', width: 100, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />} onClick={() => openItemEdit(r)} />
          </Tooltip>
          <Popconfirm title="确定删除？" onConfirm={() => handleItemDelete(r.id)}>
            <Button type="text" size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      )
    },
  ]

  // ── Render: List ──────────────────────────────────────────────────────────
  if (!currentTmpl) {
    return (
      <div className="admin-panel">
        <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600, marginBottom: 16 }}>填报表单</h2>
        <Space wrap align="center" size={8} style={{ width: '100%', marginBottom: 12 }}>
          <SearchBar
            fields={[{ key: 'name', tip: '按名称搜索' }]}
            onSearch={handleTmplSearch}
            onCancel={handleTmplReset}
            loading={tmplLoading}
          />
          <Button icon={<ReloadOutlined />} onClick={() => loadTemplates()}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={openTmplCreate}>新建表单</Button>
        </Space>
        <Table
          columns={tmplColumns}
          dataSource={templates}
          rowKey="id"
          loading={tmplLoading}
          pagination={{ pageSize: 10, showTotal: t => `共 ${t} 个` }}
          size="small"
          onRow={r => ({ onClick: () => openDetail(r), style: { cursor: 'pointer' } })}
        />
        <Modal
          title={editingTmpl ? `编辑 - ${editingTmpl.name}` : '新建表单'}
          open={tmplModal}
          onCancel={() => setTmplModal(false)}
          onOk={handleTmplSubmit}
          okText="保存"
          getContainer={false}
          rootStyle={{ position: 'absolute' }}
        >
          <Form form={tmplForm} layout="vertical">
            <Form.Item label="表单名称 *" name="name" rules={[{ required: true }]}>
              <Input placeholder="例如：2026年企业年报" />
            </Form.Item>
            <Form.Item label="状态" name="is_published" initialValue={1}>
              <Select options={[
                { label: '启用', value: 1 },
                { label: '停用', value: 0 },
              ]} />
            </Form.Item>
            <Form.Item label="说明" name="description">
              <Input.TextArea rows={2} placeholder="表单用途说明" />
            </Form.Item>
          </Form>
        </Modal>
      </div>
    )
  }

  // ── Render: Detail ────────────────────────────────────────────────────────
  const versionOptions = (versions || []).map(v => ({
    label: v.is_published ? `${v.version}（已发布）` : `${v.version}（草稿）`,
    value: v.id,
  }))

  // Detect if HTML is a full doc (for iframe vs div preview)
  const isFullDoc = (html) => {
    const h = (html || '').trim()
    return /^<!doctype/i.test(h) || /^<(html|body|form)\b/i.test(h)
  }

  return (
    <div className="admin-panel" style={{
      display: 'flex', flexDirection: 'column',
      height: 'calc(100vh - 120px)', overflow: 'auto'
    }}>
      <style>{`
        .detail-tabs .ant-tabs-content-holder { flex: 1; min-height: 0; overflow: auto; }
        .detail-tabs .ant-tabs-content, .detail-tabs .ant-tabs-tabpane { height: 100%; min-height: 0; }
        .detail-tabs .ant-tabs-nav { flex-shrink: 0; }
      `}</style>
      {/* Header bar */}
      <div style={{
        display: 'flex', alignItems: 'center', marginBottom: 16,
        gap: 10, flexWrap: 'wrap'
      }}>
        <Tooltip title="返回列表">
          <Button type="text" size="large" icon={<ArrowLeftOutlined />}
            onClick={() => { setSelectedItems([]); setCurrentTmpl(null) }} />
        </Tooltip>
        <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>{currentTmpl.name}</h2>

        <Select
          size="middle"
          style={{ minWidth: 180 }}
          value={activeVersionId}
          onChange={handleVersionChange}
          options={versionOptions}
          loading={versionsLoading}
          placeholder="选择版本"
          notFoundContent={<Spin size="small" />}
        />

        {activeVersion && (
          <Tag color={activeVersion.is_published ? 'success' : 'default'}>
            {activeVersion.is_published ? '已发布' : '草稿'}
          </Tag>
        )}

        <div style={{ flex: 1 }} />

        <Button icon={<EyeOutlined />} onClick={() => setPreviewOpen(true)}>预览</Button>
        <Button icon={<EditOutlined />} onClick={() => openTmplEdit(currentTmpl)}>编辑</Button>
        <Button type="primary" icon={<ThunderboltOutlined />}
          onClick={handlePublish} disabled={!activeVersion}>
          发布
        </Button>
        <div onClick={e => e.stopPropagation()}>
          <Popconfirm
            title="确定删除该表单？"
            onConfirm={async () => {
              try { await handleTmplDelete(currentTmpl.id); setCurrentTmpl(null) } catch {}
            }}
          >
            <Button danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </div>
      </div>

      <Tabs
        activeKey={detailTab}
        onChange={setDetailTab}
        size="small"
        style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column' }}
        tabBarStyle={{ marginBottom: 12 }}
        className="detail-tabs"
        items={[
          // ── 信息项管理 ──────────────────────────────────────────────────────
          {
            key: 'items',
            label: `信息项管理（${items.length}）`,
            children: (
              <>
                <div style={{
                  marginBottom: 12, display: 'flex',
                  justifyContent: 'space-between', alignItems: 'center',
                  gap: 12, flexWrap: 'wrap'
                }}>
                  <Space wrap>
                    <Select
                      placeholder="按分类筛选"
                      allowClear
                      style={{ width: 150 }}
                      options={ITEM_CATEGORIES}
                      value={itemFilter}
                      onChange={v => { setItemFilter(v); loadItems(v) }}
                    />
                    <SearchBar
                      key={currentTmpl?.id}
                      fields={[{ key: 'name', tip: '按名称' }, { key: 'code', tip: '按编码' }]}
                      onSearch={handleItemSearch}
                      onCancel={handleItemReset}
                      loading={itemsLoading}
                    />
                  </Space>
                  <Space>
                    <Button
                      type="primary"
                      ghost
                      icon={<RobotOutlined />}
                      onClick={() => setAiItemsDrawerOpen(true)}
                    >
                      智能识别
                    </Button>
                    <Button
                      type="primary"
                      ghost
                      icon={<ThunderboltOutlined />}
                      onClick={() => setRuleDrawerOpen(true)}
                    >
                      规则配置
                    </Button>
                    <Button type="primary" icon={<PlusOutlined />} onClick={openItemCreate}>
                      手动新增
                    </Button>
                  </Space>
                </div>

                {selectedItems.length > 0 && (
                  <div style={{ marginBottom: 8 }}>
                    <Space>
                      <Text>已选 {selectedItems.length} 项</Text>
                      <Popconfirm
                        title={`确定删除选中的 ${selectedItems.length} 个信息项？`}
                        onConfirm={handleBatchDeleteItems}
                      >
                        <Button size="small" danger icon={<DeleteOutlined />}>
                          批量删除
                        </Button>
                      </Popconfirm>
                      <Button size="small" onClick={() => setSelectedItems([])}>
                        清空选择
                      </Button>
                    </Space>
                  </div>
                )}

                <Table
                  columns={itemColumns}
                  dataSource={itemsTree}
                  rowKey="id"
                  loading={itemsLoading}
                  pagination={false}
                  size="small"
                  scroll={{ x: 860, y: 480 }}
                  indentSize={24}
                  expandable={{ childrenColumnName: 'children' }}
                  rowSelection={{
                    selectedRowKeys: selectedItems,
                    onChange: (keys) => {
                      const prev = new Set(selectedItems)
                      const next = new Set(keys)
                      const stepItems = (items || []).filter(i => i.field_type === 'step')
                      const hasStep = itemsTree.some(n => (n.children || []).length > 0)
                      if (hasStep) {
                        stepItems.forEach(step => {
                          const siblings = (items || []).filter(c => c.parent_id === step.id)
                          if (siblings.length === 0) return
                          if (next.has(step.id) && !prev.has(step.id)) {
                            // 勾选父 → 自动选中所有子
                            siblings.forEach(c => next.add(c.id))
                          } else if (!next.has(step.id) && prev.has(step.id)) {
                            // 取消父 → 自动取消所有子
                            siblings.forEach(c => next.delete(c.id))
                          }
                        })
                      }
                      setSelectedItems([...next])
                    },
                  }}
                />
              </>
            ),
          },

          // ── 表单布局 ─────────────────────────────────────────────────────
          {
            key: 'layout',
            label: '表单布局',
            children: (
              <div style={{ height: '100%', minHeight: 400, display: 'flex', flexDirection: 'column' }}>
                <div style={{ marginBottom: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <Space>
                    <Button
                      type="primary"
                      ghost
                      icon={<TableOutlined />}
                      onClick={handleGenerateLayoutFromItems}
                    >
                      根据信息项生成
                    </Button>
                    <Button
                      type="primary"
                      ghost
                      icon={<RobotOutlined />}
                      onClick={() => setAiLayoutDrawerOpen(true)}
                    >
                      智能生成
                    </Button>
                  </Space>
                  <Button size="small" icon={<SaveOutlined />}
                    onClick={handleLayoutSave}
                    disabled={!activeVersion || !currentTmpl || !isLayoutDirty}>
                    {isLayoutDirty && <span>保存布局 <Tag color="warning" style={{ margin: '0 0 0 4px' }}>有未保存修改</Tag></span>}
                    {!isLayoutDirty && <span>保存布局 <Tag color="success" style={{ margin: '0 0 0 4px' }}>已保存</Tag></span>}
                  </Button>
                </div>
                <ResizableSplit initialLeftPercent={55}>
                  {/* Left: Live preview */}
                  <div style={{ height: '100%', position: 'relative', display: 'flex', flexDirection: 'column' }}>
                  <Card size="small" title={<span><EyeOutlined style={{ marginRight: 6 }} />实时预览</span>}
                    bodyStyle={{ padding: 0, flex: 1, overflow: 'auto', background: '#fff' }}
                    style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
                    {isFullDoc(layoutHtml) ? (
                      <iframe
                        title="live-preview"
                        srcDoc={layoutHtml}
                        style={{ width: '100%', height: '100%', border: 'none', background: '#fff', display: 'block' }}
                      />
                    ) : (
                      <div
                        style={{ padding: 16, height: '100%', overflow: 'auto', background: '#fff' }}
                        dangerouslySetInnerHTML={{
                          __html: layoutHtml ||
                            '<p style="text-align:center;color:#ccc;padding:40px">编辑右侧 HTML 或智能生成后，此处将实时更新预览</p>'
                        }}
                      />
                    )}
                  </Card>
                  </div>

                  {/* Right: HTML code editor */}
                  <div style={{ height: '100%', position: 'relative', display: 'flex', flexDirection: 'column' }}>
                  <Card size="small" title="HTML 代码" bodyStyle={{ padding: 0, flex: 1, overflow: 'auto' }}
                    style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
                    <CodeMirror
                      value={htmlCode}
                      onChange={(v) => { setHtmlCode(v); setLayoutHtml(v) }}
                      extensions={[html()]}
                      height="100%"
                      theme="light"
                      basicSetup={{ lineNumbers: true, foldGutter: true, highlightActiveLine: true }}
                    />
                  </Card>
                  </div>
                </ResizableSplit>
              </div>
            ),
          },
        ]}
      />

      {/* ── Item Modal ────────────────────────────────────────────────────── */}
      <Modal
        title={editingItem ? `编辑 - ${editingItem.name}` : '新增信息项'}
        open={itemModal}
        onCancel={() => setItemModal(false)}
        onOk={handleItemSubmit}
        okText="保存"
        width={600}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        <Form form={itemForm} layout="vertical">
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="字段编码 *" name="code" rules={[{ required: true }]}>
                <Input placeholder="英文标识" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="显示名称 *" name="name" rules={[{ required: true }]}>
                <Input placeholder="中文显示名" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item label="字段类型" name="field_type" initialValue="text">
                <Select options={ITEM_TYPES} />
              </Form.Item>
            </Col>
            <Col span={5}>
              <Form.Item label="必填" name="required" initialValue={0}>
                <Select options={[
                  { label: '选填', value: 0 },
                  { label: '必填', value: 1 },
                ]} />
              </Form.Item>
            </Col>
            <Col span={11}>
              <Form.Item noStyle shouldUpdate>
                {({ getFieldValue }) => {
                  const ft = getFieldValue('field_type')
                  return (
                    <Form.Item label="默认值" name="default_value" style={{ marginBottom: 0 }}>
                      {ft === 'boolean'
                        ? <Select allowClear placeholder="请选择默认值" options={[
                            { label: '是', value: 'true' },
                            { label: '否', value: 'false' },
                          ]} />
                        : <Input placeholder="默认值（可选）" />
                      }
                    </Form.Item>
                  )
                }}
              </Form.Item>
            </Col>
          </Row>
          <Form.Item label="是否公示" name="publicity" initialValue={PUBLICITY_DEFAULT}
            extra="公示：完整年报与下载文件中显示；不公示：始终隐藏；自行选择：填报页显示「是否公示」开关，由用户决定">
            <Select options={PUBLICITY_OPTIONS} />
          </Form.Item>
          <Form.Item label="校验规则" name="validation_rule" extra="内置规则会随表单模板保存，填报时自动校验">
            <Select options={VALIDATION_RULES} allowClear placeholder="请选择内置校验规则" />
          </Form.Item>
          <Form.Item label="提示说明" name="placeholder">
            <Input placeholder="输入框提示" />
          </Form.Item>
          <Form.Item label="描述" name="description">
            <Input.TextArea rows={2} placeholder="字段说明" />
          </Form.Item>

          {/* 选项列表：下拉/复选框/单选时显示，key-value 行可增删 */}
          <Form.Item noStyle shouldUpdate={(p, c) => p.field_type !== c.field_type}>
            {({ getFieldValue }) => {
              const ft = getFieldValue('field_type')
              const hasOptions = ['select', 'checkbox', 'radio'].includes(ft)
              if (!hasOptions) return null
              return (
                <Form.Item label="选项列表" style={{ marginBottom: 12 }}>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {optionsRows.map((row, idx) => (
                      <div key={idx} style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                        <Input
                          value={row.label}
                          onChange={e => updateOptionRow(idx, 'label', e.target.value)}
                          placeholder="显示值（如：男）"
                          style={{ flex: 2 }}
                        />
                        <Input
                          value={row.value}
                          onChange={e => updateOptionRow(idx, 'value', e.target.value)}
                          placeholder="值（如：male）"
                          style={{ flex: 2 }}
                        />
                        <Button type="text" danger icon={<DeleteOutlined />}
                          onClick={() => removeOptionRow(idx)} />
                      </div>
                    ))}
                    <Button type="dashed" block icon={<PlusOutlined />}
                      onClick={addOptionRow}
                      style={{ color: '#1677ff', borderColor: '#91caff' }}>
                      添加选项
                    </Button>
                  </div>
                </Form.Item>
              )
            }}
          </Form.Item>

          {/* 所属步骤：非步骤项可选挂到某个 step 下 */}
          <Form.Item noStyle shouldUpdate={(p, c) => p.field_type !== c.field_type}>
            {({ getFieldValue }) => {
              const ft = getFieldValue('field_type')
              if (ft === 'step') {
                // 步骤：配置子信息项
                const childrenItems = (items || []).filter(i =>
                  i.field_type !== 'step' && i.id !== editingItem?.id
                )
                return (
                  <Form.Item label="子信息项" name="step_children"
                    extra="选择作为该步骤下的字段">
                    <Select
                      mode="multiple"
                      allowClear
                      placeholder="选择此步骤下的信息项"
                      options={childrenItems.map(i => ({ label: i.name, value: i.id }))}
                    />
                  </Form.Item>
                )
              }
              if (stepItems.length === 0) return null
              return (
                <Form.Item label="所属步骤" name="parent_id"
                  extra="选择后将作为该步骤下的子项展示">
                  <Select
                    allowClear
                    placeholder="不挂到任何步骤（顶层）"
                    options={stepItems.map(s => ({ label: s.name, value: s.id }))}
                  />
                </Form.Item>
              )
            }}
          </Form.Item>
        </Form>
      </Modal>

      {/* ── Template Modal ────────────────────────────────────────────────── */}
      <Modal
        title={editingTmpl ? `编辑 - ${editingTmpl.name}` : '新建表单'}
        open={tmplModal}
        onCancel={() => setTmplModal(false)}
        onOk={handleTmplSubmit}
        okText="保存"
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        <Form form={tmplForm} layout="vertical">
          <Form.Item label="表单名称 *" name="name" rules={[{ required: true }]}>
            <Input placeholder="例如：2026年企业年报" />
          </Form.Item>
          <Form.Item label="状态" name="is_published" initialValue={1}>
            <Select options={[
              { label: '启用', value: 1 },
              { label: '停用', value: 0 },
            ]} />
          </Form.Item>
          <Form.Item label="说明" name="description">
            <Input.TextArea rows={2} placeholder="说明" />
          </Form.Item>
        </Form>
      </Modal>

      {/* ── AI Items Drawer ───────────────────────────────────────────────── */}
      <AiRecognizeDrawer
        open={aiItemsDrawerOpen}
        onClose={() => setAiItemsDrawerOpen(false)}
        title="AI 智能识别信息项"
        placeholder="描述需要的信息项，例如：一个企业年报表单，包含企业名称、统一社会信用代码、注册资本、营业收入…"
        onResult={async () => ({ items: [], reply: '' })}
        models={models}
        agents={agents}
        existingCodes={existingCodes}
        onSaveResult={saveAiItems}
      />

      {/* ── AI Layout Drawer ──────────────────────────────────────────────── */}
      <AiRecognizeDrawer
        open={aiLayoutDrawerOpen}
        onClose={() => setAiLayoutDrawerOpen(false)}
        title="AI 智能生成 / 编辑布局"
        placeholder="例如：背景色改成淡蓝色、标题加大号字、组件改成两列布局…（修改会自动应用并实时更新）"
        onLayoutEdit={handleAiLayout}
        currentHtml={htmlCode}
        models={models}
        agents={agents}
        existingCodes={[]}
        onSaveResult={async () => {}}
        variant="layout"
      />

      {/* ── Rules Drawer ──────────────────────────────────────────────────── */}
      <Drawer
        title={
          <Space>
            <ThunderboltOutlined style={{ color: '#1677ff' }} />
            字段联动规则（{linkageRows.length} 条）
          </Space>
        }
        open={ruleDrawerOpen}
        onClose={() => setRuleDrawerOpen(false)}
        width={960}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
        extra={
          <Space>
            <Button size="small" icon={<PlusOutlined />} onClick={addLinkageRow}>添加规则</Button>
            <Button size="small" type="primary" icon={<SaveOutlined />}
              onClick={handleLinkageSave} disabled={!activeVersion}>
              保存
            </Button>
          </Space>
        }
      >
        <div style={{ marginBottom: 12 }}>
          <Text type="secondary">
            触发信息项选择以 <Text code>USER.</Text> 开头的项即可依据登录用户信息触发（企业类型、经营状态、统一社会信用代码等）；
            目标信息项可选择分组步骤，实现按企业类型显示不同信息项。
          </Text>
        </div>
        {linkageRows.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '40px 0', color: '#999' }}>
            暂无联动规则，点击「添加规则」开始配置
          </div>
        ) : (
          <Table
            size="small"
            pagination={false}
            dataSource={linkageRows}
            rowKey={(_, i) => `lg-${i}`}
            tableLayout="fixed"
            scroll={{ x: 900 }}
            columns={[
              {
                title: '触发信息项', key: 'tf', width: 180,
                render: (_, r, i) => (
                  <Select size="small" allowClear showSearch style={{ width: '100%' }}
                    value={r.trigger_field || undefined}
                    onChange={v => updateLinkageRow(i, 'trigger_field', v || '')}
                    placeholder="选择触发信息项 / 用户信息"
                    optionFilterProp="label"
                    options={[
                      ...USER_INFO_RULE_FIELDS.map(f => ({
                        label: `【用户信息】${f.label}（${f.code}）`, value: f.code,
                      })),
                      ...(items || [])
                        .filter(it => it.field_type !== 'step')
                        .map(it => ({ label: `${it.name}（${it.code}）`, value: it.code })),
                    ]} />
                )
              },
              {
                title: '触发值', key: 'tv', width: 200,
                render: (_, r, i) => (
                  <Input size="small" value={r.trigger_value}
                    onChange={e => updateLinkageRow(i, 'trigger_value', e.target.value)}
                    placeholder="触发时值" />
                )
              },
              {
                title: '目标信息项', key: 'gf', width: 180,
                render: (_, r, i) => (
                  <Select size="small" allowClear showSearch style={{ width: '100%' }}
                    value={r.target_field || undefined}
                    onChange={v => updateLinkageRow(i, 'target_field', v || '')}
                    placeholder="选择目标信息项 / 分组"
                    optionFilterProp="label"
                    options={(items || []).map(it => ({
                      label: it.field_type === 'step'
                        ? `【分组】${it.name}（${it.code}）`
                        : `${it.name}（${it.code}）`,
                      value: it.code,
                    }))} />
                )
              },
              {
                title: '动作', key: 'action', width: 100,
                render: (_, r, i) => (
                  <Select size="small" value={r.action}
                    onChange={v => updateLinkageRow(i, 'action', v)}
                    options={[
                      { label: '显示', value: 'show' },
                      { label: '隐藏', value: 'hide' },
                      { label: '赋值', value: 'set_value' },
                    ]} />
                )
              },
              {
                title: '赋值', key: 'val', width: 200,
                render: (_, r, i) => (
                  <Input size="small" value={r.value || ''}
                    onChange={e => updateLinkageRow(i, 'value', e.target.value)}
                    placeholder="赋值"
                    disabled={r.action !== 'set_value'} />
                )
              },
              {
                key: 'del', width: 40,
                render: (_, r, i) => (
                  <Button type="link" size="small" danger icon={<DeleteOutlined />}
                    onClick={() => removeLinkageRow(i)} />
                )
              }
            ]}
          />
        )}
      </Drawer>

      {/* ── Preview Modal ─────────────────────────────────────────────────── */}
      <PreviewModal
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        html={layoutHtml}
        title={`预览：${currentTmpl?.name || ''}`}
      />

      {/* ── Publish 版本名称 Modal ────────────────────────────────────────── */}
      <Modal
        title="发布版本"
        open={publishOpen}
        okText="确认发布"
        cancelText="取消"
        onOk={doPublish}
        onCancel={() => setPublishOpen(false)}
        destroyOnClose
      >
        <div style={{ marginBottom: 12, color: '#666', fontSize: 13 }}>
          将以当前版本（{activeVersion?.version}（{activeVersion?.is_published ? '已发布' : '草稿'}））
          的内容创建新版本并发布，其它已发布版本将自动停用。
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span>版本名称：</span>
          <Input
            value={publishVersion}
            onChange={e => setPublishVersion(e.target.value)}
            placeholder="例如 v1.1"
            style={{ width: 200 }}
          />
        </div>
      </Modal>
    </div>
  )
}
