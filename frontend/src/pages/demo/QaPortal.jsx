import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Button, Input, Select, Tooltip, Upload, Empty, Spin, Tag, message, Popconfirm,
} from 'antd'
import {
  RobotOutlined, SendOutlined, PlusOutlined, DeleteOutlined, PaperClipOutlined,
  ThunderboltOutlined, ToolOutlined, FileTextOutlined, MessageOutlined,
  CustomerServiceOutlined, EditOutlined, CopyOutlined, ReloadOutlined,
} from '@ant-design/icons'
import dayjs from 'dayjs'
import { useAuth } from '../../context'
import apiClient from '../../services/api'
import { copyText } from '../../utils/clipboard'
import GovShell from './GovShell'
import './QaPortal.css'

const { TextArea } = Input
const { Option } = Select

const SUGGESTIONS = [
  '我有哪些年度报告还没填完？',
  '帮我对比各年度填报进度',
  '哪些必填项还没有填写？',
  '总结一下最新年度报告的填报情况',
]

const newId = () => `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
const nowTime = () => dayjs().format('HH:mm:ss')
const patchById = (list, id, updater) => (list || []).map(m => (m.id === id ? updater(m) : m))

const safeJson = (text) => {
  if (!text) return null
  const marker = 'FIELD_FILLS_JSON:'
  const idx = text.lastIndexOf(marker)
  if (idx < 0) return null
  try {
    return JSON.parse(text.slice(idx + marker.length).trim().replace(/```/g, ''))
  } catch {
    return null
  }
}

/** 流式输出过程中屏蔽结构化同步指令，避免用户看到 JSON 指令行 */
const stripSyncLines = (text) => {
  const s = String(text || '')
  const idx = s.search(/(?:PLATFORM_SYNC_JSON|FIELD_FILLS_JSON)\s*:/)
  return idx >= 0 ? s.slice(0, idx).trimEnd() : s
}

/** 人工客服演示回复：转人工后由人工接管后续消息，不再调用智能问答接口 */
const humanReply = (question) => {
  const q = String(question || '')
  if (/进度|截止|什么时候|何时|状态/.test(q)) {
    return '您好，人工客服已收到您的问题，正在核查您名下年度报告的最新状态，请稍候，我们会尽快回复具体进度。'
  }
  if (/字段|怎么填|口径|必填/.test(q)) {
    return '您好，关于字段填报口径的问题已记录，人工客服将结合您已填数据核实后回复，请您稍等。'
  }
  return '您好，人工客服已收到您的问题，正在核实相关信息，请稍候几分钟，我们会尽快答复您。'
}

/** 内部上下文加载 / 提示词注入步骤不对用户展示（兼容历史会话残留数据） */
const visibleSteps = (steps) => (steps || []).filter(
  (s) => !/读取年度报告与表单信息项|系统提示词注入|ctx-load/.test(s.name || ''))

export default function QaPortal() {
  const nav = useNavigate()
  const { user, logout } = useAuth()

  const [bots, setBots] = useState([])
  const [botId, setBotId] = useState(null)
  const [sessions, setSessions] = useState([])
  const [sessionId, setSessionId] = useState(null)
  const [reports, setReports] = useState([])
  const [reportId, setReportId] = useState(null)
  const [chatList, setChatList] = useState([])
  const [input, setInput] = useState('')
  const [pendingFile, setPendingFile] = useState(null)
  const [loading, setLoading] = useState(false)
  const [booting, setBooting] = useState(true)
  const [pageHeight, setPageHeight] = useState(620)
  const [humanMode, setHumanMode] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [editText, setEditText] = useState('')

  const pageRef = useRef(null)
  const chatBodyRef = useRef(null)
  const fileRef = useRef(null)

  const selectedBot = useMemo(() => bots.find(b => b.id === botId) || null, [bots, botId])
  const selectedReport = useMemo(() => reports.find(r => r.id === reportId) || null, [reports, reportId])

  const loadSessions = useCallback(async (id = botId) => {
    try {
      const res = await apiClient.getSessions(id || undefined)
      setSessions(res.data || [])
    } catch {
      setSessions([])
    }
  }, [botId])

  useEffect(() => {
    let alive = true
    const boot = async () => {
      try {
        const [botRes, reportRes] = await Promise.all([
          apiClient.getBotsPublished(),
          apiClient.listAnnualReports(),
        ])
        if (!alive) return
        const bs = botRes.data || []
        setBots(bs)
        setReports(reportRes.data || [])
        if (bs.length) setBotId(bs[0].id)
      } catch {
        // 空列表时页面仍可展示
      } finally {
        if (alive) setBooting(false)
      }
    }
    boot()
    return () => { alive = false }
  }, [])

  useEffect(() => {
    if (botId) loadSessions(botId)
    setSessionId(null)
    setChatList([])
    setEditingId(null)
  }, [botId, loadSessions])

  useLayoutEffect(() => {
    const measure = () => {
      if (!pageRef.current) return
      const top = pageRef.current.getBoundingClientRect().top
      setPageHeight(Math.max(460, Math.floor(window.innerHeight - Math.max(top, 12) - 28)))
    }
    measure()
    window.addEventListener('resize', measure)
    return () => window.removeEventListener('resize', measure)
  }, [booting])

  useEffect(() => {
    if (chatBodyRef.current) chatBodyRef.current.scrollTop = chatBodyRef.current.scrollHeight
  }, [chatList])

  const openSession = async (sid) => {
    setSessionId(sid)
    setEditingId(null)
    try {
      const res = await apiClient.getMessages(sid)
      const raw = res.data || []
      const stamp = Date.now()
      setChatList(raw.map((m, idx) => ({
        ...m,
        id: `hist-${stamp}-${idx}`,
        content: m.content || '',
        time: m.created_at ? dayjs(m.created_at).format('HH:mm:ss') : '',
        question: m.role === 'assistant' && raw[idx - 1]?.role === 'user'
          ? (raw[idx - 1].content || '')
          : undefined,
      })))
    } catch {
      setChatList([])
    }
  }

  const createSession = async () => {
    if (!botId) return
    try {
      const res = await apiClient.createQaSession({ bot_id: botId, title: '智能问答' })
      setSessionId(res.data.id)
      setChatList([])
      await loadSessions()
    } catch {
      setChatList([])
    }
  }

  const removeSession = async (sid, e) => {
    e.stopPropagation()
    try {
      await apiClient.deleteQaSession(sid)
      if (sid === sessionId) { setSessionId(null); setChatList([]) }
      await loadSessions()
    } catch { /* ignore */ }
  }

  const applyFieldFills = async (payload, answer) => {
    const parsed = payload || safeJson(answer)
    const target = reports.find(r => r.id === Number(parsed?.report_id))
      || (reportId ? selectedReport : null)
    const values = parsed?.values || {}
    if (!target?.record_id || !Object.keys(values).length) return false
    try {
      const recRes = await apiClient.getRecord(target.record_id)
      const current = recRes.data?.data || {}
      await apiClient.saveRecord(target.record_id, { ...current, ...values })
      return true
    } catch {
      return false
    }
  }

  const toggleHumanMode = () => {
    const next = !humanMode
    setHumanMode(next)
    setEditingId(null)
    setChatList(prev => [...prev, {
      id: newId(), role: 'system', time: nowTime(),
      content: next
        ? '已为您转接人工客服（工号 9527），后续消息将由人工客服回复。'
        : '人工服务已结束，已恢复智能问答。',
    }])
  }

  const clearMessages = async () => {
    if (loading) return
    const oldSid = sessionId
    setChatList([])
    setSessionId(null)
    setEditingId(null)
    if (oldSid) {
      try { await apiClient.deleteQaSession(oldSid) } catch { /* ignore */ }
      loadSessions()
    }
  }

  const handleCopy = async (text, label) => {
    const ok = await copyText(text)
    message[ok ? 'success' : 'error'](ok ? `${label}已复制` : '复制失败，请手动选择文本')
  }

  /** 按消息 id 定位流式回答，避免用“最后一条”导致重新回答时改错消息 */
  const runAnswer = async ({ sid, question, fileId, answerId }) => {
    setLoading(true)
    let filledCount = 0
    try {
      await apiClient.qaChatStream({
        session_id: sid,
        question,
        file_id: fileId || '',
        report_id: reportId || undefined,
        context: {
          report_id: reportId || undefined,
          status: selectedReport?.status,
          progress: selectedReport?.progress,
        },
      }, {
        onEvent: (ev) => {
          if (ev.type === 'session') return
          if (ev.type === 'context_sync') {
            const applied = ev.applied || {}
            const count = (applied.field_fills || []).length
              + Object.keys(applied.current_filling?.data || {}).length
            apiClient.listAnnualReports().then(res => setReports(res.data || [])).catch(() => {})
            setChatList(prev => patchById(prev, answerId, m => ({
              ...m,
              steps: [...(m.steps || []), {
                kind: 'sync', name: '平台状态同步', status: 'done',
                result: count ? `已同步 ${count} 项到平台` : '平台状态已对齐',
              }],
              applied: count ? { count } : null,
            })))
            return
          }
          setChatList(prev => patchById(prev, answerId, (m) => {
            if (ev.type === 'thinking') {
              return { ...m, thinking: (m.thinking || '') + (ev.content || '') }
            }
            if (ev.type === 'tool_start' || ev.type === 'tool_result') {
              const step = ev.type === 'tool_start'
                ? { kind: 'tool', name: ev.name || '工具调用', status: 'running', args: ev.arguments }
                : { kind: 'tool', name: ev.name || '工具调用', status: 'done', result: ev.result }
              return { ...m, steps: [...(m.steps || []), step] }
            }
            if (ev.type === 'clarify') {
              return { ...m, content: stripSyncLines((m.content || '') + `\n\n${ev.question || ''}`) }
            }
            return m
          }))
        },
        onDelta: (delta) => setChatList(prev => patchById(prev, answerId, m => ({
          ...m, content: stripSyncLines((m.content || '') + delta), streaming: true,
        }))),
        onDone: async (payload) => {
          const answer = stripSyncLines(payload?.answer || '')
          const sync = payload?.context_sync || {}
          filledCount = (sync.field_fills || []).length
            + Object.keys(sync.current_filling?.data || {}).length
          setChatList(prev => patchById(prev, answerId, m => ({
            ...m, content: answer || '（本次未生成文本回答）', streaming: false, time: nowTime(),
            applied: filledCount ? { count: filledCount } : null,
            fillSaved: filledCount ? `${filledCount} 项已写入平台` : null,
          })))
          if (filledCount) {
            try {
              const res = await apiClient.listAnnualReports()
              setReports(res.data || [])
            } catch { /* ignore */ }
          }
        },
        onError: (err) => setChatList(prev => patchById(prev, answerId, m => ({
          ...m, content: `出错了：${err?.message || err || '请重试'}`, streaming: false,
          time: nowTime(), error: true,
        }))),
      })
    } catch (e) {
      setChatList(prev => patchById(prev, answerId, m => ({
        ...m, content: `出错了：${e?.message || '请重试'}`, streaming: false,
        time: nowTime(), error: true,
      })))
    } finally {
      setLoading(false)
    }
  }

  const assistantIdFor = (userId) => {
    const idx = chatList.findIndex(m => m.id === userId)
    if (idx < 0) return null
    for (let i = idx + 1; i < chatList.length; i++) {
      if (chatList[i].role === 'assistant') return chatList[i].id
    }
    return null
  }

  /** 重新回答：可选新的问题内容，编辑问题后也走这里 */
  const regenerate = async (answerId, nextQuestion) => {
    if (loading || !answerId) return
    const idx = chatList.findIndex(m => m.id === answerId)
    if (idx < 0) return
    let userIdx = -1
    for (let i = idx - 1; i >= 0; i--) {
      if (chatList[i].role === 'user') { userIdx = i; break }
    }
    const userMsg = userIdx >= 0 ? chatList[userIdx] : null
    const q = String(nextQuestion ?? userMsg?.question ?? userMsg?.content ?? '').trim()
    if (!q) { message.warning('请输入问题'); return }
    setEditingId(null)

    if (humanMode) {
      setChatList(prev => prev.map(m => {
        if (m.id === userMsg?.id) return { ...m, content: q, question: q }
        if (m.id === answerId) {
          return { ...m, content: humanReply(q), question: q, time: nowTime(), streaming: false }
        }
        return m
      }))
      return
    }
    if (!botId) { message.warning('请先在聊天左上角选择机器人'); return }

    let sid = sessionId
    if (!sid) {
      try {
        const created = await apiClient.createQaSession({ bot_id: botId, title: q.slice(0, 24) })
        sid = created.data.id
        setSessionId(sid)
        loadSessions()
      } catch {
        message.error('创建会话失败，请重试')
        return
      }
    }

    setChatList(prev => prev.map(m => {
      if (m.id === userMsg?.id) return { ...m, content: q, question: q }
      if (m.id === answerId) {
        return {
          ...m, content: '', thinking: '', steps: [], streaming: true, question: q,
          time: nowTime(), error: false, applied: null, fillSaved: null,
        }
      }
      return m
    }))
    await runAnswer({ sid, question: q, fileId: userMsg?.file_id, answerId })
  }

  const send = async (text = input, fileMeta = pendingFile) => {
    const q = String(text || '').trim()
    if (loading) return
    if (!q && !fileMeta) return
    if (humanMode) {
      setInput('')
      setPendingFile(null)
      setChatList(prev => [
        ...prev,
        {
          id: newId(), role: 'user', time: nowTime(), question: q || fileMeta?.name,
          content: q || '(上传文件)', file: fileMeta?.name, file_id: fileMeta?.file_id,
        },
        {
          id: newId(), role: 'assistant', human: true, time: nowTime(),
          question: q || fileMeta?.name || '请识别上传文件并回答',
          content: humanReply(q || fileMeta?.name),
        },
      ])
      return
    }
    if (!botId) {
      setChatList([{ id: newId(), role: 'assistant', time: nowTime(), content: '请先在聊天左上角选择机器人。' }])
      return
    }

    let sid = sessionId
    if (!sid) {
      try {
        const created = await apiClient.createQaSession({
          bot_id: botId,
          title: (q || fileMeta?.name || '智能问答').slice(0, 24),
        })
        sid = created.data.id
        setSessionId(sid)
        loadSessions()
      } catch {
        setChatList([{ id: newId(), role: 'assistant', time: nowTime(), content: '创建会话失败，请重试。' }])
        return
      }
    }

    setInput('')
    setPendingFile(null)
    setEditingId(null)
    const answerId = newId()
    const question = q || '请识别上传文件并回答'
    setChatList(prev => [
      ...prev,
      {
        id: newId(), role: 'user', time: nowTime(), question,
        content: q || '(上传文件)', file: fileMeta?.name, file_id: fileMeta?.file_id,
      },
      {
        id: answerId, role: 'assistant', question, time: nowTime(),
        content: '', thinking: '', steps: [], streaming: true,
      },
    ])
    await runAnswer({ sid, question, fileId: fileMeta?.file_id, answerId })
  }

  const uploadFile = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      const res = await apiClient.uploadQaFile(file)
      setPendingFile({ name: file.name, file_id: res.data?.file_id })
    } catch {
      setChatList(prev => [...prev, {
        id: newId(), role: 'assistant', time: nowTime(), content: '文件上传失败，请重试。',
      }])
    }
    e.target.value = ''
  }

  const handleLogout = () => { logout(); nav('/login') }

  return (
    <GovShell
      title="郴州AI年报平台"
      titleSub=""
      englishTitle="Chenzhou AI Annual Report Platform"
      user={user}
      onLogout={handleLogout}
      wide
    >
      <div className="qa-portal" ref={pageRef} style={{ height: `${pageHeight}px` }}>
        <aside className="gov-card qa-sessions">
          <div className="qa-sessions-head">
            <b><MessageOutlined /> 会话列表</b>
            <Tooltip title="新建会话">
              <Button size="small" icon={<PlusOutlined />} onClick={createSession} />
            </Tooltip>
          </div>
          <div className="qa-session-list">
            {booting && <div className="qa-loading"><Spin size="small" /> 正在加载会话…</div>}
            {!booting && !sessions.length && (
              <div className="qa-empty-tip">暂无会话，点击右上角「＋」开始咨询</div>
            )}
            {sessions.map(s => (
              <div key={s.id}
                className={`qa-session-item ${s.id === sessionId ? 'active' : ''}`}
                onClick={() => openSession(s.id)}>
                <div className="qa-session-title">{s.title || '智能问答'}</div>
                <div className="qa-session-meta">
                  <span>{s.last_message_at ? dayjs(s.last_message_at).format('MM-DD HH:mm') : ''}</span>
                  <DeleteOutlined onClick={(e) => removeSession(s.id, e)} />
                </div>
              </div>
            ))}
          </div>
          <div className="qa-sessions-foot">当前机器人：{selectedBot?.name || '未选择'}</div>
        </aside>

        <section className="gov-card qa-chat-panel">
          <div className="qa-chat-head">
            <div className="qa-chat-head-left">
              <span className="qa-head-label">机器人</span>
              <Select value={botId} onChange={setBotId} style={{ width: 200 }}
                placeholder="请选择机器人" loading={booting}>
                {bots.map(b => <Option key={b.id} value={b.id}>{b.name}</Option>)}
              </Select>
              <Tag className="gov-tag gold"><RobotOutlined /> {selectedBot?.agent_name || 'Hermes Agent'}</Tag>
            </div>
            <div className="qa-chat-head-right">
              <span className="qa-head-label">咨询报告</span>
              <Select value={reportId ?? '__all__'} style={{ width: 220 }}
                onChange={(v) => setReportId(v === '__all__' ? null : Number(v))}>
                <Option value="__all__">全部年度报告</Option>
                {reports.map(r => (
                  <Option key={r.id} value={r.id}>{r.name}（{r.year}）</Option>
                ))}
              </Select>
              <Tooltip title={humanMode ? '点击结束人工服务，恢复智能问答' : '转接人工客服'}>
                <Button size="small" type={humanMode ? 'primary' : 'default'}
                  icon={<CustomerServiceOutlined />} onClick={toggleHumanMode}>
                  {humanMode ? '人工服务中' : '转人工'}
                </Button>
              </Tooltip>
              <Popconfirm
                title="清空当前聊天消息？"
                description="将删除当前会话及其全部消息，不可恢复"
                okText="清空" okType="danger" cancelText="取消"
                onConfirm={clearMessages}
              >
                <Button size="small" icon={<DeleteOutlined />}
                  disabled={!chatList.length || loading}>清空</Button>
              </Popconfirm>
            </div>
          </div>

          <div className="qa-chat-body" ref={chatBodyRef}>
            {selectedBot?.welcome_message && (
              <div className="qa-welcome">{selectedBot.welcome_message}</div>
            )}
            {!chatList.length && (
              <div className="qa-empty">
                <RobotOutlined />
                <h3>{selectedBot?.name || '年报智能助手'}</h3>
                <p>可以询问全部年度报告的填报进度、字段口径、数据校验，也可以直接告诉我字段值让我帮你填写。</p>
                <div className="qa-suggestions">
                  {SUGGESTIONS.map(s => (
                    <button key={s} onClick={() => send(s)}>{s}</button>
                  ))}
                </div>
              </div>
            )}
            {chatList.map((m) => m.role === 'system' ? (
              <div key={m.id} className="qa-system-msg">{m.content}</div>
            ) : m.role === 'user' && editingId === m.id ? (
              <div key={m.id} className={`qa-msg ${m.role}`}>
                <div className="qa-edit-box">
                  <TextArea
                    rows={2}
                    value={editText}
                    onChange={e => setEditText(e.target.value)}
                    onPressEnter={(e) => {
                      if (!e.shiftKey) {
                        e.preventDefault()
                        regenerate(assistantIdFor(m.id), editText)
                      }
                    }}
                  />
                  <div className="qa-edit-actions">
                    <Button size="small" type="primary"
                      onClick={() => regenerate(assistantIdFor(m.id), editText)}>
                      保存并重新回答
                    </Button>
                    <Button size="small" onClick={() => setEditingId(null)}>取消</Button>
                  </div>
                </div>
              </div>
            ) : (
              <div key={m.id} className={`qa-msg ${m.role}`}>
                {m.role === 'assistant' && (
                  <span className="qa-avatar">
                    {m.human ? <CustomerServiceOutlined /> : <RobotOutlined />}
                  </span>
                )}
                <div className="qa-bubble">
                  {m.human && <div className="qa-human-label">人工客服 · 工号 9527</div>}
                  {m.thinking && (
                    <details className="qa-thinking" open>
                      <summary><ThunderboltOutlined /> 思考过程</summary>
                      <pre>{m.thinking}</pre>
                    </details>
                  )}
                  {!!visibleSteps(m.steps).length && (
                    <div className="qa-steps">
                      {visibleSteps(m.steps).map((s, j) => (
                        <div className={`qa-step ${s.status}`} key={j}>
                          <ToolOutlined />
                          <b>{s.name}</b>
                          <span>{s.status === 'done' ? '已调用' : '调用中…'}</span>
                          {(s.args || s.result) && (
                            <pre>{String(s.result || s.args || '').slice(0, 600)}</pre>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                  {m.file && <div className="qa-msg-file"><PaperClipOutlined /> {m.file}</div>}
                  <div className="qa-content">{m.content || (m.streaming ? '正在思考…' : '')}
                    {m.streaming && <span className="qa-cursor">▍</span>}
                  </div>
                  {!!m.applied?.count && (
                    <div className="qa-fill-result">
                      <FileTextOutlined /> 已从回答中识别 {m.applied.count} 项字段值 · {m.fillSaved || '正在写入报告…'}
                    </div>
                  )}
                  {m.time && (
                    <div className="qa-msg-time">
                      {m.role === 'assistant' ? `回答时间 ${m.time}` : m.time}
                    </div>
                  )}
                  <div className="qa-msg-actions">
                    {m.role === 'user' ? (
                      <>
                        <Tooltip title="编辑问题并重新回答">
                          <Button type="text" size="small" icon={<EditOutlined />}
                            onClick={() => { setEditingId(m.id); setEditText(m.content || '') }} />
                        </Tooltip>
                        <Tooltip title="复制问题">
                          <Button type="text" size="small" icon={<CopyOutlined />}
                            onClick={() => handleCopy(m.content, '问题')} />
                        </Tooltip>
                      </>
                    ) : (
                      <>
                        <Tooltip title="复制回答内容">
                          <Button type="text" size="small" icon={<CopyOutlined />}
                            disabled={m.streaming}
                            onClick={() => handleCopy(m.content, '回答')} />
                        </Tooltip>
                        <Tooltip title="重新回答">
                          <Button type="text" size="small" icon={<ReloadOutlined />}
                            disabled={loading || m.streaming}
                            onClick={() => regenerate(m.id)} />
                        </Tooltip>
                      </>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="qa-chat-input">
            {pendingFile && (
              <div className="qa-file-chip"><PaperClipOutlined /> {pendingFile.name}</div>
            )}
            <div className="qa-input-row">
              <input ref={fileRef} type="file" hidden onChange={uploadFile} />
              <Tooltip title="上传材料">
                <Button icon={<PaperClipOutlined />} onClick={() => fileRef.current?.click()} />
              </Tooltip>
              <TextArea rows={2} value={input} placeholder="询问年报填报问题，或直接告诉我字段值…"
                onChange={e => setInput(e.target.value)}
                onPressEnter={(e) => {
                  if (!e.shiftKey) { e.preventDefault(); send() }
                }} />
              <Button type="primary" icon={<SendOutlined />} loading={loading}
                onClick={() => send()}>发送</Button>
            </div>
            <div className="qa-input-tip">数据范围：当前登录用户的全部年度报告 · 流式思考 / 工具调用 / 最终回答</div>
          </div>
        </section>
      </div>
    </GovShell>
  )
}
