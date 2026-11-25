import React, { useState, useEffect, useCallback, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Table, Button, Modal, Form, Input, Tag, Space, Avatar, Tooltip, Popconfirm,
  App,
} from 'antd'
import {
  PlusOutlined, EditOutlined, DeleteOutlined,
  RobotOutlined, ReloadOutlined,
} from '@ant-design/icons'
import { apiClient } from '../services/api'
import SearchBar from '../components/SearchBar'

const { TextArea } = Input

export default function AgentPage() {
  const [agents, setAgents] = useState([])
  const [loading, setLoading] = useState(true)
  const [visible, setVisible] = useState(false)
  const [saving, setSaving] = useState(false)
  const [editing, setEditing] = useState(null)
  const [search, setSearch] = useState({})
  const [form] = Form.useForm()
  const { message } = App.useApp()
  const navigate = useNavigate()

  const filteredAgents = useMemo(() => {
    const s = search || {}
    const n = (s.name || '').toLowerCase()
    const d = (s.description || '').toLowerCase()
    return (agents || []).filter((a) => {
      if (n && !(a.name || '').toLowerCase().includes(n)) return false
      if (d && !(a.description || '').toLowerCase().includes(d)) return false
      return true
    })
  }, [agents, search])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiClient.getAgents()
      setAgents(res.data || [])
    } catch (e) {
      message.error(`加载智能体失败：${e.message}`)
    } finally {
      setLoading(false)
    }
  }, [message])

  useEffect(() => { load() }, [load])

  const onAdd = () => {
    setEditing(null)
    form.resetFields()
    setVisible(true)
  }

  const onEdit = (a) => {
    setEditing(a)
    form.setFieldsValue({
      name: a.name,
      description: a.description || '',
    })
    setVisible(true)
  }

  const onDelete = (a) => {
    Modal.confirm({
      title: '确认删除',
      content: `确定删除智能体「${a.name}」吗？删除后无法恢复。`,
      okText: '删除', okButtonProps: { danger: true },
      onOk: async () => {
        try {
          await apiClient.deleteAgent(a.name)
          message.success('智能体已删除')
          await load()
        } catch (e) {
          message.error(`删除失败：${e.response?.data?.detail || e.message}`)
        }
      },
    })
  }

  const onSave = async () => {
    try {
      const values = await form.validateFields()
      setSaving(true)
      if (editing) {
        await apiClient.updateAgent(editing.name, {
          new_name: values.name,
          description: values.description,
        })
        message.success('智能体已更新')
      } else {
        await apiClient.createAgent(values)
        message.success('智能体创建成功')
      }
      setVisible(false)
      await load()
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || e.message)
    } finally {
      setSaving(false)
    }
  }

  const columns = [
    {
      title: '名称', key: 'name', width: 220,
      render: (_, r) => (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Avatar size={28} style={{ background: '#f0f5ff', color: '#1d39c4', fontSize: 14 }} icon={<RobotOutlined />} />
          <a
            onClick={() => navigate(`/agents/${encodeURIComponent(r.name)}`)}
            style={{ fontWeight: 500, color: '#1d39c4' }}
          >
            {r.name}
          </a>
          {r.is_default && <Tag color="gold" style={{ margin: 0 }}>默认</Tag>}
        </div>
      ),
    },
    {
      title: '描述', dataIndex: 'description',
      ellipsis: { showTitle: false },
      render: (v) => (
        <Tooltip title={v} placement="topLeft">
          <span style={{ color: '#666', fontSize: 12 }}>{v ? (v.length > 50 ? v.slice(0, 50) + '…' : v) : '—'}</span>
        </Tooltip>
      ),
    },
    { title: '模型', dataIndex: 'model', width: 180, render: v => v || '—' },
    {
      title: '技能数', dataIndex: 'skill_count', width: 80,
      align: 'center',
      render: v => (v === 0 || v === undefined) ? '—' : v,
    },
    {
      title: '工具数', dataIndex: 'tool_count', width: 80,
      align: 'center',
      render: v => (v === 0 || v === undefined) ? '—' : v,
    },
    {
      title: '创建时间', dataIndex: 'created_at', width: 160,
      render: v => v || '—',
    },
    {
      title: '更新时间', dataIndex: 'updated_at', width: 160,
      render: v => v || '—',
    },
    {
      title: '路径', dataIndex: 'path', width: 240,
      ellipsis: true,
      render: v => v ? <code style={{ fontSize: 12 }}>{v}</code> : '—',
    },
    {
      title: '操作', key: 'action', width: 170, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />} onClick={() => onEdit(r)} />
          </Tooltip>
          <Popconfirm title="确定删除该智能体？" onConfirm={() => onDelete(r)} disabled={r.is_default}>
            <Tooltip title={r.is_default ? '默认智能体不可删除' : '删除'}>
              <Button type="text" size="small" danger icon={<DeleteOutlined />} disabled={r.is_default} />
            </Tooltip>
          </Popconfirm>
        </Space>
      ),
    },
  ]

  return (
    <div className="admin-panel">
      <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600, marginBottom: 16 }}>智能体</h2>

      <Space wrap align="center" size={8} style={{ width: '100%', marginBottom: 12 }}>
        <SearchBar
          fields={[{ key: 'name', tip: '按名称搜索智能体' }, { key: 'description', tip: '按描述搜索' }]}
          onSearch={setSearch}
          onCancel={() => setSearch({})}
        />
        <Button icon={<ReloadOutlined />} onClick={() => load()}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={onAdd}>创建智能体</Button>
      </Space>

      <Table
        columns={columns}
        dataSource={filteredAgents}
        rowKey="name"
        loading={loading}
        pagination={{ defaultPageSize: 10, showSizeChanger: true, showTotal: (t) => `共 ${t} 个智能体`, position: ['bottomCenter'] }}
        size="small"
      />

      <Modal
        title={editing ? `编辑智能体「${editing.name}」` : '创建智能体'}
        open={visible} onCancel={() => setVisible(false)} onOk={onSave}
        confirmLoading={saving}
        okText={editing ? '保存' : '创建'} cancelText="取消"
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ clone_from: 'default' }}>
          {!editing && (
            <Form.Item
              name="name" label="智能体名称"
              rules={[
                { required: true, message: '请输入智能体名称' },
                { pattern: /^[a-z0-9][a-z0-9_-]*$/, message: '仅限小写字母、数字、连字符，且以字母或数字开头' },
              ]}
            >
              <Input placeholder="例如：annual-report-assistant" maxLength={64} />
            </Form.Item>
          )}
          {editing && !editing.is_default && (
            <Form.Item
              name="new_name" label="新名称（可选）"
              extra="留空表示保持原名称；如修改将重命名目录"
              rules={[{ pattern: /^[a-z0-9][a-z0-9_-]*$/, message: '仅限小写字母、数字、连字符' }]}
            >
              <Input placeholder={`${editing.name}`} />
            </Form.Item>
          )}
          {editing && editing.is_default && (
            <Form.Item label="智能体名称">
              <Input value="default" disabled prefix={<span style={{ color: '#999' }}>{'default'}</span>} />
            </Form.Item>
          )}
          <Form.Item
            name="description" label="描述"
            extra="最多 200 字，用于列表概览"
          >
            <TextArea rows={3} maxLength={200} showCount placeholder="描述该智能体的定位与能力（可选）" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
