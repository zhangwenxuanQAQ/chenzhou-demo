import React, { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, Input, Tooltip, Spin, message } from 'antd'
import {
  RobotOutlined, CloseOutlined, SendOutlined, ExpandOutlined,
  ThunderboltOutlined, ToolOutlined,
} from '@ant-design/icons'
import apiClient from '../../services/api'
import { DEMO_PASSWORD } from '../../data/enterpriseUsers'
import './QaFloatBall.css'

const { TextArea } = Input

const BALL_SIZE = 56
const PANEL_W = 380
const PANEL_H = 500
const POS_KEY = 'chenzhou-qa-ball-pos'

const QUICK_ASKS = [
  '我有哪些年度报告还没填完？',
  '哪些必填项还没有填写？',
  '年报报送截止时间是什么时候？',
]

const defaultPos = () => ({
  left: Math.max(8, window.innerWidth - BALL_SIZE - 28),
  top: Math.max(8, window.innerHeight - BALL_SIZE - 28),
})

const readPos = () => {
  try {
    const raw = JSON.parse(localStorage.getItem(POS_KEY) || 'null')
    if (raw && Number.isFinite(raw.left) && Number.isFinite(raw.top)) return raw
  } catch { /* ignore */ }
  return defaultPos()
}

const clampPos = (p) => ({
  left: Math.max(4, Math.min(p.left, window.innerWidth - BALL_SIZE - 4)),
  top: Math.max(4, Math.min(p.top, window.innerHeight - BALL_SIZE - 4)),
})

const updateLast = (list, updater) => {
  if (!list.length) return list
  const next = [...list]
  next[next.length - 1] = updater(next[next.length - 1])
  return next
}

/** 去掉 Hermes 可能附带的结构化回填 / 同步指令块 */
const cleanAnswer = (text) => {
  if (!text) return ''
  const idx = text.search(/(?:PLATFORM_SYNC_JSON|FIELD_FILLS_JSON)\s*:/)
  return (idx >= 0 ? text.slice(0, idx) : text).trim()
}

/**
 * 功能首页右下角的智能问答悬浮球。
 * - 鼠标按下拖动即可移动，位置写入 localStorage，刷新后保持；
 * - 单击（未拖动）展开/收起轻量 Hermes 流式问答面板；
 * - 数据范围沿用 /api/qa/chat/stream，后端按当前登录用户隔离年度报告。
 */
export default function QaFloatBall() {
  const nav = useNavigate()
  const [pos, setPos] = useState(readPos)
  const [open, setOpen] = useState(false)
  const [viewport, setViewport] = useState({ w: window.innerWidth, h: window.innerHeight })
  const [botId, setBotId] = useState(null)
  const [sessionId, setSessionId] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [booting, setBooting] = useState(false)

  const dragRef = useRef(null)
  const bodyRef = useRef(null)

  // 窗口尺寸变化：重新计算面板位置并把悬浮球约束回可视区
  useEffect(() => {
    const onResize = () => {
      setViewport({ w: window.innerWidth, h: window.innerHeight })
      setPos(p => clampPos(p))
    }
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  // 展开面板时确保有可用的 Hermes 机器人
  useEffect(() => {
    if (!open || botId) return
    let alive = true
    setBooting(true)
    apiClient.getBotsPublished()
      .then(res => {
        if (!alive) return
        const list = res.data || []
        if (list.length) {
          setBotId(list[0].id)
        } else {
          setMessages(prev => [...prev, {
            role: 'assistant',
            content: '当前未发布可用的问答机器人，请先在管理端配置 Hermes 机器人。',
          }])
        }
      })
      .catch(() => {
        if (alive) setMessages(prev => [...prev, {
          role: 'assistant', content: '机器人列表加载失败，请检查后端服务是否正常。',
        }])
      })
      .finally(() => { if (alive) setBooting(false) })
    return () => { alive = false }
  }, [open, botId])

  useEffect(() => {
    if (bodyRef.current) bodyRef.current.scrollTop = bodyRef.current.scrollHeight
  }, [messages, open])

  // ── 鼠标拖动（mousedown → mousemove → mouseup）──
  const onMouseDown = (e) => {
    if (e.button !== 0) return
    e.preventDefault()
    dragRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      origin: { ...pos },
      moved: false,
      last: { ...pos },
    }
  }

  useEffect(() => {
    const onMove = (e) => {
      const d = dragRef.current
      if (!d) return
      const dx = e.clientX - d.startX
      const dy = e.clientY - d.startY
      if (Math.abs(dx) > 4 || Math.abs(dy) > 4) d.moved = true
      if (!d.moved) return
      const next = clampPos({ left: d.origin.left + dx, top: d.origin.top + dy })
      d.last = next
      setPos(next)
    }
    const onUp = () => {
      const d = dragRef.current
      if (!d) return
      dragRef.current = null
      if (d.moved) {
        try { localStorage.setItem(POS_KEY, JSON.stringify(d.last)) } catch { /* ignore */ }
      } else {
        setOpen(v => !v)
      }
    }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [])

  // 面板贴在悬浮球左上方，空间不足时自动翻到下方 / 右侧
  const panelStyle = (() => {
    const w = viewport.w
    const h = viewport.h
    const height = Math.min(PANEL_H, Math.max(320, h - 16))
    let left = pos.left + BALL_SIZE - PANEL_W
    left = Math.max(8, Math.min(left, w - PANEL_W - 8))
    let top = pos.top - height - 10
    if (top < 8) top = Math.min(pos.top + BALL_SIZE + 10, h - height - 8)
    top = Math.max(8, top)
    return { left, top, width: PANEL_W, height }
  })()

  const send = async (text = input) => {
    const q = String(text || '').trim()
    if (loading || !q) return
    if (!botId) { message.warning('正在初始化问答机器人，请稍候'); return }

    let sid = sessionId
    if (!sid) {
      const cachedUserRaw = localStorage.getItem('user') || localStorage.getItem('chenzhou-last-identity')
      const sessionPayload = { bot_id: botId, title: '悬浮球智能问答' }
      try {
        const created = await apiClient.createQaSession(sessionPayload)
        sid = created.data.id
        setSessionId(sid)
      } catch (err) {
        // 兼容旧登录态：本地演示卡里的 Key 可能与服务端不一致，用主体账号重新登录修复
        try {
          const cached = JSON.parse(cachedUserRaw || 'null')
          const account = cached?.unifiedCreditCode || cached?.username || cached?.regNo
          if (account) {
            const login = await apiClient.login({ username: account, password: DEMO_PASSWORD })
            const freshKey = login?.data?.api_key
            if (freshKey) {
              localStorage.setItem('apiKey', freshKey)
              localStorage.setItem('user', JSON.stringify({
                ...(cached || {}), ...(login.data || {}), apiKey: freshKey, role: 'user',
              }))
              const created = await apiClient.createQaSession(sessionPayload)
              sid = created.data.id
              setSessionId(sid)
            }
          }
        } catch { /* ignore */ }
        if (!sid) {
          message.error('创建问答会话失败，请重试')
          return
        }
      }
    }

    setInput('')
    setMessages(prev => [
      ...prev,
      { role: 'user', content: q },
      { role: 'assistant', content: '', thinking: '', steps: [], streaming: true },
    ])
    setLoading(true)

    try {
      await apiClient.qaChatStream({ session_id: sid, question: q }, {
        onEvent: (ev) => {
          if (!ev || ev.type === 'session') return
          setMessages(prev => updateLast(prev, m => {
            if (ev.type === 'thinking') {
              return { ...m, thinking: (m.thinking || '') + (ev.content || '') }
            }
            if (ev.type === 'tool_start' || ev.type === 'tool_result') {
              const step = ev.type === 'tool_start'
                ? { name: ev.name || '工具调用', status: 'running', text: ev.arguments }
                : { name: ev.name || '工具调用', status: 'done', text: ev.result }
              return { ...m, steps: [...(m.steps || []), step] }
            }
            if (ev.type === 'clarify') {
              return { ...m, content: (m.content || '') + `\n\n${ev.question || ''}` }
            }
            return m
          }))
        },
        onDelta: (delta) => setMessages(prev => updateLast(prev, m => ({
          ...m, content: cleanAnswer((m.content || '') + delta), streaming: true,
        }))),
        onDone: (payload) => setMessages(prev => updateLast(prev, m => ({
          ...m,
          content: cleanAnswer(payload?.answer) || m.content || '（本次未生成文本回答）',
          streaming: false,
        }))),
        onError: (err) => setMessages(prev => updateLast(prev, m => ({
          ...m, content: `出错了：${err?.message || err || '请重试'}`, streaming: false, error: true,
        }))),
      })
    } catch (e) {
      setMessages(prev => updateLast(prev, m => ({
        ...m, content: `出错了：${e?.message || '请重试'}`, streaming: false, error: true,
      })))
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <div
        className="qa-ball"
        style={{ left: pos.left, top: pos.top }}
        onMouseDown={onMouseDown}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            setOpen(v => !v)
          }
        }}
        title="单击打开智能问答，按住可拖动位置"
        role="button"
        tabIndex={0}
      >
        <RobotOutlined />
        {!open && <span className="qa-ball-badge">AI</span>}
      </div>

      {open && (
        <div className="qa-ball-panel" style={panelStyle}>
          <div className="qa-ball-head">
            <span className="qa-ball-head-title"><RobotOutlined /> 年报智能助手</span>
            <div className="qa-ball-head-actions">
              <Tooltip title="打开完整智能问答">
                <Button type="text" size="small" icon={<ExpandOutlined />}
                  onClick={() => nav('/u/qa')} />
              </Tooltip>
              <Button type="text" size="small" icon={<CloseOutlined />}
                onClick={() => setOpen(false)} />
            </div>
          </div>

          <div className="qa-ball-body" ref={bodyRef}>
            {booting && <div className="qa-ball-tip"><Spin size="small" /> 正在连接 Hermes 助手…</div>}
            {!booting && !messages.length && (
              <div className="qa-ball-welcome">
                <span className="qa-ball-welcome-icon"><RobotOutlined /></span>
                <h4>您好，我是年报智能助手</h4>
                <p>可咨询填报口径、字段含义，也可询问本人年度报告的填报进度。</p>
                <div className="qa-ball-quick">
                  {QUICK_ASKS.map(q => (
                    <button key={q} onClick={() => send(q)}>{q}</button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`qa-ball-msg ${m.role}`}>
                {m.role === 'assistant' && <span className="qa-ball-avatar"><RobotOutlined /></span>}
                <div className="qa-ball-bubble">
                  {!!m.thinking && (
                    <details className="qa-ball-thinking">
                      <summary><ThunderboltOutlined /> 思考过程</summary>
                      <pre>{m.thinking}</pre>
                    </details>
                  )}
                  {!!m.steps?.length && (
                    <div className="qa-ball-steps">
                      {m.steps.map((s, j) => (
                        <div key={j} className={`qa-ball-step ${s.status}`}>
                          <ToolOutlined /> <b>{s.name}</b>
                          <span>{s.status === 'done' ? '已调用' : '调用中…'}</span>
                          {!!s.text && <pre>{String(s.text).slice(0, 400)}</pre>}
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="qa-ball-content">
                    {m.content || (m.streaming ? '正在思考…' : '')}
                    {m.streaming && <span className="qa-ball-cursor">▍</span>}
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="qa-ball-input">
            <TextArea
              rows={2}
              value={input}
              placeholder="询问年报填报问题…"
              onChange={e => setInput(e.target.value)}
              onPressEnter={(e) => {
                if (!e.shiftKey) { e.preventDefault(); send() }
              }}
            />
            <Button type="primary" icon={<SendOutlined />} loading={loading}
              onClick={() => send()}>发送</Button>
          </div>
          <div className="qa-ball-foot">数据范围：当前登录用户的全部年度报告 · 悬浮球可拖动</div>
        </div>
      )}
    </>
  )
}
