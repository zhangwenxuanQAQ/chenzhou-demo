import React, { useState, useEffect, useRef } from 'react'
import {
  Tabs, Form, Input, Button, Table, Card, Statistic,
  Row, Col, Tag, Space, message, Modal, Descriptions,
  Empty, Spin, Tooltip, Select, Badge, Popconfirm
} from 'antd'
import {
  FileTextOutlined, PlusOutlined, DeleteOutlined,
  ReloadOutlined, EyeOutlined, DownloadOutlined
} from '@ant-design/icons'
import apiClient from '../services/api'
import { useAuth } from '../context'

const REPORT_TYPES = [
  { key: 'enterprise_summary', label: '企业年报摘要', desc: '汇总单个企业所有填报记录，生成结构化的年报摘要报告' },
  { key: 'supervision_report', label: '监管报告', desc: '基于监管任务执行情况，生成监管工作分析报告' },
  { key: 'region_analysis', label: '区域分析', desc: '基于多个区域填报数据，生成区域发展对比分析报告' },
  { key: 'risk_report', label: '风险扫描报告', desc: '对填报数据进行风险扫描，输出异常数据风险提示' },
]

const REPORT_STATUS = {
  generating: { color: 'processing', text: '生成中' },
  completed: { color: 'success', text: '已完成' },
  failed: { color: 'error', text: '生成失败' },
}

// Backend returns category (report type) and content_json
const REPORT_TYPE_LABEL = {
  enterprise_summary: '企业年报摘要',
  supervision_report: '监管报告',
  region_analysis: '区域分析',
  risk_report: '风险扫描报告',
}

export default function ReportPage() {
  const { user } = useAuth()
  const [reports, setReports] = useState([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [genModalOpen, setGenModalOpen] = useState(false)
  const [detailModal, setDetailModal] = useState(null)
  const [filterType, setFilterType] = useState()
  const [form] = Form.useForm()
  const genTimerRef = useRef(null)

  const loadReports = async (category) => {
    setLoading(true)
    try {
      const res = await apiClient.getReports()
      let data = res.data || []
      if (category) data = data.filter(r => r.category === category)
      setReports(data)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadReports() }, [])

  useEffect(() => {
    return () => { if (genTimerRef.current) clearInterval(genTimerRef.current) }
  }, [])

  const handleGenerate = async () => {
    let values
    try {
      values = await form.validateFields()
    } catch { return }
    setGenerating(true)
    try {
      const res = await apiClient.generateReport({
        report_type: values.report_type,
        extra: {
          entity_name: values.entity_name || '',
          region: values.region || '',
        }
      })
      if (res.code === 0) {
        message.success('报告生成成功')
        setGenModalOpen(false)
        form.resetFields()
        loadReports()
        setDetailModal(res.data) // directly show result
      } else {
        message.error(res.message || '报告生成失败')
      }
      setGenerating(false)
    } catch (e) {
      message.error(e.response?.data?.detail || '报告生成失败')
      setGenerating(false)
    }
  }

  const handleDelete = (id) => {
    Modal.confirm({
      title: '确认删除',
      content: '删除后不可恢复，是否继续？',
      onOk: async () => {
        try {
          await apiClient.deleteReport(id)
          message.success('报告已删除')
          loadReports()
        } catch (e) {
          message.error(e.response?.data?.detail || '删除失败')
        }
      }
    })
  }

  const columns = [
    { title: '序号', key: 'id', width: 60, render: (_, r) => r.id },
    {
      title: '报告类型', key: 'type', width: 140,
      render: (_, r) => REPORT_TYPE_LABEL[r.category] || r.category,
      filters: REPORT_TYPES.map(x => ({ text: x.label, value: x.key })),
      onFilter: (v, r) => r.category === v,
    },
    { title: '标题', dataIndex: 'title', key: 'title', ellipsis: true },
    {
      title: '生成时间', dataIndex: 'created_at', key: 'created_at', width: 170
    },
    {
      title: '操作', key: 'actions', width: 150, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="查看详情">
            <Button type="text" size="small" icon={<EyeOutlined />}
              onClick={() => setDetailModal(r)} />
          </Tooltip>
          <Popconfirm title="确定删除该报告？" onConfirm={() => handleDelete(r.id)}>
            <Tooltip title="删除">
              <Button type="text" size="small" danger icon={<DeleteOutlined />} />
            </Tooltip>
          </Popconfirm>
        </Space>
      )
    },
  ]

  return (
    <div className="admin-panel">
      <div style={{ display: 'flex', justifyContent: 'flex-start', alignItems: 'center', marginBottom: 16 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>报告自动生成</h2>
          <p style={{ margin: '4px 0 0', color: '#666', fontSize: 13 }}>按各类等级、层级，自动生成各类分析报告</p>
        </div>
      </div>

      <Space wrap align="center" size={8} style={{ width: '100%', marginBottom: 12 }}>
        <Select placeholder="筛选类型" allowClear style={{ width: 180 }}
          options={REPORT_TYPES.map(x => ({ label: x.label, value: x.key }))}
          value={filterType}
          onChange={(v) => { setFilterType(v); loadReports(v) }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadReports()}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setGenModalOpen(true)}>
          生成报告
        </Button>
      </Space>

      {/* Quick stats */}
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}><Card size="small"><Statistic title="报告总数" value={reports.length} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="已完成" value={reports.filter(r => r.status === 'completed').length} valueStyle={{ color: '#52c41a' }} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="生成中" value={generating ? 1 : reports.filter(r => r.status === 'generating').length} valueStyle={{ color: '#1677ff' }} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="管理员" value={user?.role === 'admin' ? '是' : '否'} /></Card></Col>
      </Row>

      <Table
        columns={columns}
        dataSource={reports}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 份报告`, position: ['bottomCenter'] }}
        size="small"
        expandable={{
          expandedRowRender: (record) => {
            if (!record.content) return <Empty description="暂无内容" />
            return <pre style={{ whiteSpace: 'pre-wrap', margin: 0, fontSize: 13, background: '#fafafa', padding: 16, borderRadius: 4 }}>
              {typeof record.content === 'string' ? record.content : JSON.stringify(record.content, null, 2)}
            </pre>
          }
        }}
      />

      {/* Generate Modal */}
      <Modal
        title="生成分析报告"
        open={genModalOpen}
        onCancel={() => setGenModalOpen(false)}
        onOk={handleGenerate}
        confirmLoading={generating}
        okText="开始生成"
        width={520}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        <Form form={form} layout="vertical" initialValues={{ report_type: 'enterprise_summary' }}>
          <Form.Item label="报告类型" name="report_type" rules={[{ required: true, message: '请选择报告类型' }]}>
            <Select
              options={REPORT_TYPES.map(x => ({
                label: `${x.label}`,
                value: x.key,
                description: x.desc
              }))}
              optionRender={(opt) => (
                <div>
                  <div>{opt.label}</div>
                  <div style={{ color: '#999', fontSize: 12 }}>{opt.data?.description}</div>
                </div>
              )}
            />
          </Form.Item>
          <Form.Item label="企业/组织名称（可选）" name="entity_name">
            <Input placeholder="例如：郴州市示例科技有限公司" />
          </Form.Item>
          <Form.Item label="区域（可选，区域分析时填写）" name="region">
            <Select placeholder="选择区域" allowClear
              options={[
                { label: '苏仙区', value: '苏仙区' },
                { label: '北湖区', value: '北湖区' },
                { label: '桂阳县', value: '桂阳县' },
                { label: '嘉禾县', value: '嘉禾县' },
                { label: '宜章县', value: '宜章县' },
              ]}
            />
          </Form.Item>
        </Form>
      </Modal>

      {/* Detail Modal */}
      <Modal
        title={detailModal?.title || '报告详情'}
        open={!!detailModal}
        onCancel={() => setDetailModal(null)}
        footer={[
          <Button key="close" onClick={() => setDetailModal(null)}>关闭</Button>
        ]}
        width={900}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        {detailModal && (
          <div>
            <Descriptions column={2} bordered size="small" style={{ marginBottom: 16 }}>
              <Descriptions.Item label="报告类型">
                {REPORT_TYPE_LABEL[detailModal.category] || detailModal.category}
              </Descriptions.Item>
              <Descriptions.Item label="标题">{detailModal.title}</Descriptions.Item>
              <Descriptions.Item label="生成时间">{detailModal.created_at}</Descriptions.Item>
            </Descriptions>
            <div style={{ border: '1px solid #f0f0f0', borderRadius: 6, padding: 16, background: '#fafafa' }}>
              <h4 style={{ marginBottom: 12 }}>报告内容</h4>
              <div style={{ maxHeight: 480, overflowY: 'auto', fontSize: 13, lineHeight: 1.8 }}>
                {detailModal.content && Object.keys(detailModal.content).length > 0 ? (
                  <div>
                    {Object.entries(detailModal.content).map(([k, v]) => (
                      <div key={k} style={{ marginBottom: 16 }}>
                        <b style={{ color: '#1677ff' }}>{k}：</b>
                        <span style={{ color: '#333' }}>{typeof v === 'string' ? v : JSON.stringify(v)}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <span style={{ color: '#ccc' }}>暂无内容</span>
                )}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
