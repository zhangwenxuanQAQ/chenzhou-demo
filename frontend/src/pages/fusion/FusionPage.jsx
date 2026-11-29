import React, { useCallback, useEffect, useState } from 'react'
import {
  Card, Row, Col, Input, Button, Space, Select, Tag, Table, Modal,
  message, Typography, Alert,
} from 'antd'
import { SendOutlined, ReloadOutlined, LinkOutlined } from '@ant-design/icons'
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
      // 已由多源归集预填的字段优先展示，便于演示“取数即入表”
      setViewFields([...filled, ...rest])
      setValues(prev => ({ ...data, ...prev }))
    } catch { message.error('填报记录加载失败') }
  }, [])

  useEffect(() => { loadRecord(); loadSources() }, [loadRecord, loadSources])

  // 回填后自动定位到该字段，并短暂高亮，便于演示“答复直接落入表单”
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

  const save = async () => {
    if (!record) return
    const filled = fields.filter(f => values[f.code] !== undefined && values[f.code] !== '').length
    const progress = fields.length ? Math.round(filled / fields.length * 100) : 0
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
    try {
      const res = await apiClient.fetchIntegrationSources({
        source_codes: sources.map(s => s.code), mode, entity_id: report?.credit_code || 'DEMO-CZ-0001',
      })
      setTrace(res.data.trace_id)
      const c = await apiClient.listIntegrationCalls({ trace_id: res.data.trace_id })
      setCalls(c.data || [])
      message.success(mode === 'success' ? '取数完成' : `接口${mode === 'timeout' ? '超时' : '无授权'}，已按降级策略处理`)
    } catch { message.error('取数失败') }
  }

  const send = async () => {
    const q = question.trim()
    if (!q || !record) return
    setQuestion('')
    setMessages(prev => [...prev, { role: 'user', content: q }, { role: 'assistant', content: '', streaming: true }])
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
        onDelta: (delta) => setMessages(prev => {
          const p = [...prev]; const last = p[p.length - 1]
          p[p.length - 1] = { ...last, content: stripSync((last.content || '') + delta), streaming: true }
          return p
        }),
        onDone: (payload) => {
          const fills = payload?.field_fills || []
          fills.forEach(f => f?.code && applyFill(f.code, f.value, '智能问答'))
          setMessages(prev => {
            const p = [...prev]; const last = p[p.length - 1]
            p[p.length - 1] = { role: 'assistant', content: stripSync(payload?.answer || ''), streaming: false }
            return p
          })
        },
        onError: (err) => {
          setMessages(prev => {
            const p = [...prev]; p[p.length - 1] = { role: 'assistant', content: `出错了：${err.message}`, error: true }
            return p
          })
        },
      })
    } finally { setChatLoading(false) }
  }

  return (
    <div className="fusion-page">
      <Row gutter={12}>
        <Col span={9}>
          <Card title="向导表单" size="small" extra={<Button size="small" type="primary" onClick={save}>保存草稿</Button>}>
            <div className="fusion-form">
              {(viewFields.length ? viewFields : fields.slice(0, 20)).map(f => (
                <div className={`fusion-field${flash === f.code ? ' fusion-field-flash' : ''}`} data-code={f.code} key={f.code}>
                  <label>{f.name || f.code}{!!f.required && <span className="fusion-required"> *</span>}</label>
                  {f.field_type === 'select' && (f.options || []).length ? (
                    <Select size="small" style={{ width: '100%' }} value={values[f.code] ?? undefined}
                      placeholder="请选择" options={normOptions(f.options)}
                      onChange={v => setValues(prev => ({ ...prev, [f.code]: v }))} />
                  ) : (
                    <Input size="small" value={values[f.code] ?? ''}
                      onChange={e => setValues(v => ({ ...v, [f.code]: e.target.value }))} />
                  )}
                  {values[`${f.code}__source`] && <Tag color="blue">{values[`${f.code}__source`]}</Tag>}
                </div>
              ))}
              {!fields.length && <Alert type="info" message="暂无可编辑字段，请先在年报列表创建填报记录" />}
            </div>
          </Card>
        </Col>
        <Col span={7}>
          <Card title="边问边填" size="small">
            <div className="fusion-chat">
              {messages.length === 0 && <div className="fusion-empty">试试问：“营业总收入与税务差异 6.7% 怎么处理”</div>}
              {messages.map((m, i) => (
                <div key={i} className={`fusion-msg ${m.role}`}>
                  <b>{m.role === 'user' ? '我' : '助手'}：</b>
                  <span>{m.content || (m.streaming ? '正在思考…' : '')}</span>
                </div>
              ))}
            </div>
            <Space.Compact style={{ width: '100%' }}>
              <Input value={question} onChange={e => setQuestion(e.target.value)}
                onPressEnter={send} placeholder="输入填报问题，答复可直接落入左侧字段" />
              <Button type="primary" icon={<SendOutlined />} loading={chatLoading} onClick={send}>发送</Button>
            </Space.Compact>
          </Card>
        </Col>
        <Col span={8}>
          <Card title="取数来源面板" size="small" extra={<Tag color="gold">演示数据</Tag>}>
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={mode} onChange={setMode} style={{ width: 130 }}
                options={[{ label: '取数成功', value: 'success' }, { label: '接口超时', value: 'timeout' }, { label: '无授权', value: 'unauthorized' }]} />
              <Button icon={<ReloadOutlined />} onClick={fetchData}>重新取数</Button>
              {trace && <Text copyable type="secondary">traceId: {trace}</Text>}
            </Space>
            <Table size="small" rowKey="id" pagination={false} dataSource={sources.map((s, i) => ({ ...s, id: i + 1 }))}
              columns={[
                { title: '接口', dataIndex: 'code', width: 56 },
                {
                  title: '数据来源', dataIndex: 'name',
                  render: (v, r) => (
                    <div>
                      <div>{v}</div>
                      <div style={{ color: '#8c8c8c', fontSize: 11 }}>{r.department}</div>
                    </div>
                  ),
                },
                { title: '状态', dataIndex: 'last_status', width: 76, render: v => <Tag color={v === 'success' ? 'green' : v === 'timeout' ? 'orange' : 'red'}>{v}</Tag> },
                { title: '条数', dataIndex: 'last_count', width: 56 },
              ]} />
            <div className="fusion-section">差异规则与回填建议</div>
            <Table size="small" rowKey="field" pagination={false} dataSource={suggestions}
              columns={[
                {
                  title: '字段', dataIndex: 'field',
                  render: (v, r) => (
                    <div>
                      <div>{v}</div>
                      <div style={{ color: '#8c8c8c', fontSize: 11 }}>{r.source}</div>
                    </div>
                  ),
                },
                { title: '当前值', dataIndex: 'current', width: 66 },
                { title: '建议值', dataIndex: 'suggested', width: 66 },
                {
                  title: '差异', dataIndex: 'diff', width: 64,
                  render: (v, r) => <span style={{ color: r.level === 'warn' ? '#cf1322' : '#3f8600' }}>{v}</span>,
                },
                {
                  title: '操作', key: 'op', width: 64, render: (_, r) => (
                    <Button size="small" type="link" style={{ padding: 0 }} onClick={() => doFill(r)}>
                      {r.level === 'warn' ? '确认替换' : '填入'}
                    </Button>
                  ),
                },
              ]} />
            {calls.length > 0 && (
              <>
                <div className="fusion-section">调用记录</div>
                <Table size="small" rowKey="id" pagination={false} dataSource={calls.slice(0, 3)}
                  columns={[
                    { title: '接口', dataIndex: 'source_code' },
                    { title: '状态', dataIndex: 'status' },
                    { title: '耗时', dataIndex: 'duration_ms', render: v => `${v}ms` },
                    { title: '说明', dataIndex: 'message' },
                  ]} />
              </>
            )}
          </Card>
        </Col>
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
