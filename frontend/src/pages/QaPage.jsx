import React, { useState, useEffect } from 'react'
import {
  Card, Form, Input, Button, Space, message, Spin, Row, Col, Select, Tooltip, Upload
} from 'antd'
import { RobotOutlined, SendOutlined, PaperClipOutlined, CheckCircleOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'
import apiClient from '../services/api'
import './QaPage.css'

const { TextArea } = Input

export default function QaPage() {
  const [bots, setBots] = useState([])
  const [selectedBot, setSelectedBot] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [sessionId, setSessionId] = useState(null)

  useEffect(() => {
    apiClient.getBotsPublished().then(res => {
      setBots(res.data || [])
    }).catch((e) => {
      console.error('加载已发布机器人失败:', e)
      message.error('机器人列表加载失败，请刷新重试')
    })
  }, [])

  // Select bot
  const handleSelectBot = async (botId) => {
    setSelectedBot(bots.find(b => b.id === botId) || null)
    setMessages([])
    setSessionId(null)

    if (botId) {
      try {
        const res = await apiClient.createQaSession({ bot_id: botId, title: '智能问答' })
        setSessionId(res.data.id)
      } catch (e) {
        console.error(e)
      }
    }
  }

  // Send message
  const handleSend = async () => {
    if (!input.trim() || !selectedBot) return
    const question = input.trim()
    setInput('')
    setMessages(prev => [...prev, { role: 'user', content: question, time: dayjs().format('HH:mm') },
                          { role: 'bot', content: '', loading: true }])

    try {
      // Create session if not exists
      let sid = sessionId
      if (!sid) {
        const sRes = await apiClient.createQaSession({ bot_id: selectedBot.id, title: '智能问答' })
        sid = sRes.data.id
        setSessionId(sid)
      }

      const res = await apiClient.qaChat({ session_id: sid, question })
      setMessages(prev => prev.filter(m => !m.loading).concat({
        role: 'bot',
        content: res.data.answer,
        serviceType: res.data.service_type,
        time: dayjs().format('HH:mm')
      }))
    } catch (e) {
      setMessages(prev => prev.filter(m => !m.loading).concat({
        role: 'bot', content: '抱歉，服务暂时不可用。', time: dayjs().format('HH:mm')
      }))
    }
  }

  const handleUpload = async (file) => {
    const formData = new FormData()
    formData.append('file', file)
    try {
      const uploadRes = await apiClient.qaUploadFile
        ? await apiClient.qaUploadFile(formData)
        : await apiClient.post('/qa/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
      const fileId = uploadRes.data.file_id
      setMessages(prev => [...prev, {
        role: 'user',
        content: `[上传文件: ${file.name}]`,
        time: dayjs().format('HH:mm')
      }, { role: 'bot', content: '', loading: true }])
      // Process with same session
      let sid = sessionId
      if (!sid) {
        const sRes = await apiClient.createQaSession({ bot_id: selectedBot.id, title: '智能问答' })
        sid = sRes.data.id
        setSessionId(sid)
      }
      const chatRes = await apiClient.qaChat({ session_id: sid, question: '请分析上传的文件', file_id: fileId })
      setMessages(prev => prev.filter(m => !m.loading).concat({
        role: 'bot', content: chatRes.data.answer, time: dayjs().format('HH:mm')
      }))
    } catch (e) {
      message.error('文件上传失败')
    }
  }

  // ==================== Bot Selection View ====================
  if (!selectedBot) {
    return (
      <div className="animate-fade-in qa-page">
        <Card title="选择问答机器人">
          <p style={{ color: '#666', marginBottom: 16 }}>请选择要咨询的智能问答机器人：</p>
          <Row gutter={[16, 16]}>
            {bots.map(bot => (
              <Col span={8} key={bot.id}>
                <Card
                  hoverable
                  style={{ borderColor: '#1677ff', borderWidth: 1 }}
                  onClick={() => handleSelectBot(bot.id)}
                  bodyStyle={{ padding: 20, cursor: 'pointer', textAlign: 'center' }}
                >
                  <RobotOutlined style={{ fontSize: 36, color: '#1677ff', marginBottom: 12 }} />
                  <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 8 }}>{bot.name}</div>
                  <div style={{ fontSize: 12, color: '#999', textAlign: 'left' }}>
                    {bot.greeting?.slice(0, 60)}{bot.greeting?.length > 60 ? '…' : ''}
                  </div>
                </Card>
              </Col>
            ))}
          </Row>
        </Card>
      </div>
    )
  }

  // ==================== Chat View ====================
  return (
    <div className="animate-fade-in qa-page">
      <div className="qa-chat-container">
        {/* Header */}
        <div className="qa-chat-header">
          <Button type="link" onClick={() => setSelectedBot(null)} style={{ padding: 0, marginRight: 8 }}>
            ← 换机器人
          </Button>
          <span style={{ fontWeight: 600, fontSize: 15 }}>{selectedBot.name}</span>
          <span style={{ fontSize: 12, color: '#999', marginLeft: 12 }}>智能问答 · 多模态</span>
        </div>

        {/* Messages */}
        <div className="qa-chat-messages">
          {messages.length === 0 && (
            <div className="qa-chat-empty">
              <RobotOutlined style={{ fontSize: 40, color: '#d9d9d9', marginBottom: 12 }} />
              <div style={{ color: '#666', marginBottom: 4 }}>
                {selectedBot.greeting || '你好！有什么可以帮你？'}
              </div>
              <div style={{ color: '#999', fontSize: 12 }}>
                支持文字、图片、文件等多种提问方式
              </div>
            </div>
          )}
          {messages.map((msg, i) => (
            <div key={i} className={`qa-msg ${msg.role}`}>
              <div className="qa-msg-avatar">{msg.role === 'user' ? '👤' : <RobotOutlined />}</div>
              <div className="qa-msg-body">
                {msg.loading ? (
                  <Spin size="small" />
                ) : (
                  <div className="qa-msg-content">{msg.content}</div>
                )}
                <div className="qa-msg-time">{msg.time}</div>
              </div>
            </div>
          ))}
        </div>

        {/* Input area */}
        <div className="qa-input-area">
          <Upload
            accept="image/*,.pdf,.doc,.docx"
            showUploadList={false}
            beforeUpload={(f) => { handleUpload(f); return false }}
          >
            <Button type="text" icon={<PaperClipOutlined />} size="small" title="上传文件" />
          </Upload>
          <TextArea
            value={input}
            onChange={e => setInput(e.target.value)}
            onPressEnter={(e) => { if (!e.shiftKey) { e.preventDefault(); handleSend() } }}
            placeholder="输入您的问题，例如：年报什么时候截止 或上传营业执照图片"
            autoSize={{ minRows: 2, maxRows: 5 }}
            style={{ flex: 1 }}
          />
          <Button
            type="primary"
            icon={<SendOutlined />}
            onClick={handleSend}
            disabled={!input.trim()}
          >
            发送
          </Button>
        </div>
      </div>
    </div>
  )
}
