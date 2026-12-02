import React, { useState, useEffect, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Button, Input, Select, Table, Modal, Form, Tag, Progress, message,
  Popconfirm, Empty, Space, Spin, Tooltip,
} from 'antd'
import {
  PlusOutlined, SearchOutlined, ReloadOutlined, FileTextOutlined, EditOutlined,
  DeleteOutlined, ArrowLeftOutlined, EyeOutlined, DownloadOutlined,
} from '@ant-design/icons'
import { useAuth } from '../../context'
import apiClient from '../../services/api'
import GovShell, { GovSectionTitle } from './GovShell'
import CompletedReportModal, { downloadReportPdf } from './CompletedReportModal'
import './AnnualReportList.css'

const STATUS_META = {
  draft: { label: '未填写', color: 'default' },
  filling: { label: '填报中', color: 'processing' },
  pending: { label: '待公示', color: 'warning' },
  published: { label: '已公示', color: 'success' },
}

const { Option } = Select

/** 年度选项：上一年度开始往前 12 年，与年报填报实务一致 */
const YEARS = (() => {
  const end = new Date().getFullYear() - 1
  return Array.from({ length: 12 }, (_, i) => end - i)
})()

export default function AnnualReportList() {
  const nav = useNavigate()
  const { user, logout } = useAuth()
  const displayName = user?.display_name || user?.username || '经营主体'

  const [reports, setReports] = useState([])
  const [templates, setTemplates] = useState([])
  const [loading, setLoading] = useState(true)
  const [tplLoading, setTplLoading] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const [nameFilter, setNameFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [form] = Form.useForm()
  const [templateId, setTemplateId] = useState(null)
  // 已公示年报查看 / PDF 下载（详情渲染统一由 CompletedReportModal 负责）
  const [viewReport, setViewReport] = useState(null)
  const [pdfLoading, setPdfLoading] = useState(null)

  const loadReports = async () => {
    setLoading(true)
    try {
      const res = await apiClient.listAnnualReports()
      setReports(res.data || [])
    } catch (e) {
      message.error('年度报告列表加载失败，请稍后重试')
      setReports([])
    } finally {
      setLoading(false)
    }
  }

  const loadTemplates = async () => {
    setTplLoading(true)
    try {
      const res = await apiClient.getTemplates()
      const list = (res.data || []).filter(t => t.is_published !== 0)
      // 市监年报模板排在前面
      list.sort((a, b) => {
        const am = /市监年报/.test(a.name || '') ? 0 : 1
        const bm = /市监年报/.test(b.name || '') ? 0 : 1
        return am - bm || a.id - b.id
      })
      setTemplates(list)
    } catch (e) {
      message.error('表单模版加载失败，请检查服务是否正常')
      setTemplates([])
    } finally {
      setTplLoading(false)
    }
  }

  useEffect(() => { loadReports() }, [])

  const openCreate = () => {
    form.resetFields()
    form.setFieldsValue({ year: YEARS[0] })
    setTemplateId(null)
    setCreateOpen(true)
    if (!templates.length) loadTemplates()
  }

  // 已创建的「模版 + 年度」组合不能被再次选择
  const usedYears = useMemo(
    () => new Set(reports.filter(r => r.template_id === templateId).map(r => r.year)),
    [reports, templateId]
  )

  const handleCreate = async () => {
    let values
    try {
      values = await form.validateFields()
    } catch { return }
    const tpl = templates.find(t => t.id === values.templateId)
    if (!tpl) { message.error('请选择有效的表单模版'); return }
    if (usedYears.has(values.year)) {
      message.error(`「${tpl.name}」的 ${values.year} 年度报告已创建，每个表单及年份只能创建一次`)
      return
    }
    try {
      await apiClient.createAnnualReport({ template_id: values.templateId, year: values.year })
      message.success('年度报告创建成功')
      setCreateOpen(false)
      loadReports()
    } catch (e) {
      message.error(e.response?.data?.message || '创建失败，请稍后重试')
    }
  }

  const handleFill = (record) => {
    // 填报页具体逻辑后续接入，这里先打开填报界面并携带报告编号
    nav(`/u/filling?report=${record.id}`)
  }

  /** 下载 PDF：列表行图标与查看弹窗共用同一实现 */
  const handleDownload = async (record) => {
    if (!record) return
    setPdfLoading(record.id)
    await downloadReportPdf(record)
    setPdfLoading(null)
  }

  const filtered = useMemo(() => {
    const key = nameFilter.trim().toLowerCase()
    // 创建时间倒序（后端已排，这里兜底保证不同后端实例下顺序一致）
    return reports.filter(r => {
      if (key && !((r.name || '').toLowerCase().includes(key))) return false
      if (statusFilter !== 'all' && r.status !== statusFilter) return false
      return true
    }).sort((a, b) => {
      const ta = a.created_at || '', tb = b.created_at || ''
      if (ta !== tb) return String(tb).localeCompare(String(ta))
      return (Number(b.id) || 0) - (Number(a.id) || 0)
    })
  }, [reports, nameFilter, statusFilter])

  const columns = [
    {
      title: '序号', width: 60, align: 'center',
      render: (_, __, i) => i + 1,
    },
    {
      title: '报告名称', dataIndex: 'name', ellipsis: true,
      render: (t, r) => (
        <Space direction="vertical" size={0}>
          <a className="gov-link" onClick={() => handleFill(r)}
            style={{ fontWeight: 600, color: '#3b2f13' }}
            title={r.status === 'published' ? '点击查看已公示年报' : '点击进入报告填写'}>
            <FileTextOutlined style={{ color: '#b8860b', marginRight: 6 }} />{t}
          </a>
          <span style={{ fontSize: 11, color: '#999' }}>{r.template_name}</span>
        </Space>
      ),
    },
    {
      title: '版本', dataIndex: 'template_version', width: 90, align: 'center',
      render: (t) => <Tag className="gov-tag">{t || 'v1.0'}</Tag>,
    },
    {
      title: '年度', dataIndex: 'year', width: 100, align: 'center',
      render: (y) => `${y} 年度`,
    },
    {
      title: '进度', dataIndex: 'progress', width: 150,
      render: (p) => <Progress percent={Number(p) || 0} size="small" strokeColor="#b8860b" />,
    },
    {
      title: '填写状态', dataIndex: 'status', width: 100, align: 'center',
      render: (s) => {
        const m = STATUS_META[s] || STATUS_META.draft
        return <Tag color={m.color}>{m.label}</Tag>
      },
    },
    {
      title: '创建人', dataIndex: 'created_by', width: 130,
      render: (t) => t || '—',
    },
    {
      title: '创建时间', dataIndex: 'created_at', width: 165,
      render: (t) => t || '—',
    },
    {
      title: '操作', key: 'actions', width: 210, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          {/* 已公示：查看完整年报 + 下载 PDF；未公示：进入填写。
              不用 Fragment 包裹，保证 Space 对每个按钮生效 */}
          {r.status === 'published' && (
            <Button type="link" size="small" icon={<EyeOutlined />}
              onClick={() => setViewReport(r)}>查看完整年报</Button>
          )}
          {r.status === 'published' && (
            <Tooltip title="下载 PDF">
              <Button type="link" size="small" icon={<DownloadOutlined />}
                loading={pdfLoading === r.id} onClick={() => handleDownload(r)} />
            </Tooltip>
          )}
          {r.status !== 'published' && (
            <Button type="link" size="small" icon={<EditOutlined />}
              onClick={() => handleFill(r)}>填写</Button>
          )}
          <Popconfirm
            title="确定删除该年度报告？"
            description="将同步删除后端智能填报记录、历史填报数据及关联对话，且不可恢复。"
            okText="确认删除" cancelText="取消"
            okButtonProps={{ danger: true }}
            onConfirm={async () => {
              try {
                const res = await apiClient.deleteAnnualReport(r.id)
                const d = res.data || {}
                message.success(`已删除报告（智能填报 ${d.flow || 0} 条、历史填报 ${d.record || 0} 条）`)
                loadReports()
              } catch (e) { message.error('删除失败') }
            }}
          >
            <Button type="link" size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ]

  const handleLogout = () => { logout(); nav('/login') }

  return (
    <GovShell
      title="郴州市经营主体AI年报服务平台"
      titleSub=""
      englishTitle="Chenzhou Business Entity AI Annual Report Service Platform"
      user={{ ...user, display_name: displayName }}
      onLogout={handleLogout}
    >
      <div className="gov-card annual-report-list">
        <button className="gov-btn gov-btn-plain ar-back" onClick={() => nav('/u/home')}>
          <ArrowLeftOutlined /> 返回功能主页
        </button>

        <div className="ar-head">
          <div>
            <h2>年度报告填写</h2>
            <p>创建并管理本单位已创建的年度报告，每个表单模版及年度仅可创建一次。</p>
          </div>
          <Button type="primary" icon={<PlusOutlined />} className="ar-create-btn" onClick={openCreate}>
            创建报告
          </Button>
        </div>

        <GovSectionTitle extra={`共 ${filtered.length} / ${reports.length} 条记录`}>
          已创建的年度报告
        </GovSectionTitle>

        <div className="ar-filter-bar">
          <Input
            allowClear
            prefix={<SearchOutlined />}
            placeholder="按报告名称过滤"
            value={nameFilter}
            onChange={e => setNameFilter(e.target.value)}
            style={{ width: 280 }}
          />
          <Select
            value={statusFilter}
            onChange={setStatusFilter}
            style={{ width: 160 }}
            options={[
              { label: '全部状态', value: 'all' },
              ...Object.entries(STATUS_META).map(([v, m]) => ({ label: m.label, value: v })),
            ]}
          />
          <Button icon={<ReloadOutlined />} onClick={loadReports}>刷新</Button>
        </div>

        <Spin spinning={loading}>
          {!loading && !filtered.length ? (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="暂无年度报告，请点击「创建报告」开始填报"
              className="ar-empty"
            />
          ) : (
            <div className="gov-table-wrap">
              <Table
                columns={columns}
                dataSource={filtered}
                rowKey="id"
                size="small"
                pagination={{ pageSize: 10, showTotal: t => `共 ${t} 条`, position: ['bottomCenter'] }}
                scroll={{ x: 1100 }}
              />
            </div>
          )}
        </Spin>

        <Modal
          title="创建年度报告"
          open={createOpen}
          onOk={handleCreate}
          onCancel={() => setCreateOpen(false)}
          okText="创建"
          cancelText="取消"
          width={560}
          confirmLoading={false}
          className="ar-create-modal"
          destroyOnClose
        >
          <Form form={form} layout="vertical" style={{ marginTop: 18 }}>
            <Form.Item
              label="填报表单模版"
              name="templateId"
              rules={[{ required: true, message: '请选择填报表单模版' }]}
            >
              <Select
                loading={tplLoading}
                placeholder="请选择填报表单模版"
                onChange={(v) => { setTemplateId(v); form.setFieldsValue({ year: undefined }) }}
                showSearch
                optionFilterProp="children"
              >
                {templates.map(t => (
                  <Option key={t.id} value={t.id}>
                    {t.name}（{t.category || '年度报告'} · {t.current_version || 'v1.0'}）
                  </Option>
                ))}
              </Select>
            </Form.Item>
            <Form.Item
              label="年报年度"
              name="year"
              rules={[{ required: true, message: '请选择年报年度' }]}
              extra={templateId ? '灰色年度表示该模版的该年度已创建，不可重复选择' : '请先选择表单模版'}
            >
              <Select placeholder="请选择" style={{ width: '100%' }}>
                {YEARS.map(y => (
                  <Option key={y} value={y} disabled={usedYears.has(y)}>
                    {y}年度报告{usedYears.has(y) ? '（已创建）' : ''}
                  </Option>
                ))}
              </Select>
            </Form.Item>
            <div className="ar-create-tip">
              说明：同一表单模版与年报年度组合只能创建一次，创建后可在列表中继续填报。
            </div>
          </Form>
        </Modal>

        <CompletedReportModal
          open={!!viewReport}
          report={viewReport}
          onCancel={() => setViewReport(null)}
        />
      </div>
    </GovShell>
  )
}
