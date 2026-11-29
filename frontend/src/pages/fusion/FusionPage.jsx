import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Card, Row, Col, Input, Button, Space, Select, Tag, Table, Modal,
  message, Typography, Alert, Tooltip,
} from 'antd'
import {
  SendOutlined, ReloadOutlined, DatabaseOutlined, FormOutlined, MessageOutlined,
} from '@ant-design/icons'
import { apiClient } from '../../services/api'
import GovShell from '../demo/GovShell'
import './fusion.css'

const { Paragraph, Text } = Typography

// 模板字段 options 可能是字符串数组，统一成 {label,value}
const normOptions = (opts) => (opts || []).map(o => (typeof o === 'string' ? { label: o, value: o } : o))

function stripSync(text) {
  const s = String(text || '')
  const i = s.search(/(?:PLATFORM_SYNC_JSON|FIELD_FILLS_JSON)\s*:/)
  return i >= 0 ? s.slice(0, i).trimEnd() : s
}

const STATUS_META = {
  success: { label: '成功', cls: 'ok' },
  timeout: { label: '超时', cls: 'warn' },
  unauthorized: { label: '无授权', cls: 'bad' },
}

function StatusDot({ value }) {
  const meta = STATUS_META[value] || { label: value || '—', cls: 'idle' }
  return (
    <span className={`fusion-status ${meta.cls}`}>
      <i />{meta.label}
    </span>
  )
}

function FusionContent() {
  const [report, setReport] = useState(null)
  const [record, setRecord] = useState(null)
  const [fields, setFields] = useState([])
  const [viewFields, setViewFields] = useState([])
  const [values, setValues] = useState({})
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const [sources, setSources] = useState([])
  const [mode, setMode] = useState('success')
  const [calls, setCalls] = useState([])
  const [suggestions, setSuggestions] = useState([])
  const [trace, setTrace] = useState('')
  const [pendingFill, setPendingFill] = useState(null)
  const [flash, setFlash] = useState('')
  const [fetching, setFetching] = useState(false)

  const loadSources = useCallback(async () => {
    try {
      const [s, sug] = await Promise.all([
        apiClient.listIntegrationSources(), apiClient.integrationSuggestions({}),
      ])
      setSources(s.data || [])
      setSuggestions(sug.data?.items || [])
    } catch { message.error('取数来源加载失败') }
  }, [])

  const loadRecord = useCallback(async () => {
    try {
      const res = await apiClient.listAnnualReports()
      const list = res.data || []
      const target = list.find(r => r.record_id) || list[0]
      if (!target?.record_id) { message.warning('没有可用的年报填报记录'); return }
      setReport(target)
      const [rec, ver] = await Promise.all([
        apiClient.getRecord(target.record_id), apiClient.getVersion(target.template_id),
      ])
      setRecord(rec.data)
      const data = rec.data?.data || {}
      const versions = ver.data || []
      const version = versions.find(v => v.is_published) || versions[versions.length - 1] || {}
      const vf = (version.fields || []).filter(f => (f.field_type || f.type) !== 'step' && f.code !== 'step')
      const filled = vf.filter(f => data[f.code] !== undefined && data[f.code] !== '')
      const rest = vf.filter(f => !(data[f.code] !== undefined && data[f.code] !== ''))
      setFields(vf)
      // 已由多源归集预填的字段优先展示，便于演示"取数即入表"
      setViewFields([...filled, ...rest])
      setValues(prev => ({ ...data, ...prev }))
    } catch { message.error('填报记录加载失败') }
  }, [])

  useEffect(() => { loadRecord(); loadSources() }, [loadRecord, loadSources])

  // 回填后自动定位到该字段，并短暂高亮，便于演示"答复直接落入表单"
  useEffect(() => {
    if (!flash) return
    const box = document.querySelector('.fusion-page .fusion-form')
    const el = document.querySelector(`.fusion-page .fusion-field[data-code="${flash}"]`)
    if (box && el) {
      const delta = el.getBoundingClientRect().top - box.getBoundingClientRect().top
      if (delta < 0 || delta > box.clientHeight - 80) box.scrollTop += delta - 40
    }
    const t = setTimeout(() => setFlash(''), 2400)
    return () => clearTimeout(t)
  }, [flash])

  const filledCount = useMemo(
    () => fields.filter(f => values[f.code] !== undefined && values[f.code] !== '').length,
    [fields, values],
  )
  const progress = fields.length ? Math.round(filledCount / fields.length * 100) : 0

  const save = async () => {
    if (!record) return
    await apiClient.saveRecord(record.id, { data: values, progress, status: 'filling' })
    message.success('已保存到云端草稿')
  }

  const applyFill = (code, value, source) => {
    setValues(prev => ({ ...prev, [code]: value, [`${code}__source`]: source }))
    setFlash(code)
  }

  const doFill = (item) => {
    if (item.level === 'warn') { setPendingFill(item); return }
    applyFill(item.code || item.field, item.suggested, item.source_label)
    message.success(`已填入 ${item.field}`)
  }

  const fetchData = async () => {
    setFetching(true)
    try {
      const res = await apiClient.fetchIntegrationSources({
        source_codes: sources.map(s => s.code), mode, entity_id: report?.credit_code || 'DEMO-CZ-0001',
      })
      setTrace(res.data.trace_id)
      const c = await apiClient.listIntegrationCalls({ trace_id: res.data.trace_id })
      setCalls(c.data || [])
      message.success(mode === 'success' ? '取数完成' : `接口${mode === 'timeout' ? '超时' : '无授权'}，已按降级策略处理`)
    } catch { message.error('取数失败') } finally { setFetching(false) }
  }

  const patchLast = (patch) => setMessages(prev => {
    if (!prev.length) return prev
    const p = [...prev]
    p[p.length - 1] = { ...p[p.length - 1], ...patch }
    return p
  })

  const send = async (preset) => {
    const q = String(preset ?? question).trim()
    if (!q || !record || chatLoading) return
    setQuestion('')
    setMessages(prev => [
      ...prev,
      { role: 'user', content: q },
      { role: 'assistant', content: '', reason: '', streaming: true },
    ])
    setChatLoading(true)
    try {
      await apiClient.fillingChatStream({
        record_id: record.id,
        question: `${q}（当前字段上下文：${JSON.stringify(values).slice(0, 1200)}）`,
        context: { data: values, progress: report?.progress, status: report?.status, step: values.step },
        report_id: report?.id,
      }, {
        onEvent: (ev) => {
          if (ev.type === 'context_sync' && ev.applied) {
            const data = ev.applied.current_filling?.data || {}
            Object.entries(data).forEach(([k, v]) => applyFill(k, v, '智能问答'))
          }
        },
        // 思考过程单独收进气泡上方的小字，不混进正文
        onReason: (txt) => setMessages(prev => {
          if (!prev.length) return prev
          const p = [...prev]
          const last = p[p.length - 1]
          p[p.length - 1] = { ...last, reason: ((last.reason || '') + txt).slice(-240) }
          return p
        }),
        onDelta: (delta) => setMessages(prev => {
          if (!prev.length) return prev
          const p = [...prev]
          const last = p[p.length - 1]
          p[p.length - 1] = { ...last, content: stripSync((last.content || '') + delta), streaming: true }
          return p
        }),
        onDone: (payload) => {
          const fills = payload?.field_fills || []
          fills.forEach(f => f?.code && applyFill(f.code, f.value, '智能问答'))
          const text = stripSync(payload?.answer || '')
          setMessages(prev => {
            if (!prev.length) return prev
            const p = [...prev]
            const last = p[p.length - 1]
            p[p.length - 1] = {
              role: 'assistant',
              content: text || last.content || '已根据当前表单给出处理建议，可继续追问具体字段。',
              reason: last.reason || '',
              streaming: false,
            }
            return p
          })
        },
        onError: (err) => patchLast({
          role: 'assistant', content: `答复生成失败：${err?.message || '未知错误'}`, error: true, streaming: false,
        }),
      })
    } catch (err) {
      // 网络/鉴权失败也必须收尾，不能让气泡一直停在"正在思考"
      patchLast({
        role: 'assistant',
        content: `请求失败：${err?.message || '网络异常'}，请稍后重试。`,
        error: true, streaming: false,
      })
    } finally { setChatLoading(false) }
  }

  const formCard = (
    <Card
      className="fusion-card"
      size="small"
      title={<span className="fusion-card-title"><FormOutlined /> 向导表单</span>}
      extra={<Button size="small" type="primary" onClick={save}>保存草稿</Button>}
    >
      <div className="fusion-form">
        <Row gutter={[10, 8]}>
          {(viewFields.length ? viewFields : fields.slice(0, 20)).map(f => (
            <Col span={12} key={f.code}>
              <div
                className={`fusion-field${f.required ? ' required' : ''}${flash === f.code ? ' fusion-field-flash' : ''}`}
                data-code={f.code}
              >
                <label title={f.name || f.code}>
                  {f.name || f.code}
                  {!!f.required && <span className="fusion-required"> *</span>}
                </label>
                {f.field_type === 'select' && (f.options || []).length ? (
                  <Select size="small" style={{ width: '100%' }} value={values[f.code] ?? undefined}
                    placeholder="请选择" options={normOptions(f.options)}
                    onChange={v => setValues(prev => ({ ...prev, [f.code]: v }))} />
                ) : (
                  <Input size="small" value={values[f.code] ?? ''}
                    onChange={e => setValues(v => ({ ...v, [f.code]: e.target.value }))} />
                )}
                {values[`${f.code}__source`] && (
                  <div className="fusion-field-src">{values[`${f.code}__source`]}</div>
                )}
              </div>
            </Col>
          ))}
        </Row>
        {!fields.length && <Alert type="info" message="暂无可编辑字段，请先在年报列表创建填报记录" />}
      </div>
    </Card>
  )

  const chatCard = (
    <Card
      className="fusion-card fusion-chat-card"
      size="small"
      title={<span className="fusion-card-title"><MessageOutlined /> 边问边填</span>}
      extra={<span className="fusion-card-hint">答复可直接落入左表</span>}
    >
      <div className="fusion-chat-wrap">
        <div className="fusion-chat">
          {messages.length === 0 && (
            <div className="fusion-empty">
              <div className="fusion-empty-title">直接提问，答复会带出可回填的数值</div>
              <div className="fusion-empty-ask" onClick={() => send('营业总收入与税务申报差异 6.7% 怎么处理？')}>
                营业总收入与税务申报差异 6.7% 怎么处理？
              </div>
              <div className="fusion-empty-ask" onClick={() => send('从业人员数与社保参保人数该以哪个为准？')}>
                从业人员数与社保参保人数该以哪个为准？
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`fusion-bubble ${m.role}${m.error ? ' is-error' : ''}`}>
              <div className="fusion-bubble-who">{m.role === 'user' ? '我' : '年报助手'}</div>
              {!!m.reason && m.streaming && <div className="fusion-reason">{m.reason}</div>}
              <div className="fusion-bubble-text">
                {m.content
                  ? m.content
                  : (m.streaming ? <span className="fusion-dots"><i /><i /><i /></span> : '')}
              </div>
            </div>
          ))}
        </div>
        <div className="fusion-input">
          <Input
            value={question}
            onChange={e => setQuestion(e.target.value)}
            onPressEnter={() => send()}
            disabled={chatLoading}
            placeholder="输入填报问题，如：营业总收入与税务申报差异 6.7% 怎么填"
          />
          <Button type="primary" icon={<SendOutlined />} loading={chatLoading} onClick={() => send()}>
            发送
          </Button>
        </div>
      </div>
    </Card>
  )

  const sourceCard = (
    <Card
      className="fusion-card"
      size="small"
      title={<span className="fusion-card-title"><DatabaseOutlined /> 取数来源面板</span>}
      extra={<Tag color="gold" className="fusion-tag-demo">演示数据</Tag>}
    >
      <div className="fusion-toolbar">
        <Select value={mode} onChange={setMode} size="small" style={{ width: 116 }}
          options={[{ label: '取数成功', value: 'success' }, { label: '接口超时', value: 'timeout' }, { label: '无授权', value: 'unauthorized' }]} />
        <Button size="small" icon={<ReloadOutlined />} loading={fetching} onClick={fetchData}>重新取数</Button>
        {trace && (
          <Tooltip title={trace}>
            <Text copyable={{ text: trace }} type="secondary" className="fusion-trace">
              traceId {String(trace).slice(0, 10)}…
            </Text>
          </Tooltip>
        )}
      </div>

      <div className="fusion-block-title">取数通道</div>
      <Table
        size="small" rowKey="id" pagination={false}
        className="fusion-table"
        dataSource={sources.map((s, i) => ({ ...s, id: i + 1 }))}
        columns={[
          { title: '接口', dataIndex: 'code', width: 52 },
          {
            title: '数据来源', dataIndex: 'name',
            render: (v, r) => (
              <div className="fusion-cell-2">
                <div className="fusion-cell-main">{v}</div>
                <div className="fusion-cell-sub">{r.department}</div>
              </div>
            ),
          },
          { title: '状态', dataIndex: 'last_status', width: 68, render: v => <StatusDot value={v} /> },
          { title: '条数', dataIndex: 'last_count', width: 48, align: 'right' },
        ]}
      />

      <div className="fusion-block-title">差异规则与回填建议</div>
      <Table
        size="small" rowKey="field" pagination={false}
        className="fusion-table"
        dataSource={suggestions}
        columns={[
          {
            title: '字段', dataIndex: 'field',
            render: (v, r) => (
              <div className="fusion-cell-2">
                <div className="fusion-cell-main">{v}</div>
                <div className="fusion-cell-sub">{r.source}</div>
              </div>
            ),
          },
          {
            title: '当前 → 建议', key: 'cmp', width: 92, align: 'right',
            render: (_, r) => (
              <span className="fusion-cmp">
                <span>{r.current}</span>
                <i>→</i>
                <b>{r.suggested}</b>
              </span>
            ),
          },
          {
            title: '差异', dataIndex: 'diff', width: 50, align: 'right',
            render: (v, r) => <span className={r.level === 'warn' ? 'fusion-diff-warn' : 'fusion-diff-ok'}>{v}</span>,
          },
          {
            title: '操作', key: 'op', width: 44,
            render: (_, r) => (
              <Button size="small" type="link" className="fusion-fill-btn" onClick={() => doFill(r)}>
                {r.level === 'warn' ? '确认' : '填入'}
              </Button>
            ),
          },
        ]}
      />

      {calls.length > 0 && (
        <>
          <div className="fusion-block-title">调用记录</div>
          <Table size="small" rowKey="id" pagination={false} className="fusion-table"
            dataSource={calls.slice(0, 3)}
            columns={[
              { title: '接口', dataIndex: 'source_code', width: 62 },
              { title: '状态', dataIndex: 'status', width: 62 },
              { title: '耗时', dataIndex: 'duration_ms', width: 60, align: 'right', render: v => `${v}ms` },
              { title: '说明', dataIndex: 'message', ellipsis: true },
            ]} />
        </>
      )}
    </Card>
  )

  return (
    <div className="fusion-page">
      <div className="fusion-hero">
        <div className="fusion-hero-main">
          <h2>边问边填 · 多源取数联动</h2>
          <p>左侧向导表单、中间智能问答、右侧政务取数，任一侧变化实时反映到另外两栏</p>
        </div>
        <div className="fusion-hero-stats">
          <div><b>{fields.length}</b><span>表单字段</span></div>
          <div><b>{filledCount}</b><span>已填项</span></div>
          <div><b>{progress}%</b><span>填报进度</span></div>
        </div>
      </div>

      <Row gutter={[14, 14]} className="fusion-row">
        <Col xs={24} lg={8}>{formCard}</Col>
        <Col xs={24} lg={8}>{chatCard}</Col>
        <Col xs={24} lg={8}>{sourceCard}</Col>
      </Row>

      <Modal title="确认替换字段值" open={!!pendingFill} onCancel={() => setPendingFill(null)}
        onOk={() => { applyFill(pendingFill.code || pendingFill.field, pendingFill.suggested, pendingFill.source_label); setPendingFill(null); message.success('已替换并记录来源') }}>
        {pendingFill && <Paragraph>原值：{pendingFill.current}；新值：{pendingFill.suggested}；差异：{pendingFill.diff}，超过合理区间 {pendingFill.threshold}。是否确认替换？</Paragraph>}
      </Modal>
    </div>
  )
}

export default function FusionPage({ standalone = false }) {
  if (!standalone) return <FusionContent />
  return <GovShell subtitle="演示场景一 × 场景二 融合 · 边问边填"><FusionContent /></GovShell>
}
