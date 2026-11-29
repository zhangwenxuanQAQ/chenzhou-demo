import React, { useCallback, useEffect, useState } from 'react'
import {
  Card, Row, Col, Button, Select, Input, Tag, Table, Drawer,
  Space, message, Typography, Divider,
} from 'antd'
import { FileTextOutlined, DownloadOutlined, ReloadOutlined } from '@ant-design/icons'
import { apiClient } from '../../services/api'
import GovShell from '../demo/GovShell'
import './reports.css'

const { Paragraph, Text } = Typography

async function download(id, format) {
  const res = await apiClient.exportReport(id, format)
  const blob = res.data instanceof Blob ? res.data : new Blob([res.data])
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `report-${id}.${format}`
  a.click()
  URL.revokeObjectURL(url)
}

function ReportContent() {
  const [templates, setTemplates] = useState([])
  const [reports, setReports] = useState([])
  const [templateId, setTemplateId] = useState(null)
  const [level, setLevel] = useState('郴州市')
  const [region, setRegion] = useState('北湖区')
  const [period, setPeriod] = useState('2026上半年')
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(false)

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
        filters: { level, region, period, risk: '高风险' },
      })
      message.success('报告生成成功')
      await load()
      const d = await apiClient.getReport(res.data.id)
      setDetail(d.data)
    } catch (e) { message.error('报告生成失败') } finally { setLoading(false) }
  }

  const open = async (id) => {
    const res = await apiClient.getReport(id)
    setDetail(res.data)
  }

  const regen = async (no) => {
    await apiClient.regenerateReportSection(detail.id, { no })
    const res = await apiClient.getReport(detail.id)
    setDetail(res.data)
    message.success('本段已重新生成')
  }

  const currentTemplate = templates.find(t => t.id === templateId)

  return (
    <div className="report-page">
      <Row gutter={16}>
        <Col span={8}>
          <Card title="报告模板" bodyStyle={{ padding: 12 }}>
            {templates.map(t => (
              <div key={t.id} className={`report-template ${templateId === t.id ? 'active' : ''}`}
                onClick={() => setTemplateId(t.id)}>
                <FileTextOutlined />
                <div><b>{t.name}</b><div className="report-template-desc">{t.category} · {t.level}</div></div>
              </div>
            ))}
          </Card>
          <Card title="生成参数" style={{ marginTop: 12 }}>
            <div className="report-field"><span>层级</span>
              <Select value={level} onChange={setLevel} style={{ width: '70%' }}
                options={['郴州市', '北湖区', '苏仙区', '资兴市'].map(v => ({ label: v, value: v }))} />
            </div>
            <div className="report-field"><span>等级</span><Tag color="red">高风险</Tag></div>
            <div className="report-field"><span>辖区</span>
              <Input value={region} onChange={e => setRegion(e.target.value)} style={{ width: '70%' }} />
            </div>
            <div className="report-field"><span>期间</span>
              <Input value={period} onChange={e => setPeriod(e.target.value)} style={{ width: '70%' }} />
            </div>
            <Button type="primary" block loading={loading} onClick={generate}>生成报告</Button>
            <Divider />
            <div className="report-hint">数据口径见附注；所有数字均为演示数据。</div>
          </Card>
        </Col>
        <Col span={16}>
          <Card title="报告中心" extra={<Tag color="gold">演示数据</Tag>}>
            <Table rowKey="id" size="small" pagination={{ pageSize: 8 }} dataSource={reports}
              onRow={r => ({ onClick: () => open(r.id) })}
              columns={[
                { title: '报告名称', dataIndex: 'title' },
                { title: '模板类别', dataIndex: 'level' },
                { title: '区域', dataIndex: 'region' },
                { title: '期间', dataIndex: 'period' },
                { title: '生成时间', dataIndex: 'created_at' },
              ]} />
          </Card>
          <Card title="本期洞察" style={{ marginTop: 12 }} size="small">
            <Row gutter={12}>
              <Col span={8}><StatisticLike title="申报率" value="92.4%" /></Col>
              <Col span={8}><StatisticLike title="异常率" value="7.8%" /></Col>
              <Col span={8}><StatisticLike title="整改完成率" value="86.0%" /></Col>
            </Row>
            <div className="report-hint">来源：市级共享交换平台 / 双随机系统（演示数据）</div>
          </Card>
        </Col>
      </Row>

      <Drawer title={detail?.title || '报告详情'} open={!!detail} onClose={() => setDetail(null)} width={760}
        extra={<Space>
          <Button icon={<DownloadOutlined />} onClick={() => detail && download(detail.id, 'docx')}>导出 Word</Button>
          <Button icon={<DownloadOutlined />} onClick={() => detail && download(detail.id, 'pdf')}>导出 PDF</Button>
        </Space>}>
        {detail && (
          <div className="report-detail">
            <Paragraph type="secondary">{detail.level} · {detail.region} · {detail.period}　数据口径见附注（演示数据）</Paragraph>
            {detail.sections.map(s => (
              <Card key={s.no} size="small" title={s.title}
                extra={<Button type="link" size="small" icon={<ReloadOutlined />} onClick={() => regen(s.no)}>重新生成</Button>}>
                <Paragraph>{s.content}</Paragraph>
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
