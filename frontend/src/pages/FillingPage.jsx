import React, { useState, useEffect, useRef, useCallback } from 'react'
import {
  Card, Form, Input, Select, DatePicker, InputNumber, Button, Space,
  message, Row, Col, Progress, Tag, Upload, Spin, Tooltip, Typography
} from 'antd'
import {
  SendOutlined, PaperClipOutlined, RobotOutlined,
  CheckCircleOutlined, ReloadOutlined, SaveOutlined, RocketOutlined,
  FormOutlined
} from '@ant-design/icons'
import dayjs from 'dayjs'
import apiClient from '../services/api'
import './FillingPage.css'

const { TextArea } = Input
const { Text } = Typography

const fieldComponentMap = {
  input: Input,
  textarea: TextArea,
  number: InputNumber,
  date: DatePicker,
  select: Select,
}

export default function FillingPage() {
  const [templates, setTemplates] = useState([])
  const [selectedTemplate, setSelectedTemplate] = useState(null)
  const [record, setRecord] = useState(null)
  const [fields, setFields] = useState([])
  const [form] = Form.useForm()

  // Chat state
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [filling, setFilling] = useState(false)
  const [saving, setSaving] = useState(false)
  const chatRef = useRef(null)

  // Load published templates
  useEffect(() => {
    apiClient.getTemplates().then(res => {
      const published = (res.data || []).filter(t => t.is_published === 1 || t.is_published === true)
      setTemplates(published)
    }).catch(() => {})
  }, [])

  // Scroll chat to bottom
  useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages])

  // Select form
  const handleSelectForm = async (templateId) => {
    setSelectedTemplate(null)
    setRecord(null)
    setMessages([])
    try {
      const res = await apiClient.selectForm(templateId)
      setRecord(res.data)
      // Load template version
      const tRes = await apiClient.getTemplate(templateId)
      setSelectedTemplate(tRes.data)
      const vRes = await apiClient.getRecordFields(res.data.id)
      setFields(vRes.data.fields)
      // Fill form with existing data
      if (res.data.data) {
        form.setFieldsValue(res.data.data)
      }
    } catch (e) {
      message.error('选择表单失败')
    }
  }

  // Save progress
  const handleSave = async () => {
    setSaving(true)
    try {
      const values = form.getFieldsValue()
      await apiClient.saveRecord(record.id, values)
      message.success('填报进度已保存')
      const res = await apiClient.getRecord(record.id)
      setRecord(res.data)
    } catch (e) {
      message.error('保存失败')
    } finally {
      setSaving(false)
    }
  }

  // AI Auto-fill
  const handleAiFill = async () => {
    if (!record) return
    setFilling(true)
    try {
      const res = await apiClient.aiFill(record.id)
      const newRecord = res.data
      setRecord(newRecord)
      if (newRecord.data) form.setFieldsValue(newRecord.data)
      message.success(`AI智能预填完成，进度 ${newRecord.progress}%`)
    } catch (e) {
      message.error('AI预填失败')
    } finally {
      setFilling(false)
    }
  }

  // Submit
  const handleSubmit = async () => {
    if (!record) return
    try {
      const values = form.getFieldsValue()
      await apiClient.saveRecord(record.id, values)
      const res = await apiClient.submitRecord(record.id)
      message.success('年报填报已提交成功！')
      setRecord(res.data)
    } catch (e) {
      message.error('提交失败')
    }
  }

  // Chat send
  const sendNow = (q) => {
    setInput(q)
    setTimeout(() => handleSend(), 50)
  }

  const handleSend = async () => {
    if (!input.trim() || !record) return
    const question = input.trim()
    setInput('')

    const userMsg = { role: 'user', content: question, time: dayjs().format('HH:mm') }
    setMessages(prev => [...prev, userMsg, { role: 'bot', content: '', loading: true }])

    try {
      // Get existing session or create new
      const sessionsRes = await apiClient.getSessions(1)
      let sessionId
      let existingSession = (sessionsRes.data || []).find(s => {
        return s.title && s.title.includes('填报')
      })

      if (existingSession) {
        sessionId = existingSession.id
      } else {
        const createRes = await apiClient.createQaSession({ bot_id: 1, title: '填报助手对话' })
        sessionId = createRes.data.id
      }

      const res = await apiClient.chatFill({
        session_id: sessionId,
        question,
        record_id: record.id,
        bot_id: 1
      })
      const botData = res.data
      // Remove loading state
      setMessages(prev => {
        const filtered = prev.filter(m => !m.loading)
        return [...filtered, {
          role: 'bot',
          content: botData.answer,
          fieldFills: botData.field_fills || [],
          suggestions: botData.suggestions || [],
          time: dayjs().format('HH:mm')
        }]
      })

      // Auto-fill if bot response has field fills
      if (botData.field_fills && botData.field_fills.length > 0) {
        try {
          await apiClient.applyFieldFills(record.id, botData.field_fills)
          const updatedRes = await apiClient.getRecord(record.id)
          setRecord(updatedRes.data)
          if (updatedRes.data.data) form.setFieldsValue(updatedRes.data.data)
          message.success(`已将 ${botData.field_fills.length} 个字段自动填入表单`)
        } catch (e2) {
          console.error('auto fill failed', e2)
        }
      }
    } catch (e) {
      setMessages(prev => prev.filter(m => !m.loading).concat({
        role: 'bot', content: '抱歉，服务暂时不可用，请稍后重试。',
        time: dayjs().format('HH:mm')
      }))
    }
  }

  // Upload file
  const handleUpload = async (file) => {
    const formData = new FormData()
    formData.append('file', file)
    try {
      const res = await apiClient.uploadFile(file)
      const fileId = res.data.file_id
      const userMsg = { role: 'user', content: `[上传文件: ${file.name}]`, time: dayjs().format('HH:mm') }
      setMessages(prev => [...prev, userMsg, { role: 'bot', content: '', loading: true }])

      const sessionsRes = await apiClient.getSessions(1)
      let sessionId
      let existingSession = (sessionsRes.data || []).find(s => s.title?.includes('填报'))
      if (existingSession) {
        sessionId = existingSession.id
      } else {
        const createRes = await apiClient.createQaSession({ bot_id: 1, title: '填报助手对话' })
        sessionId = createRes.data.id
      }

      const chatRes = await apiClient.chatFill({
        session_id: sessionId,
        question: '请识别上传文件并填写表单',
        file_id: fileId,
        record_id: record.id,
        bot_id: 1
      })
      const botData = chatRes.data
      setMessages(prev => {
        const filtered = prev.filter(m => !m.loading)
        return [...filtered, {
          role: 'bot',
          content: botData.answer,
          fieldFills: botData.field_fills || [],
          time: dayjs().format('HH:mm')
        }]
      })
      if (botData.field_fills?.length > 0) {
        await apiClient.applyFieldFills(record.id, botData.field_fills)
        const updatedRes = await apiClient.getRecord(record.id)
        setRecord(updatedRes.data)
        if (updatedRes.data.data) form.setFieldsValue(updatedRes.data.data)
      }
    } catch (e) {
      message.error('文件上传处理失败')
    }
  }

  // ==================== Template Selection View ====================
  if (!record) {
    return (
      <div className="animate-fade-in filling-page">
        <Card title={<span><FormOutlined /> 选择填报表单</span>}>
          <Text type="secondary">请选择要填报的年报表单模板，选择后可进入表单填写和智能问答界面。</Text>
          <Row gutter={[12, 12]} style={{ marginTop: 20 }}>
            {templates.map(t => (
              <Col span={8} key={t.id}>
                <Card
                  hoverable
                  style={{ borderColor: '#1677ff', borderWidth: 1 }}
                  onClick={() => handleSelectForm(t.id)}
                  bodyStyle={{ padding: 16, cursor: 'pointer' }}
                >
                  <Text strong style={{ fontSize: 15 }}>{t.name}</Text>
                  <div style={{ marginTop: 8 }}>
                    <Tag color="blue">{t.entity_type}</Tag>
                    {t.category && <Tag>{t.category}</Tag>}
                  </div>
                  {t.description && <Text type="secondary" style={{ fontSize: 12, display: 'block', marginTop: 8 }}>{t.description}</Text>}
                </Card>
              </Col>
            ))}
          </Row>
        </Card>
      </div>
    )
  }

  const progress = record.progress || 0

  // ==================== Filling View ====================
  return (
    <div className="animate-fade-in filling-page">
      <Row gutter={16} className="filling-row">
        {/* Left: Form */}
        <Col span={14} className="filling-form-col">
          <Card
            size="small"
            title={
              <div className="filling-header">
                <span><FormOutlined /> {selectedTemplate?.name || '填报表单'}</span>
                <Space>
                  <Tag color={progress === 100 ? 'green' : 'blue'}>
                    进度 {progress}%
                  </Tag>
                  <Button size="small" icon={<RocketOutlined />} loading={filling} onClick={handleAiFill}>
                    AI智能预填
                  </Button>
                  <Button size="small" icon={<SaveOutlined />} loading={saving} onClick={handleSave}>
                    保存进度
                  </Button>
                  <Button size="small" type="primary" onClick={handleSubmit}
                    disabled={record.status === 'submitted'}>
                    提交年报
                  </Button>
                </Space>
              </div>
            }
          >
            <Progress percent={progress} size="small" style={{ marginBottom: 16 }}
              status={progress === 100 ? 'success' : 'active'} />

            {record.status === 'submitted' && (
              <div style={{ color: '#52c41a', marginBottom: 12 }}>
                ✓ 年报已提交，如需修改请联系管理员
              </div>
            )}

            <Form form={form} layout="vertical" disabled={record.status === 'submitted'}>
              {fields.map((field, idx) => {
                const Comp = fieldComponentMap[field.type] || Input
                const commonProps = {
                  key: field.code,
                  name: field.code,
                  label: field.name,
                  rules: field.required ? [{ required: true, message: `请填写${field.name}` }] : undefined
                }

                if (field.type === 'select') {
                  return (
                    <Form.Item {...commonProps}>
                      <Select placeholder={`请选择${field.name}`}>
                        {(field.options || []).map(opt => (
                          <Select.Option key={opt.value || opt} value={opt.value || opt}>
                            {opt.label || opt.text || opt}
                          </Select.Option>
                        ))}
                      </Select>
                    </Form.Item>
                  )
                }

                if (field.type === 'date') {
                  return (
                    <Form.Item {...commonProps}>
                      <DatePicker style={{ width: '100%' }} />
                    </Form.Item>
                  )
                }

                if (field.type === 'number') {
                  return (
                    <Form.Item {...commonProps}>
                      <InputNumber style={{ width: '100%' }} placeholder={`请输入${field.name}`} />
                    </Form.Item>
                  )
                }

                return (
                  <Form.Item {...commonProps}>
                    {field.type === 'textarea'
                      ? <TextArea rows={3} placeholder={`请输入${field.name}`} />
                      : <Input placeholder={`请输入${field.name}`} />}
                  </Form.Item>
                )
              })}
            </Form>
          </Card>
        </Col>

        {/* Right: Chat */}
        <Col span={10} className="filling-chat-col">
          <Card
            size="small"
            title={<span><RobotOutlined /> 智能填报助手</span>}
            className="chat-card"
            bodyStyle={{ padding: 0, display: 'flex', flexDirection: 'column', height: 'calc(100vh - 200px)' }}
          >
            <div className="chat-messages" ref={chatRef}>
              {messages.length === 0 && (
                <div className="chat-empty">
                  <RobotOutlined style={{ fontSize: 32, color: '#d9d9d9' }} />
                  <p>你好！我可以帮你解答年报填报问题，并根据回答自动填充表单信息。</p>
                  <p>试试问我"法人在哪里填写？"或"注册资本怎么填？"</p>
                </div>
              )}
              {messages.map((msg, i) => (
                <div key={i} className={`chat-msg ${msg.role}`}>
                  <div className="chat-msg-avatar">
                    {msg.role === 'user' ? '👤' : <RobotOutlined />}
                  </div>
                  <div className="chat-msg-body">
                    {msg.loading ? (
                      <Space>
                        <Spin size="small" />
                        <Text type="secondary">思考中...</Text>
                      </Space>
                    ) : (
                      <>
                        <div className="chat-msg-content">{msg.content}</div>
                        {msg.fieldFills?.length > 0 && (
                          <div className="chat-field-fills">
                            <Text type="success" style={{ fontSize: 12 }}>
                              <CheckCircleOutlined /> 已自动填入 {msg.fieldFills.length} 个字段：
                            </Text>
                            {msg.fieldFills.map((f, fi) => (
                              <Tag key={fi} color="green" style={{ fontSize: 11, margin: '2px 4px 0 0' }}>
                                {f.code}: {String(f.value).slice(0, 15)}{String(f.value).length > 15 ? '…' : ''}
                              </Tag>
                            ))}
                          </div>
                        )}
                        {msg.suggestions?.map((s, si) => (
                          <div
                            key={si}
                            className="chat-suggestion"
                            onClick={() => { sendNow(s) }}
                          >
                            {s}
                          </div>
                        ))}
                      </>
                    )}
                    <div className="chat-msg-time">{msg.time}</div>
                  </div>
                </div>
              ))}
            </div>

            <div className="chat-input-area">
              <Upload
                accept="image/*,.pdf,.doc,.docx"
                showUploadList={false}
                beforeUpload={handleUpload}
              >
                <Button type="text" icon={<PaperClipOutlined />} size="small"
                  title="上传文件（图片/文档）" />
              </Upload>
              <TextArea
                value={input}
                onChange={e => setInput(e.target.value)}
                onPressEnter={(e) => { if (!e.shiftKey) { e.preventDefault(); handleSend() } }}
                placeholder="输入您的问题，按Enter发送…"
                autoSize={{ minRows: 1, maxRows: 3 }}
                style={{ flex: 1 }}
              />
              <Button type="primary" icon={<SendOutlined />} onClick={handleSend}
                disabled={!input.trim()} size="small" shape="circle" />
            </div>
          </Card>
        </Col>
      </Row>
    </div>
  )
}
