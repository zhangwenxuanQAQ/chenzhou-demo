import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Alert, Button, Card, Col, Form, Input, Modal, Progress, Row, Select, Space,
  Statistic, Table, Tabs, Tag, message,
} from 'antd'
import {
  ApartmentOutlined, AuditOutlined, CloudUploadOutlined, DownloadOutlined,
  EditOutlined, ExportOutlined, ReloadOutlined, WarningOutlined,
} from '@ant-design/icons'
import { apiClient } from '../../services/api'
import { BarChart, LineChart } from '../../components/charts'
import GovShell from '../demo/GovShell'
import './group.css'
import '../supervision/supervision.css'

const STATUS_COLOR = {
  已审核: 'green', 已提交: 'blue', 暂存: 'gold', 未报: 'default', 异常: 'red', 逾期: 'volcano',
}

function downloadCsv(filename, rows) {
  const text = '\ufeff' + rows.map(r => r.map(c => `"${String(c ?? '').replace(/"/g, '""')}"`).join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

function GroupContent() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [selected, setSelected] = useState([])
  const [tab, setTab] = useState('progress')
  const [editOpen, setEditOpen] = useState(false)
  const [form] = Form.useForm()

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiClient.groupOverview()
      setData(res.data || null)
    } catch (e) {
      message.error('集团数据加载失败')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const summary = data?.summary || {}
  const members = data?.members || []
  const totals = data?.totals || {}
  const risks = data?.risks || []

  const submit = async () => {
    if (!selected.length) { message.warning('请先勾选需申报的成员单位'); return }
    try {
      const res = await apiClient.groupBatchSubmit(selected)
      message.success(`已批量提交 ${res.data?.updated || selected.length} 户成员单位年报，系统自动校验并生成提交回执`)
      setSelected([])
      load()
    } catch (e) { message.error(e?.response?.data?.detail || '批量提交失败') }
  }

  const withdraw = async () => {
    if (!selected.length) { message.warning('请先勾选需撤回的成员单位'); return }
    try {
      await apiClient.groupBatchWithdraw(selected)
      message.success('已批量撤回至暂存，可继续修改后重新提交')
      setSelected([])
      load()
    } catch (e) { message.error('批量撤回失败') }
  }

  const saveCommon = async () => {
    const v = await form.validateFields()
    try {
      const res = await apiClient.groupBatchUpdate({ ids: selected, field: v.field, value: v.value })
      message.success(`已批量修改 ${res.data?.updated || selected.length} 户成员的${res.data?.label || '共性字段'}`)
      setEditOpen(false)
      form.resetFields()
      load()
    } catch (e) { message.error(e?.response?.data?.detail || '批量修改失败') }
  }

  const exportMembers = () => {
    downloadCsv(`${data?.group_name || '集团'}-成员年报汇总.csv`, [
      ['成员名称', '统一社会信用代码', '层级', '区域', '行业', '申报状态', '完成度', '资产(万元)', '营收(万元)', '纳税(万元)', '从业人数', '联络人', '联系电话', '问题提示'],
      ...members.map(m => [m.name, m.credit_code, m.level, m.region, m.industry, m.status, `${m.progress}%`, m.assets, m.revenue, m.tax, m.employees, m.contact, m.phone, m.issues]),
    ])
    message.success('集团成员汇总表已导出（含异常提示列）')
  }

  const columns = useMemo(() => [
    { title: '成员单位', dataIndex: 'name', width: 220, render: (v, r) => <span>{v} {r.level === '总部' && <Tag color="purple">总部</Tag>}</span> },
    { title: '层级', dataIndex: 'level', width: 78 },
    { title: '区域', dataIndex: 'region', width: 86 },
    { title: '行业', dataIndex: 'industry', width: 100 },
    { title: '申报状态', dataIndex: 'status', width: 92, render: v => <Tag color={STATUS_COLOR[v] || 'default'}>{v}</Tag> },
    {
      title: '完成度', dataIndex: 'progress', width: 140,
      render: v => <Progress percent={v} size="small" strokeColor={v === 100 ? '#13b5a6' : v >= 60 ? '#2f7cf6' : '#f2a33c'} />,
    },
    { title: '资产(万元)', dataIndex: 'assets', width: 104, align: 'right' },
    { title: '营收(万元)', dataIndex: 'revenue', width: 104, align: 'right' },
    { title: '纳税(万元)', dataIndex: 'tax', width: 100, align: 'right' },
    { title: '从业人数', dataIndex: 'employees', width: 88, align: 'right' },
    {
      title: '问题 / 提示', dataIndex: 'issues', ellipsis: true,
      render: v => v ? <span className="gp-issue"><WarningOutlined /> {v}</span> : <span className="sp-muted">—</span>,
    },
    { title: '申报日期', dataIndex: 'declared_at', width: 104, render: v => v || <span className="sp-muted">—</span> },
  ], [])

  const progressTab = (
    <>
      <Row gutter={12} className="gp-kpis">
        <Col span={4}><Card size="small"><Statistic title="集团成员" value={summary.total || 0} suffix="户" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="已完成申报" value={summary.declared || 0} suffix="户" valueStyle={{ color: '#13b5a6' }} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="暂存 / 未报" value={(summary.draft || 0) + (summary.unreported || 0)} suffix="户" valueStyle={{ color: '#e07b12' }} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="异常 / 逾期" value={(summary.abnormal || 0) + (summary.overdue || 0)} suffix="户" valueStyle={{ color: '#d4380d' }} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="已审核" value={summary.reviewed || 0} suffix="户" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="集团完成率" value={summary.rate || 0} suffix="%" valueStyle={{ color: '#2f7cf6' }} /></Card></Col>
      </Row>

      {risks.length > 0 && (
        <Alert
          type="warning"
          showIcon
          icon={<WarningOutlined />}
          message={`集团年报风险提示：${risks.length} 户成员存在异常或逾期，需重点跟踪`}
          description={risks.slice(0, 3).map(r => `${r.subject}：${r.issue || r.status}`).join('；')}
          action={<Button size="small" onClick={() => setTab('members')}>去处理</Button>}
          style={{ marginBottom: 12 }}
        />
      )}

      <Row gutter={12}>
        <Col span={15}>
          <Card size="small" title="成员申报进度" className="gp-card">
            <Table
              rowKey="id"
              size="small"
              loading={loading}
              dataSource={members}
              pagination={false}
              columns={[
                { title: '成员单位', dataIndex: 'name', render: (v, r) => <span>{v} {r.need_attention && <Tag color="red">需关注</Tag>}</span> },
                { title: '层级', dataIndex: 'level', width: 78 },
                { title: '状态', dataIndex: 'status', width: 88, render: v => <Tag color={STATUS_COLOR[v]}>{v}</Tag> },
                { title: '完成度', dataIndex: 'progress', width: 160, render: v => <Progress percent={v} size="small" /> },
                { title: '申报日期', dataIndex: 'declared_at', width: 104, render: v => v || '—' },
              ]}
            />
          </Card>
        </Col>
        <Col span={9}>
          <Card size="small" title="按区域申报情况" className="gp-card">
            <BarChart
              data={(data?.by_region || []).map(r => ({ name: r.name, value: r.count, rate: `${r.declared}/${r.count}` }))}
              unit=" 户"
              showRate
            />
            <p className="gp-note">集团成员覆盖 6 个县市区及长沙、广州两地分公司，支持跨区域年报协同。</p>
          </Card>
          <Card size="small" title="集团合并指标（2026 年度）" className="gp-card" style={{ marginTop: 12 }}>
            <div className="gp-totals">
              <div><span>资产总额</span><strong>{totals.assets?.toLocaleString()} <em>万元</em></strong></div>
              <div><span>营业收入</span><strong>{totals.revenue?.toLocaleString()} <em>万元</em></strong></div>
              <div><span>纳税总额</span><strong>{totals.tax?.toLocaleString()} <em>万元</em></strong></div>
              <div><span>从业人数</span><strong>{totals.employees?.toLocaleString()} <em>人</em></strong></div>
            </div>
          </Card>
        </Col>
      </Row>
    </>
  )

  const membersTab = (
    <>
      <div className={`sp-batchbar ${selected.length ? 'active' : ''}`}>
        <span className="sp-batch-count">已选 <b>{selected.length}</b> 户</span>
        <Button type="primary" icon={<CloudUploadOutlined />} disabled={!selected.length} onClick={submit}>
          一键批量申报
        </Button>
        <Button disabled={!selected.length} onClick={withdraw}>批量撤回修改</Button>
        <Button icon={<EditOutlined />} disabled={!selected.length} onClick={() => setEditOpen(true)}>共性字段批量修改</Button>
        <Button icon={<ExportOutlined />} onClick={exportMembers}>导出汇总表</Button>
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
        <span className="sp-batch-tip">支持一次选择多个分支机构，统一提交 / 撤回 / 维护共性信息</span>
      </div>

      <Table
        rowKey="id"
        size="small"
        className="sp-table"
        loading={loading}
        dataSource={members}
        columns={columns}
        scroll={{ x: 1500 }}
        pagination={false}
        rowSelection={{ selectedRowKeys: selected, onChange: setSelected }}
      />
    </>
  )

  const analysisTab = (
    <>
      <Row gutter={12}>
        <Col span={12}>
          <Card size="small" title="成员行业营收贡献（万元）" className="gp-card">
            <BarChart data={(data?.by_industry || []).map(i => ({ name: i.name, value: i.revenue }))} unit=" 万元" showRate />
          </Card>
        </Col>
        <Col span={12}>
          <Card size="small" title="集团近五年资产与营收趋势（万元）" className="gp-card">
            <LineChart
              labels={(data?.trend || []).map(t => t.year)}
              series={[
                { name: '资产总额', data: (data?.trend || []).map(t => t.assets), color: '#2f7cf6' },
                { name: '营业收入', data: (data?.trend || []).map(t => t.revenue), color: '#13b5a6' },
              ]}
              unit="万元"
              height={210}
            />
            <p className="gp-note">2026 年为成员单位汇总口径，可在集团看板按季度追踪。</p>
          </Card>
        </Col>
      </Row>

      <Card size="small" title="集团年报汇总分析" className="gp-card" style={{ marginTop: 12 }}>
        <div className="gp-analysis">
          <div>
            <h4>合并口径</h4>
            <p>按成员单位年报数据自动汇总资产、营收、纳税、从业人数，支持总部与分支机构分层查看，避免重复统计。</p>
          </div>
          <div>
            <h4>异常联动</h4>
            <p>成员单位异常自动汇总到集团风险清单，并与监管端分级分类模型联动，形成「集团—成员」双向追溯。</p>
          </div>
          <div>
            <h4>批量作业</h4>
            <p>共性字段一次维护、多户复用；支持批量提交、撤回、导出，减少集团型企业重复填报工作量。</p>
          </div>
          <div>
            <h4>决策支持</h4>
            <p>按行业、区域、层级多维分析集团经营态势，为集团总部和监管部门提供年报数据全景视图。</p>
          </div>
        </div>
        <Space style={{ marginTop: 12 }}>
          <Button icon={<DownloadOutlined />} onClick={exportMembers}>导出集团年报汇总</Button>
          <Button icon={<AuditOutlined />} onClick={() => message.success('已生成集团年报分析报告（演示）')}>生成分析报告</Button>
        </Space>
      </Card>
    </>
  )

  return (
    <div className="group-page">
      <Card
        className="gp-hero"
        title={<span><ApartmentOutlined /> 集团化申报</span>}
        extra={<Space><Tag color="purple">{data?.group_name || '集团'}</Tag><Tag color="gold">演示数据</Tag></Space>}
      >
        <p className="gp-intro">
          面向集团型企业提供「总部统一管理 + 成员独立填报 + 数据自动汇总」的协同申报能力：
          支持分支机构台账、批量申报、共性字段复用、合并指标分析与异常联动预警。
        </p>
        <Tabs
          activeKey={tab}
          onChange={setTab}
          items={[
            { key: 'progress', label: <span><ApartmentOutlined /> 集团进度看板</span>, children: progressTab },
            { key: 'members', label: <span><CloudUploadOutlined /> 成员清单与批量申报</span>, children: membersTab },
            { key: 'analysis', label: <span><AuditOutlined /> 汇总分析</span>, children: analysisTab },
          ]}
        />
      </Card>

      <Modal
        title="共性字段批量修改"
        open={editOpen}
        onCancel={() => setEditOpen(false)}
        onOk={saveCommon}
        okText={`应用到 ${selected.length} 户成员`}
      >
        <p className="gp-modal-tip">批量修改仅影响所选成员，集团总部可统一维护联络人与联系方式，修改留痕可追溯。</p>
        <Form form={form} layout="vertical" initialValues={{ field: 'contact' }}>
          <Form.Item name="field" label="修改字段" rules={[{ required: true }]}>
            <Select options={[{ label: '联络人', value: 'contact' }, { label: '联系电话', value: 'phone' }]} />
          </Form.Item>
          <Form.Item name="value" label="修改为" rules={[{ required: true, message: '请输入修改值' }]}>
            <Input placeholder="例如：陈志远 / 13800001234" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}

export default function GroupPage({ standalone = false, rail = 'enterprise' }) {
  if (!standalone) return <GroupContent />
  return (
    <GovShell rail={rail} subtitle="集团化申报 · 企业端">
      <GroupContent />
    </GovShell>
  )
}
