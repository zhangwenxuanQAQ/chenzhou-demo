import React, { useState, useEffect, useMemo } from 'react'
import {
  Table, Button, Space, Tag, Modal, Form, Input,
  message, Popconfirm, Card, Row, Col, Statistic,
  Tooltip, Select, Badge
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, LockOutlined,
  EditOutlined, SafetyOutlined, KeyOutlined,
  CopyOutlined, UserOutlined, PhoneOutlined
} from '@ant-design/icons'
import apiClient from '../services/api'
import { useAuth } from '../context'
import SearchBar from '../components/SearchBar'

const ROLE_LABELS = {
  admin: '超级管理员',
  agent_admin: '智能体管理员',
  model_admin: '模型管理员',
  bot_admin: '机器人管理员',
  supervisor: '监管员',
  user: '普通用户',
}
const ROLE_COLORS = {
  admin: 'red',
  agent_admin: 'blue',
  model_admin: 'green',
  bot_admin: 'orange',
  supervisor: 'purple',
  user: 'default',
}

export default function UserPage() {
  const { user: currentUser } = useAuth()
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [modalOpen, setModalOpen] = useState(false)
  const [editingUser, setEditingUser] = useState(null)
  const [apiKeyModal, setApiKeyModal] = useState(null)
  const [search, setSearch] = useState({})
  const [form] = Form.useForm()

  const isAdmin = currentUser?.role === 'admin'

  const filteredUsers = useMemo(() => {
    const s = search || {}
    const u = (s.username || '').toLowerCase()
    const d = (s.display_name || '').toLowerCase()
    return (users || []).filter((x) => {
      if (u && !(x.username || '').toLowerCase().includes(u) && !(x.display_name || '').toLowerCase().includes(u)) return false
      if (d && !(x.display_name || '').toLowerCase().includes(d)) return false
      return true
    })
  }, [users, search])

  const loadUsers = async () => {
    setLoading(true)
    try {
      const res = await apiClient.getUsers()
      setUsers(res.data || [])
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { if (isAdmin) loadUsers() }, [isAdmin])

  const openCreate = () => {
    setEditingUser(null)
    form.resetFields()
    form.setFieldsValue({ role: 'user', status: 'active' })
    setModalOpen(true)
  }

  const openEdit = (record) => {
    setEditingUser(record)
    form.setFieldsValue(record)
    setModalOpen(true)
  }

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields()
      if (editingUser) {
        await apiClient.updateUser(editingUser.id, {
          display_name: values.display_name,
          phone: values.phone,
          email: values.email,
          role: values.role,
        })
        message.success('用户信息已更新')
      } else {
        // Inline password input
        const pwdInput = document.getElementById('new-user-pwd')
        const pwd = pwdInput?.value || ''
        if (pwd.length < 6) return message.error('密码至少6位')
        try {
          await apiClient.register({
            username: values.username,
            password: pwd,
            display_name: values.display_name,
            phone: values.phone,
            email: values.email,
          })
          message.success('用户创建成功')
          loadUsers()
        } catch (e) {
          message.error(e.response?.data?.detail || '创建失败')
        }
        return
      }
      setModalOpen(false)
      loadUsers()
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleToggleStatus = async (record) => {
    try {
      await apiClient.toggleUserStatus(record.id)
      message.success(record.status === 'active' ? '用户已禁用' : '用户已启用')
      loadUsers()
    } catch (e) {
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleRegenKey = async (record) => {
    try {
      const res = await apiClient.regenerateApiKey(record.id)
      setApiKeyModal({ user: record, key: res.data.api_key })
    } catch (e) {
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleViewKey = (record) => {
    setApiKeyModal({ user: record, key: record.api_key })
  }

  const copyKey = () => {
    if (apiKeyModal?.key) {
      navigator.clipboard.writeText(apiKeyModal.key).then(
        () => message.success('已复制到剪贴板')
      ).catch(() => message.info('请手动复制'))
    }
  }

  const columns = [
    {
      title: '用户名', dataIndex: 'username', key: 'username', width: 130,
      render: (t, r) => (
        <Space>
          <UserOutlined style={{ color: '#999' }} />
          <span style={{ fontWeight: 500 }}>{t}</span>
          {r.id === currentUser?.id && <Tag color="blue" style={{ fontSize: 10 }}>我</Tag>}
        </Space>
      )
    },
    {
      title: '显示名', dataIndex: 'display_name', key: 'display_name', width: 120,
      render: (t) => t || <span style={{ color: '#ccc' }}>—</span>
    },
    {
      title: '角色', dataIndex: 'role', key: 'role', width: 130,
      filters: Object.entries(ROLE_LABELS).map(([v, t]) => ({ text: t, value: v })),
      onFilter: (v, r) => r.role === v,
      render: (r) => <Tag color={ROLE_COLORS[r] || 'default'}>{ROLE_LABELS[r] || r}</Tag>
    },
    {
      title: '手机', dataIndex: 'phone', key: 'phone', width: 130,
      render: (t) => (
        <Space><PhoneOutlined style={{ color: '#bbb' }} /><span>{t || '—'}</span></Space>
      )
    },
    {
      title: '邮箱', dataIndex: 'email', key: 'email', width: 170, ellipsis: true,
      render: (t) => t || <span style={{ color: '#ccc' }}>—</span>
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 90,
      filters: [
        { text: '启用', value: 'active' },
        { text: '禁用', value: 'disabled' },
      ],
      onFilter: (v, r) => r.status === v,
      render: (s) => s === 'active'
        ? <Badge status="success" text="启用" />
        : <Badge status="error" text="禁用" />
    },
    { title: '注册日期', dataIndex: 'created_at', key: 'created_at', width: 160 },
    {
      title: '操作', key: 'actions', width: 180, fixed: 'right',
      render: (_, r) => (
        <Space size={4} wrap>
          <Tooltip title="查看 API Key">
            <Button type="text" size="small" icon={<KeyOutlined />}
              onClick={() => handleViewKey(r)} disabled={!isAdmin} />
          </Tooltip>
          <Popconfirm title="确定重置 API Key？旧Key将失效" onConfirm={() => handleRegenKey(r)}>
            <Tooltip title="重置 API Key">
              <Button type="text" size="small" icon={<SafetyOutlined />} disabled={!isAdmin} />
            </Tooltip>
          </Popconfirm>
          {isAdmin && (
            <Tooltip title={r.status === 'active' ? '禁用' : '启用'}>
              <Button type="text" size="small" icon={<LockOutlined />}
                danger={r.status === 'active'}
                onClick={() => handleToggleStatus(r)}
                disabled={r.id === currentUser?.id} />
            </Tooltip>
          )}
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />} onClick={() => openEdit(r)} />
          </Tooltip>
        </Space>
      )
    },
  ]

  return (
    <div className="admin-panel">
      <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600, marginBottom: 16 }}>
        用户
        {!isAdmin && <span style={{ color: '#faad14', marginLeft: 8, fontSize: 13, fontWeight: 'normal' }}>（当前非管理员，部分操作受限）</span>}
      </h2>

      <Space wrap align="center" size={8} style={{ width: '100%', marginBottom: 12 }}>
        <SearchBar
          fields={[{ key: 'username', tip: '按用户名/显示名搜索' }, { key: 'display_name', tip: '按显示名搜索' }]}
          onSearch={setSearch}
          onCancel={() => setSearch({})}
        />
        <Button icon={<ReloadOutlined />} onClick={loadUsers}>刷新</Button>
        {isAdmin && <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建用户</Button>}
      </Space>

      <Table
        columns={columns}
        dataSource={filteredUsers}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 15, showTotal: (t) => `共 ${t} 名用户`, position: ['bottomCenter'] }}
        size="small"
      />

      {/* Create/Edit Modal */}
      <Modal
        title={editingUser ? `编辑用户 - ${editingUser.username}` : '新建用户'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSubmit}
        okText={editingUser ? '保存' : '创建'}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        <Form form={form} layout="vertical">
          {!editingUser && (
            <>
              <Form.Item label="用户名 *" name="username" rules={[{ required: true }]}>
                <Input placeholder="登录用户名" />
              </Form.Item>
              <Form.Item label="初始密码 *" required>
                <Input.Password id="new-user-pwd" placeholder="至少6位" />
              </Form.Item>
            </>
          )}
          <Form.Item label="显示名" name="display_name">
            <Input placeholder="用户显示名" />
          </Form.Item>
          <Form.Item label="手机号" name="phone">
            <Input placeholder="手机号码" />
          </Form.Item>
          <Form.Item label="邮箱" name="email">
            <Input placeholder="电子邮箱" />
          </Form.Item>
          {isAdmin && (
            <Form.Item label="角色" name="role" rules={[{ required: true }]}>
              <Select options={Object.entries(ROLE_LABELS).map(([v, t]) => ({ label: t, value: v }))} />
            </Form.Item>
          )}
        </Form>
      </Modal>

      {/* API Key Modal */}
      <Modal
        title="API Key"
        open={!!apiKeyModal}
        onCancel={() => setApiKeyModal(null)}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
        footer={[
          <Button key="close" onClick={() => setApiKeyModal(null)}>关闭</Button>,
          <Button key="copy" type="primary" icon={<CopyOutlined />} onClick={copyKey}>复制</Button>
        ]}
      >
        {apiKeyModal && (
          <div>
            <p style={{ color: '#666', fontSize: 13, marginBottom: 12 }}>
              用户 <b>{apiKeyModal.user.username}</b> 的 API Key：
            </p>
            <Input.TextArea
              value={apiKeyModal.key}
              readOnly
              autoSize={{ minRows: 2, maxRows: 4 }}
              style={{ fontFamily: 'monospace', fontSize: 13 }}
            />
            <p style={{ color: '#faad14', fontSize: 12, marginTop: 8 }}>
              注意：请勿分享此 Key。该 Key 用于请求头 X-API-Key 鉴权。
            </p>
          </div>
        )}
      </Modal>
    </div>
  )
}
