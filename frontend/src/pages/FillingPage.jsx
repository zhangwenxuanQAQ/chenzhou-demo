import React, { useState, useEffect, useRef } from 'react'
import {
  Card, Row, Col, Tag, Typography, Button, Space,
  Upload, Progress, message, Empty, Input, Select,
} from 'antd'
import {
  FileTextOutlined, SendOutlined, UploadOutlined,
  FolderOpenOutlined, CheckCircleOutlined, LoadingOutlined,
  MessageOutlined,
} from '@ant-design/icons'
import { apiClient } from '../services/api'
import './FillingPage.css'

const { Text } = Typography

// 模板版本号：兼容后端返回的 dict（current_version 为版本对象）/ 字符串两种结构
const versionOf = (t) => {
  const v = t?.current_version
  if (!v) return ''
  return typeof v === 'string' ? v : (v.version || '')
}

export default function FillingPage() {
  const [templates, setTemplates] = useState([])
  const [selectedTemplate, setSelectedTemplate] = useState(null)
  const [record, setRecord] = useState(null)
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

  useEffect(() => { messagesRef.current = messages }, [messages])
  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight
  }, [messages])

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

  // ==================== 表单保存 / 进度同步 ====================
  // 每填写一个信息项（iframe postMessage 回值）同步计算并保存进度
  const saveProgress = async (dataMap) => {
    if (!record) return
    try {
      setSaving(true)
      const res = await apiClient.saveRecord(record.id, { data: dataMap || {} })
      const next = res.data || {}
      setRecord(next)
    } catch (e) {
      console.error(e)
    } finally {
      setSaving(false)
    }
  }

  // 监听 iframe 表单 value 事件（每填写一个信息项触发）
  useEffect(() => {
    let timer = null
    const onMsg = (e) => {
      const d = e.data
      if (!d || d.type !== 'form-value') return
      formValuesRef.current[d.code] = d.value
      clearTimeout(timer)
      timer = setTimeout(() => saveProgress(formValuesRef.current), 800)
    }
    window.addEventListener('message', onMsg)
    return () => {
      window.removeEventListener('message', onMsg)
      clearTimeout(timer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [record?.id])

  // AI 联动填充：postMessage 注入 iframe 并保存进度
  const fillFormField = (fieldFills) => {
    if (!fieldFills?.length) return
    const win = iframeRef.current?.contentWindow
    fieldFills.forEach((f) => {
      if (!win || !f.code) return
      const value = typeof f.value === 'string' ? f.value : JSON.stringify(f.value)
      formValuesRef.current[f.code] = value
      win.postMessage({ type: 'form-set-value', code: f.code, value }, '*')
    })
    saveProgress(formValuesRef.current)
  }

  // 用户点击 field_options 内 chip 后，写入该字段并立即保存进度
  const applyFieldOption = (code, value) => {
    const win = iframeRef.current?.contentWindow
    if (!win || !code || value === undefined || value === null || value === '') return
    console.log('[applyFieldOption]', { code, value: value, hasIFrame: !!iframeRef.current })
    const strVal = typeof value === 'string' ? value : JSON.stringify(value)
    win.postMessage({ type: 'form-set-value', code, value: strVal }, '*')
    formValuesRef.current[code] = strVal
    saveProgress(formValuesRef.current)
  }

  // ==================== 选择填报表单 ====================
  const handleSelectForm = async (t) => {
    try {
      const res = await apiClient.selectForm(t.id)
      const rec = res.data || {}
      setRecord(rec)
      setSelectedTemplate(t)
      setMessages([])
      formValuesRef.current = {}
      // 回填已有数据（先于 srcDoc 渲染，iframe 初始化脚本会读取 window.__FORM_DATA__）
      window.__FORM_DATA__ = (typeof rec.data === 'string' ? JSON.parse(rec.data || '{}') : rec.data) || {}
      const fRes = await apiClient.getRecordFields(rec.id)
      const d = fRes.data || {}
      setFormVersion(d.version || versionOf(t))
      setHtml(d.html || '')
    } catch (e) {
      message.error('加载填报记录失败')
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
      }, {
        onDelta: (delta) => {
          setMessages((prev) => {
            const p = [...prev]
            p[p.length - 1] = { ...p[p.length - 1], content: p[p.length - 1].content + delta, streaming: true }
            return p
          })
        },
        onDone: (payload) => {
          const answer = payload?.answer ?? ''
          const fieldFills = payload?.field_fills || []
          const fieldOptions = payload?.field_options || []
          const nextStep = payload?.next_step || ''
          const nextAction = payload?.next_action || ''
          const progress = payload?.progress
          fillFormField(fieldFills)
          setMessages((prev) => {
            const p = [...prev]
            p[p.length - 1] = {
              role: 'assistant',
              content: answer,
              filled: fieldFills.length || undefined,
              progress,
              fieldOptions,
              nextStep,
              nextAction,
            }
            return p
          })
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
              <Button size="small" icon={<FolderOpenOutlined />}
                onClick={() => {
                  setSelectedTemplate(null)
                  setRecord(null)
                  setHtml('')
                  setFormVersion('')
                  setMessages([])
                  setModelId(null)
                  setInput('')
                  formValuesRef.current = {}
                  delete window.__FORM_DATA__
                }}>
                返回表单列表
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
                    {m.filled > 0 && (
                      <div className="chat-field-fills">
                        <CheckCircleOutlined style={{ marginRight: 4, color: '#52c41a', fontSize: 11 }} />
                        已自动填入 {m.filled} 个信息项
                        {typeof m.progress === 'number' && <em>，进度 {m.progress}%</em>}
                      </div>
                    )}
                    {m.nextAction && m.nextAction !== '' && !m.error && (
                      <div className="chat-next-action">
                        <span className="chat-next-action-label">下一步操作：</span>
                        <Button
                          size="small"
                          className="chat-next-action-btn"
                          onClick={async () => {
                            if (!touchedRef.current || !modelId) {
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
                              {opt.options.map((o, k) => {
                                // 兼容对象 {label, value} / 字符串
                                const label = typeof o === 'string' ? o : (o?.label || o?.value || '')
                                const value = typeof o === 'string' ? o : (o?.value ?? o?.label ?? '')
                                return (
                                  <Tag
                                    key={k}
                                    className="chat-field-opt-chip"
                                    onClick={() => applyFieldOption(opt.code, value)}
                                  >
                                    {label}
                                  </Tag>
                                )
                              })}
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
  )

  return (
    <div className="filling-page">
      {selectedTemplate ? renderFillingView() : renderSelectionView()}
    </div>
  )
}
