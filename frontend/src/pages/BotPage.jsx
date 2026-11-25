import React, { useState, useEffect, useMemo } from 'react'
import {
  Table, Button, Space, Tag, Modal, Form, Input,
  message, Popconfirm, Card, Row, Col, Statistic,
  Tooltip, Select, Badge
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, DeleteOutlined,
  EditOutlined, RobotOutlined, CheckCircleOutlined,
  SendOutlined, MessageOutlined
} from '@ant-design/icons'
import apiClient from '../services/api'
import SearchBar from '../components/SearchBar'

export default function BotPage() {
  const [bots, setBots] = useState([])
  const [agents, setAgents] = useState([])
  const [loading, setLoading] = useState(true)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form] = Form.useForm()
  const [search, setSearch] = useState({})

  const filteredBots = useMemo(() => {
    const s = search || {}
    const n = (s.name || '').toLowerCase()
    const d = (s.description || '').toLowerCase()
    return (bots || []).filter((b) => {
      if (n && !(b.name || '').toLowerCase().includes(n)) return false
      if (d && !(b.description || '').toLowerCase().includes(d)) return false
      return true
    })
  }, [bots, search])

  const loadData = async () => {
    setLoading(true)
    try {
      const [botsRes, agentsRes] = await Promise.all([
        apiClient.getBots(),
        apiClient.getAgents().catch(() => ({ data: [] }))
      ])
      setBots(botsRes.data || [])
      setAgents(agentsRes.data || [])
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadData() }, [])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({ greeting: '您好，请问有什么可以帮助您？' })
    setModalOpen(true)
  }

  const openEdit = (record) => {
    setEditing(record)
    form.setFieldsValue(record)
    setModalOpen(true)
  }

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields()
      const payload = {
        name: values.name,
        description: values.description,
        agent_id: values.agent_id,
        greeting: values.greeting,
        welcome_message: values.welcome_message,
      }
      if (editing) {
        await apiClient.updateBot(editing.id, payload)
        message.success('机器人配置已更新')
      } else {
        await apiClient.createBot(payload)
        message.success('机器人创建成功')
      }
      setModalOpen(false)
      loadData()
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleDelete = async (id) => {
    try {
      await apiClient.deleteBot(id)
      message.success('机器人已删除')
      loadData()
    } catch (e) {
      message.error(e.response?.data?.detail || '删除失败')
    }
  }

  const handlePublish = async (record) => {
    try {
      await apiClient.publishBot(record.id)
      message.success('机器人已发布')
      loadData()
    } catch (e) {
      message.error(e.response?.data?.detail || '发布失败')
    }
  }

  const handleUnpublish = async (record) => {
    try {
      await apiClient.unpublishBot(record.id)
      message.success('机器人已下架')
      loadData()
    } catch (e) {
      message.error(e.response?.data?.detail || '下架失败')
    }
  }

  const columns = [
    {
      title: '名称', dataIndex: 'name', key: 'name', width: 180,
      render: (t, r) => (
        <Space>
          <RobotOutlined style={{ color: r.is_published === 1 ? '#52c41a' : '#999' }} />
          <span style={{ fontWeight: 500 }}>{t}</span>
        </Space>
      )
    },
    {
      title: '描述', dataIndex: 'description', key: 'description', width: 140, ellipsis: true,
      render: (t) => t || <span style={{ color: '#ccc' }}>—</span>
    },
    {
      title: '关联智能体', dataIndex: 'agent_name', key: 'agent', width: 160,
      render: (t) => t || <Tag color="warning">未关联</Tag>
    },
    {
      title: '欢迎语', dataIndex: 'greeting', key: 'greeting', ellipsis: true,
      render: (t) => t ? <Tooltip title={t}><span>{t}</span></Tooltip> : <span style={{ color: '#ccc' }}>—</span>
    },
    {
      title: '发布状态', key: 'published', width: 110,
      filters: [
        { text: '已发布', value: 1 },
        { text: '未发布', value: 0 },
      ],
      onFilter: (v, r) => r.is_published === v,
      render: (_, r) => r.is_published === 1
        ? <Tag icon={<CheckCircleOutlined />} color="success">已发布</Tag>
        : <Tag icon={<SendOutlined />} color="default">草稿</Tag>
    },
    { title: '更新时间', dataIndex: 'updated_at', key: 'updated_at', width: 170 },
    {
      title: '操作', key: 'actions', width: 170, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          {r.is_published === 1 ? (
            <Tooltip title="下架">
              <Button type="text" size="small" danger icon={<SendOutlined />}
                onClick={() => handleUnpublish(r)} />
            </Tooltip>
          ) : (
            <Tooltip title="发布">
              <Button type="text" size="small" icon={<CheckCircleOutlined />}
                onClick={() => handlePublish(r)} />
            </Tooltip>
          )}
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />} onClick={() => openEdit(r)} />
          </Tooltip>
          <Popconfirm title="确定删除该机器人？" onConfirm={() => handleDelete(r.id)}>
            <Tooltip title="删除">
              <Button type="text" size="small" danger icon={<DeleteOutlined />} />
            </Tooltip>
          </Popconfirm>
        </Space>
      )
    }
  ]

  return (
    <div className="admin-panel">
      <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600, marginBottom: 16 }}>机器人</h2>

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}><Card size="small"><Statistic title="机器人总数" value={bots.length} prefix={<RobotOutlined />} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="已发布" value={bots.filter(b => b.is_published === 1).length} valueStyle={{ color: '#52c41a' }} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="草稿" value={bots.filter(b => b.is_published !== 1).length} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="已关联智能体" value={bots.filter(b => b.agent_id).length} /></Card></Col>
      </Row>

      <Space wrap align="center" size={8} style={{ width: '100%', marginBottom: 12 }}>
        <SearchBar
          fields={[{ key: 'name', tip: '按名称搜索机器人' }, { key: 'description', tip: '按描述搜索' }]}
          onSearch={setSearch}
          onCancel={() => setSearch({})}
        />
        <Button icon={<ReloadOutlined />} onClick={loadData}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建机器人</Button>
      </Space>

      <Table
        columns={columns}
        dataSource={filteredBots}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 个机器人`, position: ['bottomCenter'] }}
        size="small"
      />

      {/* Create/Edit Modal */}
      <Modal
        title={editing ? `编辑机器人 - ${editing.name}` : '新建机器人'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSubmit}
        okText="保存"
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
        width={560}
      >
        <Form form={form} layout="vertical">
          <Form.Item label="机器人名称 *" name="name" rules={[{ required: true, message: '请输入机器人名称' }]}>
            <Input placeholder="例如：年报告答助手" />
          </Form.Item>
          <Form.Item label="描述" name="description">
            <Input.TextArea rows={2} placeholder="机器人功能说明" />
          </Form.Item>
          <Form.Item label="关联智能体 *" name="agent_id" rules={[{ required: true, message: '请选择关联的智能体' }]}>
            <Select
              allowClear
              placeholder="选择关联的智能体"
              showSearch
              optionFilterProp="label"
              options={agents.map(a => ({ label: a.name, value: a.name }))}
            />
          </Form.Item>
          <Form.Item label="首条欢迎语" name="greeting">
            <Input placeholder="机器人开场白消息" />
          </Form.Item>
          <Form.Item label="补充说明（可选）" name="welcome_message">
            <Input.TextArea rows={2} placeholder="补充说明信息" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
