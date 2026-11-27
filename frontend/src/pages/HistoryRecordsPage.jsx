import React, { useState, useEffect } from 'react'
import {
  Card, Table, Tag, Typography, Space, Button, Modal, Descriptions,
  Spin, message, Empty, Popconfirm,
} from 'antd'
import {
  FileTextOutlined, EyeOutlined, ReloadOutlined, DeleteOutlined,
} from '@ant-design/icons'
import { apiClient } from '../services/api'

const { Text, Paragraph } = Typography

const STATUS_TAG = {
  not_filled: { color: 'default', label: '未填报' },
  filling:   { color: 'blue',    label: '填报中' },
  submitted: { color: 'green',   label: '已提交' },
}

// 兼容后端旧值：draft / my_filled / rejected 等均映射到三种用户态
const normalizeStatus = (s) => {
  if (s === 'submitted') return 'submitted'
  if (s === 'my_filled' || s === 'draft' || s === 'filling') return 'filling'
  return 'not_filled'
}

export default function HistoryRecordsPage() {
  const [records, setRecords] = useState([])
  const [loading, setLoading] = useState(false)
  const [preview, setPreview] = useState(null)
  const [detail, setDetail] = useState(null)
  const [selectedRowKeys, setSelectedRowKeys] = useState([])
  const [deleting, setDeleting] = useState(false)

  const rowKey = (r) => `${r.template_id}-${r.id}`

  const fetchData = async () => {
    try {
      setLoading(true)
      const res = await apiClient.getMyRecords()
      setRecords(res.data || [])
      setSelectedRowKeys([])
    } catch (e) {
      message.error('加载历史填报记录失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetchData() }, [])

  const openDetail = (r) => {
    setPreview(r)
    setDetail(r)
  }

  const handleDeleteOne = async (r) => {
    setDeleting(true)
    try {
      const res = await apiClient.deleteMyRecord(r.id)
      message.success(res.message || '记录已删除')
      fetchData()
    } catch (e) {
      message.error('删除失败：' + (e.response?.data?.message || e.message))
    } finally {
      setDeleting(false)
    }
  }

  const handleBatchDelete = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请先勾选要删除的记录')
      return
    }
    const ids = records
      .filter(r => selectedRowKeys.includes(rowKey(r)))
      .map(r => r.id)
    setDeleting(true)
    try {
      const res = await apiClient.batchDeleteMyRecords(ids)
      message.success(res.message || `已删除 ${ids.length} 条记录`)
      fetchData()
    } catch (e) {
      message.error('批量删除失败：' + (e.response?.data?.message || e.message))
    } finally {
      setDeleting(false)
    }
  }

  const columns = [
    {
      title: '编号',
      dataIndex: 'id',
      key: 'id',
      width: 90,
    },
    {
      title: '表单名称',
      dataIndex: 'template_name',
      key: 'template_name',
      width: 220,
      render: (text, r) => (
        <a onClick={() => openDetail(r)} style={{ fontWeight: 600 }}>
          <FileTextOutlined style={{ color: '#1677ff', marginRight: 6 }} />
          {text || `模板 #${r.template_id}`}
        </a>
      ),
    },
    {
      title: '创建人',
      dataIndex: 'user_display_name',
      key: 'creator',
      width: 140,
      render: (_, r) => r.user_display_name || r.user_username || (r.is_owner ? '我' : `用户 #${r.user_id}`),
    },
    {
      title: '字段数',
      dataIndex: 'data',
      key: 'field_count',
      width: 80,
      render: (data) => Object.keys(data || {}).length,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 110,
      render: (s) => {
        const k = normalizeStatus(s)
        const t = STATUS_TAG[k]
        return <Tag color={t.color}>{t.label}</Tag>
      },
    },
    {
      title: '填报时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
    },
    {
      title: '最近更新',
      dataIndex: 'updated_at',
      key: 'updated_at',
      width: 180,
    },
    {
      title: '操作',
      key: 'op',
      width: 150,
      render: (_, r) => (
        <Space size={4}>
          <Button size="small" type="link" icon={<EyeOutlined />} onClick={() => openDetail(r)}>
            查看
          </Button>
          <Popconfirm
            title={`确定删除「${r.template_name || `记录 #${r.id}`}」吗？`}
            okText="删除"
            okButtonProps={{ danger: true }}
            cancelText="取消"
            onConfirm={() => handleDeleteOne(r)}
          >
            <Button size="small" type="link" danger icon={<DeleteOutlined />}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ]

  return (
    <div style={{ padding: 16, background: '#f5f7fa', minHeight: 'calc(100vh - 120px)' }}>
      <div style={{ marginBottom: 12, display: 'flex', justifyContent: 'space-between' }}>
        <div style={{ fontSize: 18, fontWeight: 600 }}>
          我的历史填报记录
          <Tag color="blue" style={{ marginLeft: 8 }}>{records.length} 条</Tag>
        </div>
        <Space>
          <Popconfirm
            title={`确定删除所选 ${selectedRowKeys.length} 条记录吗？`}
            okText="删除"
            okButtonProps={{ danger: true }}
            cancelText="取消"
            onConfirm={handleBatchDelete}
            disabled={selectedRowKeys.length === 0}
          >
            <Button
              danger
              icon={<DeleteOutlined />}
              loading={deleting}
              disabled={selectedRowKeys.length === 0}
            >
              批量删除 {selectedRowKeys.length > 0 ? `(${selectedRowKeys.length})` : ''}
            </Button>
          </Popconfirm>
          <Text type="secondary" style={{ fontSize: 12 }}>
            这些记录可在新版智能填报时自动回填基础信息
          </Text>
          <Button icon={<ReloadOutlined />} onClick={fetchData}>刷新</Button>
        </Space>
      </div>

      <Card bodyStyle={{ padding: 0 }}>
        {loading ? (
          <div style={{ textAlign: 'center', padding: 60 }}><Spin size="large" /></div>
        ) : (
          <Table
            columns={columns}
            dataSource={records}
            rowKey={rowKey}
            rowSelection={{
              selectedRowKeys,
              onChange: (keys) => setSelectedRowKeys(keys),
            }}
            pagination={false}
            locale={{
              emptyText: <Empty description="暂无历史填报记录" />,
            }}
          />
        )}
      </Card>

      {/* 详情预览 */}
      <Modal
        title={
          <Space>
            <FileTextOutlined style={{ color: '#1677ff' }} />
            <span>{preview?.template_name || '记录详情'}</span>
          </Space>
        }
        open={!!preview}
        onCancel={() => { setPreview(null); setDetail(null) }}
        footer={null}
        width={720}
      >
        {detail && (
          <Space direction="vertical" style={{ width: '100%' }} size={12}>
            <Descriptions size="small" column={2}>
              <Descriptions.Item label="模板 ID">{detail.template_id}</Descriptions.Item>
              <Descriptions.Item label="记录 ID">{detail.id}</Descriptions.Item>
              <Descriptions.Item label="状态">
                {(() => { const k = normalizeStatus(detail.status); const t = STATUS_TAG[k]; return <Tag color={t.color}>{t.label}</Tag> })()}
              </Descriptions.Item>
              <Descriptions.Item label="创建人">
                {detail.user_display_name || detail.user_username || `用户 #${detail.user_id}`}
              </Descriptions.Item>
              <Descriptions.Item label="填报时间">{detail.created_at}</Descriptions.Item>
              <Descriptions.Item label="最近更新">{detail.updated_at}</Descriptions.Item>
            </Descriptions>
            <Card size="small" title="填报内容（按信息项分组）" bodyStyle={{ maxHeight: 360, overflow: 'auto' }}>
              {Object.entries(detail.data || {}).map(([k, v]) => (
                <div key={k} style={{ padding: '4px 0', borderBottom: '1px dashed #f0f0f0' }}>
                  <Text type="secondary" style={{ fontSize: 12 }}>{k}</Text>
                  <Paragraph style={{ margin: '2px 0 0', fontSize: 13 }}>{String(v ?? '')}</Paragraph>
                </div>
              ))}
            </Card>
          </Space>
        )}
      </Modal>
    </div>
  )
}
