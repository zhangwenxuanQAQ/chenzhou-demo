import React, { useEffect, useState } from 'react'
import { Card, Row, Col, Button, Select, Input, Table, Tag, message, Space } from 'antd'
import { apiClient } from '../../services/api'
import GovShell from '../demo/GovShell'
import './extensions.css'

const PAGE_NAMES = {
  intake: '数据归集与语义解析台',
  anomaly: '异常识别与归因',
  templates: '模板与规则版本治理',
  content: '内容生成工作台',
  analysis: '监管分析与任务分配',
  bigscreen: '大屏智能可视化适配',
}

function ItemView({ item, onGenerate, generated }) {
  const c = item.content || {}
  if (item.kind === 'source' || item.kind === 'collab') {
    return <Space wrap>{(c.sources || c.departments || []).map(x => <Tag key={x} color="blue">{x}</Tag>)}{!!c.count && <Tag color="gold">{c.count}</Tag>}</Space>
  }
  if (item.kind === 'clean' || item.kind === 'suggest' || item.kind === 'assign' || item.kind === 'forecast') {
    const rawRows = c.rows || c.items || c.officers || c.periods || []
    const rows = Array.isArray(rawRows) ? rawRows : []
    const HEADS = {
      clean: ['原值', '归集值', '规范化处理', '置信度'],
      suggest: ['建议项', '建议依据', '预期效果'],
      assign: ['承办人', '责任区域', '待办数', '当前负荷'],
      forecast: ['统计周期', '预测申报率', '置信区间'],
    }
    const heads = HEADS[item.kind] || []
    const cols = Math.max(heads.length, ...rows.map(r => (Array.isArray(r) ? r.length : (r && typeof r === 'object' ? Object.keys(r).length : 1))), 3)
    return <Table size="small" pagination={false} rowKey={(_, i) => i}
      dataSource={rows.map((r, i) => ({ key: i, values: Array.isArray(r) ? r : Object.values(r) }))}
      columns={Array.from({ length: cols }).map((_, i) => ({ title: heads[i] || `值${i + 1}`, dataIndex: 'values', render: v => v?.[i] ?? '' }))} />
  }
  if (item.kind === 'parse' || item.kind === 'evidence') {
    const lines = c.segments || c.evidences || []
    return <div>{(c.conclusion && <p><b>结论：</b>{c.conclusion}</p>)}
      {lines.map((x, i) => <div key={i} className="ext-line">{x}</div>)}</div>
  }
  if (['overview', 'base', 'declare', 'risk'].includes(item.kind)) {
    const fmt = n => (n || 0).toLocaleString('en-US')
    const stats = item.kind === 'base'
      ? [['市场主体总量', fmt(c.total)], ['行业门类', `${(c.industries || []).length} 类`]]
      : item.kind === 'declare'
        ? [['已申报', fmt(c.declared)], ['待申报', fmt(c.pending)],
          ['申报率', c.declared && c.pending ? `${((c.declared / (c.declared + c.pending)) * 100).toFixed(1)}%` : '—']]
        : item.kind === 'risk'
          ? [['预警数', fmt(c.alerts)], ['已处置', fmt(c.handled)], ['处置率', c.rate || '—']]
          : []
    return <div>
      {!!stats.length && <Row gutter={8}>{stats.map((s, i) => (
        <Col span={stats.length === 2 ? 12 : 8} key={i}><div className="ext-metric"><b>{s[1]}</b><div>{s[0]}</div></div></Col>
      ))}</Row>}
      {!!(c.views || []).length && <div style={{ marginTop: 8 }}>
        <Space wrap>{c.views.map(v => <Tag key={v} color="blue">{v}</Tag>)}</Space>
        <div className="ext-line">同一套指标按决策 / 科室 / 值班三个视角自动重排卡片与下钻维度。</div>
      </div>}
      {!!(c.industries || []).length && <div style={{ marginTop: 8 }}>
        <Space wrap>{c.industries.map(v => <Tag key={v}>{v}</Tag>)}</Space>
      </div>}
    </div>
  }
  if (item.kind === 'pipeline') {
    const rows = c.lanes || []
    if (rows.length) return <Row gutter={8}>{rows.map((r, i) => (
      <Col span={8} key={i}><div className="ext-metric"><b>{r[0]}</b><div>{r[1]} 条</div></div></Col>
    ))}</Row>
    return <pre className="ext-json">{JSON.stringify(c, null, 2)}</pre>
  }
  if (item.kind === 'insight' || item.kind === 'credit') {
    const rows = c.metrics || []
    return <Space wrap>{rows.map((r, i) => <div className="ext-metric" key={i}><b>{r[1]}</b><div>{r[2] ? `${r[0]} · ${r[2]}` : r[0]}</div></div>)}{c.grade && <Tag color="blue">等级 {c.grade}</Tag>}{c.dims && <Tag>五维：{c.dims.join('/')}</Tag>}</Space>
  }
  if (item.kind === 'list' || item.kind === 'version') {
    const rows = c.tabs || c.versions || []
    return <Space wrap>{rows.map((r, i) => {
      if (Array.isArray(r)) return <Tag key={i}>{r[0]}</Tag>
      if (typeof r === 'string' || typeof r === 'number') {
        const color = /生效|中$/.test(String(r)) ? 'green' : /灰度|灰度/.test(String(r)) ? 'orange' : undefined
        return <Tag key={i} color={color}>{r}</Tag>
      }
      return <Tag key={i}>{`${r.name || ''}${r.count != null ? ` · ${r.count}` : ''}`}</Tag>
    })}</Space>
  }
  if (item.kind === 'compat') {
    return <Table size="small" pagination={false} rowKey={(_, i) => i}
      dataSource={(c.diffs || []).map((r, i) => ({ key: i, values: r }))}
      columns={['类型', '字段', '处理'].map((title, i) => ({ title, dataIndex: 'values', render: v => v?.[i] }))} />
  }
  if (item.kind === 'dict' || item.kind === 'rules' || item.kind === 'recommend' || item.kind === 'learning') {
    const rawList = Array.isArray(c.new_rules) ? c.new_rules : (c.samples || c.top || (c.clusters || []).map(x => x[0]) || [])
    const arr = Array.isArray(rawList) ? rawList : []
    const newCount = Array.isArray(c.new_rules) ? c.new_rules.length : (typeof c.new_rules === 'number' ? c.new_rules : 0)
    return <Space wrap>{arr.map((x, i) => <Tag key={`${x}-${i}`}>{x}</Tag>)}{!!c.count && <Tag color="gold">{c.count} 条</Tag>}{!!newCount && <Tag color="green">新增 {newCount}</Tag>}</Space>
  }
  if (['enterprise', 'supervision', 'kb'].includes(item.kind)) {
    const preset = c.scenario || c.question
      || (item.kind === 'supervision' ? '年度报告财务数据与税务申报数据差异超过5%且未按期说明'
        : item.kind === 'kb' ? '年报报送期限' : '系统升级导致年报数据归集延迟')
    return <div className="ext-generate">
      <Input.TextArea rows={3} defaultValue={preset} id={`ext-input-${item.id}`} placeholder="输入场景 / 问题或政策要点" />
      <Button type="primary" style={{ marginTop: 8 }} onClick={() => onGenerate(item, document.getElementById(`ext-input-${item.id}`)?.value || preset)}>生成草稿</Button>
      {generated?.[item.id] && <pre className="ext-result">{generated[item.id]}</pre>}
      <Tag color="orange" style={{ marginTop: 8 }}>{c.status || '待人工审核'}</Tag>
    </div>
  }
  return <pre className="ext-json">{JSON.stringify(c, null, 2)}</pre>
}

function ExtensionContent({ page }) {
  const [data, setData] = useState(null)
  const [view, setView] = useState('决策视角')
  const [generated, setGenerated] = useState({})

  useEffect(() => {
    apiClient.getExtensionPage(page).then(r => setData(r.data)).catch(e => message.error('扩展页加载失败'))
  }, [page])

  const generate = async (item, text) => {
    try {
      const res = await apiClient.generateExtensionContent({ kind: item.kind, params: { question: text, reason: text, issue: text } })
      setGenerated(g => ({ ...g, [item.id]: res.data.text }))
      message.success('草稿已生成，状态：待人工审核')
    } catch { message.error('生成失败') }
  }

  const items = data?.items || []
  const ordered = page === 'bigscreen'
    ? [...items].sort((a, b) => {
      const order = view === '值班视角' ? ['risk', 'declare', 'overview', 'collab', 'base']
        : view === '科室视角' ? ['declare', 'risk', 'collab', 'overview', 'base']
          : ['overview', 'base', 'declare', 'risk', 'collab']
      return order.indexOf(a.kind) - order.indexOf(b.kind)
    })
    : items

  return (
    <div className="extension-page">
      <div className="ext-header">
        <div>
          <h2>{data?.name || PAGE_NAMES[page]}</h2>
          <p>本页为扩展演示，承载标书既有二级功能；所有数据均为演示数据。</p>
        </div>
        {page === 'bigscreen' && <Select value={view} onChange={setView} style={{ width: 150 }}
          options={['决策视角', '科室视角', '值班视角'].map(v => ({ label: v, value: v }))} />}
      </div>
      <Row gutter={12}>
        {ordered.map(item => (
          <Col span={page === 'bigscreen' ? 12 : 24} key={item.id}>
            <Card title={item.title} size="small" extra={item.subtitle && <span className="ext-subtitle">{item.subtitle}</span>}>
              <ItemView item={item} onGenerate={generate} generated={generated} />
            </Card>
          </Col>
        ))}
      </Row>
    </div>
  )
}

export default function ExtensionPage({ page, standalone = false }) {
  const body = <ExtensionContent page={page} />
  if (!standalone) return body
  return <GovShell subtitle={PAGE_NAMES[page] || '扩展演示'}>{body}</GovShell>
}
