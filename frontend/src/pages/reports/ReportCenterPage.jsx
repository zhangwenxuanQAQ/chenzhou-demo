import React, { useCallback, useEffect, useState } from 'react'
import {
  Card, Row, Col, Button, Select, Input, Tag, Table, Drawer,
  Space, message, Typography, Divider, Dropdown, Popconfirm,
} from 'antd'
import {
  FileTextOutlined, DownloadOutlined, ReloadOutlined, DeleteOutlined, DownOutlined,
} from '@ant-design/icons'
import { apiClient } from '../../services/api'
import GovShell from '../demo/GovShell'
import ReportBlocks from './ReportBlocks'
import './reports.css'

const { Paragraph, Text } = Typography

const RISK_OPTIONS = ['高风险', '中风险', '低风险', '全部等级'].map(v => ({ label: v, value: v }))
const RISK_COLORS = { 高风险: 'red', 中风险: 'orange', 低风险: 'green', 全部等级: 'blue' }
const EXPORT_FORMATS = [
  { key: 'pdf', label: '导出 PDF' },
  { key: 'md', label: '导出 Markdown' },
  { key: 'docx', label: '导出 Word' },
]
const FILE_EXT = { pdf: 'pdf', md: 'md', markdown: 'md', docx: 'docx' }

async function download(report, format) {
  const ext = FILE_EXT[format] || format
  try {
    // 响应拦截器返回 response.data：blob 模式下它本身就是 Blob
    const payload = await apiClient.exportReport(report.id, format)
    const blob = payload instanceof Blob ? payload
      : (payload?.data instanceof Blob ? payload.data : new Blob([payload ?? '']))
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${String(report.title || `report-${report.id}`).replace(/[\\/:*?"<>|]/g, '_')}.${ext}`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  } catch (e) { message.error('导出失败') }
}

function ReportContent() {
  const [templates, setTemplates] = useState([])
  const [reports, setReports] = useState([])
  const [templateId, setTemplateId] = useState(null)
  const [level, setLevel] = useState('郴州市')
  const [risk, setRisk] = useState('高风险')
  const [region, setRegion] = useState('北湖区')
  const [period, setPeriod] = useState('2026上半年')
  const [department, setDepartment] = useState('信用监管科')
  const [subject, setSubject] = useState('')
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(false)
  const [editNo, setEditNo] = useState(null)
  const [draft, setDraft] = useState('')

  const load = useCallback(async () => {
    try {
      const [t, r] = await Promise.all([apiClient.listReportTemplates(), apiClient.listReports()])
      setTemplates(t.data || [])
      setReports(r.data || [])
      if (!templateId && t.data?.length) setTemplateId(t.data[0].id)
    } catch (e) { message.error('报告数据加载失败') }
  }, [templateId])

  useEffect(() => { load() }, [load])

  const generate = async () => {
    if (!templateId) { message.warning('请选择报告模板'); return }
    setLoading(true)
    try {
      const res = await apiClient.generateReport({
        template_id: templateId, level, region, period,
        filters: { level, region, period, risk, department, subject },
      })
      message.success('报告生成成功')
      await load()
      const d = await apiClient.getReport(res.data.id)
      setDetail(d.data)
      setEditNo(null)
    } catch (e) { message.error('报告生成失败') } finally { setLoading(false) }
  }

  const open = async (id) => {
    const res = await apiClient.getReport(id)
    setDetail(res.data)
    setEditNo(null)
  }

  const regen = async (no) => {
    await apiClient.regenerateReportSection(detail.id, { no })
    const res = await apiClient.getReport(detail.id)
    setDetail(res.data)
    message.success('本段已重新生成')
  }

  const saveEdit = async (no) => {
    try {
      await apiClient.updateReportSectionContent(detail.id, { no, content: draft })
      const res = await apiClient.getReport(detail.id)
      setDetail(res.data)
      setEditNo(null)
      message.success('修改已保存')
    } catch (e) { message.error('保存失败') }
  }

  const remove = async (id) => {
    try {
      await apiClient.deleteReport(id)
      message.success('报告已删除')
      if (detail?.id === id) setDetail(null)
      await load()
    } catch (e) { message.error('删除失败') }
  }

  const currentTemplate = templates.find(t => t.id === templateId)

  return (
    <div className="report-page">
      <Row gutter={16}>
        <Col span={8}>
          <Card title="报告模板" bodyStyle={{ padding: 12 }}>
            <div className="report-template-list">
            {templates.map(t => (
              <div key={t.id} className={`report-template ${templateId === t.id ? 'active' : ''}`}
                onClick={() => setTemplateId(t.id)}>
                <FileTextOutlined />
                <div><b>{t.name}</b><div className="report-template-desc">{t.category} · {t.level}</div></div>
              </div>
            ))}
            </div>
          </Card>
          <Card title="生成参数" style={{ marginTop: 12 }}>
            <div className="report-field"><span>层级</span>
              <Select value={level} onChange={setLevel} style={{ width: '70%' }}
                options={['郴州市', '北湖区', '苏仙区', '资兴市'].map(v => ({ label: v, value: v }))} />
            </div>
            <div className="report-field"><span>等级</span>
              <Select value={risk} onChange={setRisk} style={{ width: '70%' }} options={RISK_OPTIONS} />
            </div>
            <div className="report-field"><span>辖区</span>
              <Input value={region} onChange={e => setRegion(e.target.value)} style={{ width: '70%' }} />
            </div>
            <div className="report-field"><span>期间</span>
              <Input value={period} onChange={e => setPeriod(e.target.value)} style={{ width: '70%' }} />
            </div>
            <div className="report-field"><span>科室</span>
              <Input value={department} onChange={e => setDepartment(e.target.value)} style={{ width: '70%' }}
                placeholder="监管科室" />
            </div>
            <div className="report-field"><span>对象</span>
              <Input value={subject} onChange={e => setSubject(e.target.value)} style={{ width: '70%' }}
                placeholder="评价/稽核主体，留空自动选取" />
            </div>
            <Button type="primary" block loading={loading} onClick={generate}>生成报告</Button>
            <Divider />
            <div className="report-hint">数据口径见附注。</div>
          </Card>
        </Col>
        <Col span={16}>
          <Card title="报告中心">
            <Table rowKey="id" size="small" pagination={{ pageSize: 8 }} dataSource={reports}
              onRow={r => ({ onClick: () => open(r.id) })}
              columns={[
                { title: '报告名称', dataIndex: 'title' },
                { title: '模板类别', dataIndex: 'level' },
                { title: '等级', dataIndex: 'risk', width: 92,
                  render: v => v && v !== '—' ? <Tag color={RISK_COLORS[v] || 'blue'}>{v}</Tag> : '—' },
                { title: '区域', dataIndex: 'region' },
                { title: '期间', dataIndex: 'period' },
                { title: '生成时间', dataIndex: 'created_at' },
                { title: '操作', key: 'action', width: 170,
                  render: (_, r) => (
                    <span onClick={e => e.stopPropagation()}>
                      <Dropdown menu={{ items: EXPORT_FORMATS, onClick: ({ key }) => download(r, key) }}>
                        <Button type="link" size="small" icon={<DownloadOutlined />}>
                          导出<DownOutlined />
                        </Button>
                      </Dropdown>
                      <Popconfirm title="确定删除该报告？" description="删除后不可恢复"
                        okText="删除" cancelText="取消" okButtonProps={{ danger: true }}
                        onConfirm={(e) => { e?.stopPropagation?.(); remove(r.id) }}>
                        <Button type="link" size="small" danger icon={<DeleteOutlined />}
                          onClick={e => e.stopPropagation()}>删除</Button>
                      </Popconfirm>
                    </span>
                  ) },
              ]} />
          </Card>
          <Card title="本期洞察" style={{ marginTop: 12 }} size="small">
            <Row gutter={12}>
              <Col span={8}><StatisticLike title="申报率" value="92.4%" /></Col>
              <Col span={8}><StatisticLike title="异常率" value="7.8%" /></Col>
              <Col span={8}><StatisticLike title="整改完成率" value="86.0%" /></Col>
            </Row>
            <div className="report-hint">来源：市级共享交换平台 / 双随机系统。</div>
          </Card>
        </Col>
      </Row>

      <Drawer title={detail?.title || '报告详情'} open={!!detail} onClose={() => setDetail(null)} width={760}
        extra={<Space wrap>
          <Button icon={<DownloadOutlined />} onClick={() => detail && download(detail, 'docx')}>导出 Word</Button>
          <Button icon={<DownloadOutlined />} onClick={() => detail && download(detail, 'pdf')}>导出 PDF</Button>
          <Button icon={<DownloadOutlined />} onClick={() => detail && download(detail, 'md')}>导出 Markdown</Button>
        </Space>}>
        {detail && (
          <div className="report-detail">
            <Paragraph type="secondary">
              {detail.level} · {detail.region} · {detail.period} · 等级 {detail.filters?.risk || '—'}
              {detail.filters?.department ? ` · ${detail.filters.department}` : ''}
              {detail.filters?.subject ? ` · 对象：${detail.filters.subject}` : ''}　数据口径见附注。
            </Paragraph>
            {detail.sections.map(s => (
              <Card key={s.no} size="small" title={s.title}
                extra={<Space size={0}>
                  <Button type="link" size="small" icon={<ReloadOutlined />} onClick={() => regen(s.no)}>重新生成</Button>
                  <Button type="link" size="small" onClick={() => { setEditNo(s.no); setDraft(s.content || '') }}>
                    编辑
                  </Button>
                </Space>}>
                {editNo === s.no ? (
                  <div className="report-edit">
                    <Input.TextArea value={draft} onChange={e => setDraft(e.target.value)}
                      autoSize={{ minRows: 4, maxRows: 12 }} />
                    <Space style={{ marginTop: 8 }}>
                      <Button type="primary" size="small" onClick={() => saveEdit(s.no)}>保存修改</Button>
                      <Button size="small" onClick={() => setEditNo(null)}>取消</Button>
                    </Space>
                  </div>
                ) : <Paragraph>{s.content}</Paragraph>}
                <ReportBlocks blocks={s.blocks} />
              </Card>
            ))}
            {detail.template_id && (
              <Text type="secondary">
                模板：{(templates.find(t => t.id === detail.template_id) || currentTemplate || {}).name || '—'}
              </Text>
            )}
          </div>
        )}
      </Drawer>
    </div>
  )
}

function StatisticLike({ title, value }) {
  return <div className="report-mini-stat"><div>{title}</div><strong>{value}</strong></div>
}

export default function ReportCenterPage({ standalone = false, rail = 'enterprise' }) {
  if (!standalone) return <ReportContent />
  return (
    <GovShell rail={rail} subtitle="场景四 · 报告自动生成 · 监管端">
      <ReportContent />
    </GovShell>
  )
}
