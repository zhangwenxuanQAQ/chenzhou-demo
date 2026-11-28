import React, { useState, useEffect, useRef } from 'react'
import {
  Input, Button, Space, message, Spin, Select, Upload, Modal, Tag, Divider, Empty, Dropdown,
} from 'antd'
import {
  RobotOutlined, SendOutlined, PaperClipOutlined, FormOutlined, FileTextOutlined,
  PlusOutlined, MessageOutlined, DeleteOutlined, MenuOutlined,
} from '@ant-design/icons'
import dayjs from 'dayjs'
import apiClient from '../services/api'
import './QaPage.css'

const { TextArea } = Input

// 统一解析 record.data（后端可能返回字符串或对象）
const parseData = (d) => {
  if (!d) return {}
  if (typeof d === 'string') {
    try { return JSON.parse(d || '{}') } catch { return {} }
  }
  return d
}

// 更新最后一条消息（流式增量 / 结束时替换）
const updateLast = (list, updater) => {
  const next = [...list]
  if (next.length) next[next.length - 1] = updater(next[next.length - 1])
  return next
}

/** 屏蔽 Hermes 同步指令行 */
const stripSyncLines = (text) => {
  const s = String(text || '')
  const idx = s.search(/(?:PLATFORM_SYNC_JSON|FIELD_FILLS_JSON)\s*:/)
  return idx >= 0 ? s.slice(0, idx).trimEnd() : s
}

const ft = (s) => {
  const str = s || ''
  return str.length > 8 ? str.slice(0, 8) + '…' : str
}

export default function QaPage() {
  const [bots, setBots] = useState([])
  const [botsLoading, setBotsLoading] = useState(true)
  const [selectedBot, setSelectedBot] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [sessionId, setSessionId] = useState(null)

  // 左侧面板
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [flowSessions, setFlowSessions] = useState([])
  const [flows, setFlows] = useState([])
  const [flowId, setFlowId] = useState(null)
  const [flow, setFlow] = useState(null)
  const [record, setRecord] = useState(null)
  const [formHtml, setFormHtml] = useState('')
  const [formFields, setFormFields] = useState([])
  const [modelId, setModelId] = useState(null)
  const [previewOpen, setPreviewOpen] = useState(false)
  const previewIframeRef = useRef(null)
  const recordRef = useRef(null)
  const msgEndRef = useRef(null)

  useEffect(() => { recordRef.current = record }, [record])
  useEffect(() => {
    msgEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  useEffect(() => {
    apiClient.getBotsPublished().then(res => {
      const list = res.data || []
      setBots(list)
      if (list.length > 0) {
        handleSelectBot(list[0].id, list)
      }
    }).catch((e) => {
      console.error('加载已发布机器人失败:', e)
      message.error('机器人列表加载失败，请刷新重试')
    }).finally(() => {
      setBotsLoading(false)
    })

    apiClient.listFillingFlows().then(res => {
      setFlows(res.data || [])
    }).catch((e) => console.warn('加载填报流程失败', e))

    apiClient.getFillingModels().then(res => {
      const ms = (res.data || []).filter(m => m.is_active)
      if (ms.length) setModelId(ms.find(m => m.is_default)?.id || ms[0].id)
    }).catch((e) => console.warn('加载模型失败', e))
  }, [])

  // 切换机器人
  const handleSelectBot = async (botId, botList = bots) => {
    setSelectedBot(botList.find(b => b.id === botId) || null)
    if (!flowId) {
      // 非流程模式：重置会话，首次发送时创建
      setMessages([])
      setSessionId(null)
    }
    // 流程模式：不影响当前流程会话，仅切换回答 bot
  }

  // 加载指定流程的会话列表
  const loadFlowSessions = async (formRecordId) => {
    try {
      const res = await apiClient.listQaFlowSessions(formRecordId)
      setFlowSessions(res.data || [])
    } catch (e) {
      console.warn('加载流程会话失败', e)
    }
  }

  // 新增会话（按当前模式）
  const handleNewSession = async () => {
    setMessages([])
    if (flowId && record?.id) {
      try {
        const res = await apiClient.createQaFlowSession({
          form_record_id: record.id,
          title: '新对话',
        })
        setSessionId(res.data.id)
        await loadFlowSessions(record.id)
      } catch (e) {
        message.error('创建会话失败：' + e.message)
      }
    } else if (selectedBot) {
      try {
        const res = await apiClient.createQaSession({
          bot_id: selectedBot.id,
          title: '智能问答',
        })
        setSessionId(res.data.id)
      } catch (e) {
        message.error('创建会话失败：' + e.message)
      }
    }
  }

  // 切换到某个已有会话
  const openSession = async (sid) => {
    setSessionId(sid)
    try {
      let res
      if (flowId) {
        res = await apiClient.getQaFlowSessionMessages(sid)
      } else {
        res = await apiClient.getMessages(sid)
      }
      const list = (res.data || []).map(m => ({
        role: m.role,
        content: m.content,
        time: m.created_at ? dayjs(m.created_at).format('HH:mm') : '',
      }))
      setMessages(list)
      window.__FORM_DATA__ = { }
    } catch (e) {
      message.error('加载会话消息失败')
    }
  }

  // 切换关联的填报流程
  const handleFlowChange = async (id) => {
    setFlowId(id || null)
    setFlow(null)
    setRecord(null)
    setFormHtml('')
    setFormFields([])
    setFlowSessions([])
    setMessages([])
    setSessionId(null)
    if (!id) return
    try {
      const res = await apiClient.getFillingFlow(id)
      const fl = res.data || {}
      const rec = fl.form_record || {}
      setFlow(fl)
      setRecord(rec)
      if (rec.id) {
        const fRes = await apiClient.getRecordFields(rec.id)
        const d = fRes.data || {}
        setFormFields(d.fields || [])
        setFormHtml(d.html || '')
        window.__FORM_DATA__ = parseData(rec.data)
        // 加载该流程的会话列表
        await loadFlowSessions(rec.id)
      } else {
        message.warning('该流程关联的填报记录不存在')
      }
    } catch (e) {
      message.error('加载填报流程失败：' + e.message)
    }
  }

  // 普通问答（机器人）
  const sendBotChat = async (question, fileId = '') => {
    try {
      let sid = sessionId
      if (!sid) {
        const sRes = await apiClient.createQaSession({ bot_id: selectedBot.id, title: '智能问答' })
        sid = sRes.data.id
        setSessionId(sid)
      }
      const res = await apiClient.qaChat({ session_id: sid, question, file_id: fileId || undefined })
      setMessages(prev => updateLast(prev, m => ({
        ...m,
        content: stripSyncLines(res.data.answer),
        streaming: false,
        serviceType: res.data.service_type,
        time: dayjs().format('HH:mm'),
      })))
    } catch (e) {
      setMessages(prev => updateLast(prev, m => ({
        ...m, content: '抱歉，服务暂时不可用。', streaming: false, time: dayjs().format('HH:mm'),
      })))
    }
  }

  // 把 AI 填写结果推送到预览表单（弹窗打开时实时联动）
  const applyFillsToPreview = (fieldFills) => {
    const win = previewIframeRef.current?.contentWindow
    if (!win || !fieldFills?.length) return
    fieldFills.forEach(f => {
      if (!f.code) return
      const value = typeof f.value === 'string' ? f.value : JSON.stringify(f.value ?? '')
      win.postMessage({ type: 'form-set-value', code: f.code, value }, '*')
    })
    win.postMessage({ type: 'form-highlight', codes: fieldFills.map(f => f.code) }, '*')
  }

  // 关联流程后的对话：边走边填，写回表单记录
  const sendFlowChat = async (question, fileId = '') => {
    if (!recordRef.current?.id) {
      message.error('填报记录不存在，请重新选择流程')
      return
    }
    if (!modelId) {
      message.warning('未找到可用模型，请先在模型库配置文本模型')
      return
    }
    setLoading(true)
    try {
      await apiClient.fillingChatStream({
        record_id: recordRef.current.id,
        question,
        model_id: modelId,
        flow_id: flowId,
        file_id: fileId,
      }, {
        onDelta: (delta) => {
          setMessages(prev => updateLast(prev, m => ({
            ...m, content: stripSyncLines((m.content || '') + delta), streaming: true,
          })))
        },
        onDone: (payload) => {
          const fieldFills = payload?.field_fills || []
          const progress = payload?.progress
          if (fieldFills.length) {
            const merged = { ...parseData(recordRef.current?.data) }
            fieldFills.forEach(f => { if (f.code) merged[f.code] = f.value })
            window.__FORM_DATA__ = merged
            setRecord(prev => ({ ...(prev || {}), data: merged, progress: progress ?? prev?.progress }))
            applyFillsToPreview(fieldFills)
          } else if (typeof progress === 'number') {
            setRecord(prev => ({ ...(prev || {}), progress }))
          }
          setMessages(prev => updateLast(prev, m => ({
            ...m,
            content: stripSyncLines(payload?.answer ?? m.content),
            streaming: false,
            filled: fieldFills.length || undefined,
            progress,
            time: dayjs().format('HH:mm'),
          })))
          // 刷新会话列表（last_message_at 已更新）
          if (recordRef.current?.id) loadFlowSessions(recordRef.current.id)
        },
        onError: (err) => {
          message.error('对话失败：' + err.message)
          setMessages(prev => updateLast(prev, m => ({
            ...m, content: m.content || '(请求失败)', streaming: false, error: true,
          })))
        },
      })
    } catch (e) {
      message.error('对话请求失败：' + e.message)
      setMessages(prev => updateLast(prev, m => ({
        ...m, content: m.content || '(请求失败)', streaming: false, error: true,
      })))
    } finally {
      setLoading(false)
    }
  }

  // Send message
  const handleSend = async () => {
    const question = input.trim()
    if (!question) return
    if (!flowId && !selectedBot) return
    setInput('')
    setMessages(prev => [
      ...prev,
      { role: 'user', content: question, time: dayjs().format('HH:mm') },
      { role: 'assistant', content: '', streaming: true },
    ])
    if (flowId) {
      await sendFlowChat(question)
    } else {
      await sendBotChat(question)
    }
  }

  const handleUpload = async (file) => {
    try {
      const uploadRes = await apiClient.uploadFile(file)
      const fileId = uploadRes.data?.file_id || ''
      setMessages(prev => [
        ...prev,
        { role: 'user', content: `[上传文件: ${file.name}]`, time: dayjs().format('HH:mm') },
        { role: 'assistant', content: '', streaming: true },
      ])
      if (flowId) {
        await sendFlowChat('请识别上传的文件并填写表单', fileId)
        return false
      }
      let sid = sessionId
      if (!sid) {
        const sRes = await apiClient.createQaSession({ bot_id: selectedBot.id, title: '智能问答' })
        sid = sRes.data.id
        setSessionId(sid)
      }
      const chatRes = await apiClient.qaChat({ session_id: sid, question: '请分析上传的文件', file_id: fileId })
      setMessages(prev => updateLast(prev, m => ({
        ...m, content: chatRes.data.answer, streaming: false, time: dayjs().format('HH:mm'),
      })))
    } catch (e) {
      message.error('文件上传失败')
    }
    return false
  }

  // 预览表单：打开前写入当前填报数据
  const openPreview = () => {
    if (!formHtml) {
      message.warning('该流程暂无可用表单，请先在表单管理中生成并发布')
      return
    }
    window.__FORM_DATA__ = parseData(record?.data)
    window.__BACKFILL_CODES__ = []
    setPreviewOpen(true)
  }

  const isFlowMode = !!flowId
  const canChat = isFlowMode || !!selectedBot
  const emptyHint = isFlowMode
    ? '可直接对话填写表单，例如："帮我把企业基本信息填上"'
    : (selectedBot?.greeting || '你好！有什么可以帮你？')

  // ==================== 左侧面板 ====================
  const renderSidebar = () => (
    <div className="qa-sidebar">
      {/* 顶部：填报流程下拉 */}
      <div className="qa-sidebar-top">
        <Select
          value={flowId ?? undefined}
          onChange={handleFlowChange}
          placeholder="选择填报流程"
          allowClear
          style={{ width: '100%' }}
          size="small"
          options={flows.map(f => ({ label: f.name || `流程 ${f.id}`, value: f.id }))}
          notFoundContent="暂无填报流程"
        />
        <div className="qa-sidebar-top-row">
          <Button
            type="text" size="small"
            icon={<FormOutlined />}
            disabled={!isFlowMode || !formHtml}
            onClick={openPreview}
          >
            预览表单
          </Button>
          <Button
            type="text" size="small"
            icon={<PlusOutlined />}
            onClick={handleNewSession}
            disabled={!canChat}
          >
            新增会话
          </Button>
        </div>
      </div>

      {/* 会话列表 */}
      <div className="qa-sidebar-sessions">
        {!isFlowMode && (
          <div className="qa-sidebar-hint">
            机器人「{selectedBot?.name || '—'}」专属会话
          </div>
        )}
        {isFlowMode ? (
          flowSessions.length === 0 ? (
            <div className="qa-sidebar-empty">
              暂无会话，点击「新增会话」开始
            </div>
          ) : (
            flowSessions.map(s => (
              <div
                key={s.id}
                className={`qa-session-item ${s.id === sessionId ? 'active' : ''}`}
                onClick={() => openSession(s.id)}
              >
                <MessageOutlined className="qa-session-icon" />
                <span className="qa-session-title">{s.title || '新对话'}</span>
                <span className="qa-session-time">
                  {s.last_message_at ? dayjs(s.last_message_at).format('MM-DD HH:mm') : ''}
                </span>
              </div>
            ))
          )
        ) : (
          sessionId ? (
            <div
              className={`qa-session-item active`}
            >
              <MessageOutlined className="qa-session-icon" />
              <span className="qa-session-title">智能问答</span>
            </div>
          ) : (
            <div className="qa-sidebar-empty">
              暂无会话，点击「新增会话」开始
            </div>
          )
        )}
      </div>
    </div>
  )

  // ==================== Chat View ====================
  return (
    <div className="animate-fade-in qa-page">
      <div className="qa-chat-container">
        {/* 左侧面板 */}
        {sidebarOpen && renderSidebar()}

        {/* 右侧主聊天区 */}
        <div className="qa-chat-main">
          {/* Header */}
          <div className="qa-chat-header">
            {/* 机器人下拉框在最左上角 */}
            <RobotOutlined style={{ fontSize: 18, color: '#1677ff', flexShrink: 0 }} />
            <Select
              value={selectedBot?.id}
              loading={botsLoading}
              onChange={(v) => handleSelectBot(v)}
              placeholder="请选择机器人"
              style={{ width: 180, marginLeft: 8 }}
              size="small"
              options={bots.map(bot => ({ label: bot.name, value: bot.id }))}
              notFoundContent={botsLoading ? <Spin size="small" /> : '暂无已发布机器人'}
            />
            <Divider type="vertical" style={{ margin: '0 8px' }} />
            <span style={{ fontSize: 12, color: '#999', flex: 1 }}>
              {isFlowMode
                ? `${flow?.form_name || flow?.name || '流程'} · 进度 ${record?.progress || 0}%`
                : '多模态问答'}
            </span>
            <Button
              type="text" size="small"
              icon={<MenuOutlined />}
              title={sidebarOpen ? '收起会话列表' : '展开会话列表'}
              onClick={() => setSidebarOpen(v => !v)}
            />
          </div>

          {/* Messages */}
          <div className="qa-chat-messages">
            {!canChat ? (
              <div className="qa-chat-empty">
                <RobotOutlined style={{ fontSize: 40, color: '#d9d9d9', marginBottom: 12 }} />
                <div style={{ color: '#666' }}>
                  {botsLoading ? '正在加载机器人…' : (bots.length === 0 ? '暂无已发布机器人' : '选择左侧流程或机器人开始咨询')}
                </div>
              </div>
            ) : messages.length === 0 ? (
              <div className="qa-chat-empty">
                <RobotOutlined style={{ fontSize: 40, color: '#d9d9d9', marginBottom: 12 }} />
                <div style={{ color: '#666', marginBottom: 4 }}>{emptyHint}</div>
                <div style={{ color: '#999', fontSize: 12 }}>
                  {isFlowMode
                    ? '对话中可自动填写表单，点击「预览表单」查看'
                    : '支持文字、图片、文件等多种提问方式'}
                </div>
              </div>
            ) : (
              <>
                {messages.map((msg, i) => (
                  <div key={i} className={`qa-msg ${msg.role === 'user' ? 'user' : 'bot'}`}>
                    <div className="qa-msg-avatar">{msg.role === 'user' ? '👤' : <RobotOutlined />}</div>
                    <div className="qa-msg-body">
                      {msg.streaming && !msg.content ? (
                        <Spin size="small" />
                      ) : (
                        <div className="qa-msg-content">
                          {msg.content}
                          {msg.streaming && <span className="qa-msg-cursor">▍</span>}
                        </div>
                      )}
                      {msg.filled > 0 && (
                        <div className="qa-msg-filled">
                          ✅ 已自动填入 {msg.filled} 个信息项
                          {typeof msg.progress === 'number' && <em>，进度 {msg.progress}%</em>}
                        </div>
                      )}
                      <div className="qa-msg-time">{msg.time}</div>
                    </div>
                  </div>
                ))}
                <div ref={msgEndRef} />
              </>
            )}
          </div>

          {/* Input area */}
          <div className="qa-input-area">
            <Upload
              accept="image/*,.pdf,.doc,.docx"
              showUploadList={false}
              disabled={!canChat}
              beforeUpload={(f) => { handleUpload(f); return false }}
            >
              <Button type="text" icon={<PaperClipOutlined />} size="small" title="上传文件" disabled={!canChat} />
            </Upload>
            <TextArea
              value={input}
              onChange={e => setInput(e.target.value)}
              onPressEnter={(e) => { if (!e.shiftKey) { e.preventDefault(); handleSend() } }}
              placeholder={!canChat
                ? '请在左侧选择填报流程或机器人'
                : (isFlowMode ? '输入要填写的内容或咨询的问题（Enter 发送 / Shift+Enter 换行）' : '输入您的问题，例如：年报什么时候截止')}
              disabled={!canChat}
              autoSize={{ minRows: 2, maxRows: 5 }}
              style={{ flex: 1 }}
            />
            <Button
              type="primary"
              icon={<SendOutlined />}
              onClick={handleSend}
              loading={loading}
              disabled={!canChat || !input.trim()}
            >
              发送
            </Button>
          </div>
        </div>
      </div>

      {/* 预览表单弹窗 */}
      <Modal
        open={previewOpen}
        title={
          <Space>
            <FormOutlined />
            <span>{flow?.form_name || flow?.name || '表单预览'}</span>
            {record && <Tag color="blue">进度 {record.progress || 0}%</Tag>}
          </Space>
        }
        footer={null}
        width={920}
        bodyStyle={{ padding: '8px' }}
        onCancel={() => setPreviewOpen(false)}
        destroyOnClose
      >
        {formHtml ? (
          <div className="qa-preview-wrap">
            <iframe
              ref={previewIframeRef}
              title="qa-form-preview"
              className="qa-preview-frame"
              sandbox="allow-scripts allow-same-origin allow-forms allow-modals"
              srcDoc={formHtml}
              onload={(e) => {
                const win = e.target.contentWindow
                if (!win) return
                try {
                  const s = win.document.createElement('script')
                  s.textContent = `
                    // 预览模式：清除所有必填标记，让校验脚本永远通过
                    document.querySelectorAll('[data-required]').forEach(function(el){
                      el.removeAttribute('data-required');
                    });
                    // 隐藏必填星号和"必填" Tag，视觉上不再提示
                    document.querySelectorAll('[data-required] label').forEach(function(lab){
                      lab.innerHTML = lab.innerHTML.replace(/\\s*\\*/g,'').replace(/\\s*\\*\\s*$/,'');
                    });
                  `
                  win.document.head?.appendChild(s) || win.document.documentElement.appendChild(s)
                } catch (err) {
                  console.warn('预览模式禁用必填标记失败', err)
                }
              }}
            />
          </div>
        ) : (
          <Empty description="暂无表单预览" />
        )}
      </Modal>
    </div>
  )
}
