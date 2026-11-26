import React, { useState, useEffect, useMemo } from 'react'
import {
  Table, Button, Space, Tag, Modal, Form, Input, Row, Col, Divider,
  message, Popconfirm, Card, Statistic, DatePicker,
  Tooltip, Select, Badge
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, LockOutlined,
  EditOutlined, SafetyOutlined, KeyOutlined,
  CopyOutlined, UserOutlined, PhoneOutlined
} from '@ant-design/icons'
import dayjs from 'dayjs'
import apiClient from '../services/api'
import { useAuth } from '../context'
import SearchBar from '../components/SearchBar'

const ROLE_LABELS = {
  admin: '超级管理员',
  user: '普通用户',
}
const ROLE_COLORS = {
  admin: 'red',
  user: 'default',
}

const USER_TYPE_OPTIONS = [
  { label: '企业账号', value: 'enterprise' },
  { label: '个人账号', value: 'personal' },
]
const GENDER_OPTIONS = ['男', '女', '保密'].map(v => ({ label: v, value: v }))
// 企业类型：8 类经营主体（与对外演示门户一致）+ 原有工商登记类型
const COMPANY_TYPE_OPTIONS = [
  '私营公司', '非私营公司', '私营其他企业', '非私营其他企业',
  '私营分支机构', '非私营分支机构', '农民专业合作社', '个体工商户',
  '有限责任公司', '股份有限公司', '个人独资企业', '合伙企业', '其他',
].map(v => ({ label: v, value: v }))

export default function UserPage() {
  const { user: currentUser } = useAuth()
  const [users, setUsers] = useState([])
  const [roles, setRoles] = useState([])
  const [loading, setLoading] = useState(true)
  const [modalOpen, setModalOpen] = useState(false)
  const [editingUser, setEditingUser] = useState(null)
  const [apiKeyModal, setApiKeyModal] = useState(null)
  const [search, setSearch] = useState({})
  const [form] = Form.useForm()
  const [formUserType, setFormUserType] = useState('enterprise')

  const isAdmin = currentUser?.role === 'admin'

  const roleOptions = useMemo(() => {
    // 内置角色（admin/user）打 prioritized；自定义角色按 is_system 排其次
    const system = roles.filter(r => r.is_system)
    const custom = roles.filter(r => !r.is_system)
    return [
      ...system.map(r => ({ label: ROLE_LABELS[r.name] || r.name, value: r.name })),
      ...custom.map(r => ({ label: r.name, value: r.name })),
    ]
  }, [roles])

  const loadRoles = async () => {
    try {
      const res = await apiClient.getRoles()
      setRoles(res.data || [])
    } catch (e) { /* 静默：可选 */ }
  }

  const loadUsers = async () => {
    setLoading(true)
    try {
      const res = await apiClient.getUsers()
      setUsers(res.data || [])
      loadRoles()
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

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

  useEffect(() => { if (isAdmin) loadUsers() }, [isAdmin])

  const openCreate = () => {
    setEditingUser(null)
    form.resetFields()
    form.setFieldsValue({ role: 'user', status: 'active', user_type: 'enterprise' })
    setFormUserType('enterprise')
    setModalOpen(true)
  }

  const openEdit = (record) => {
    setEditingUser(record)
    const values = { ...record }
    if (values.established_date) values.established_date = dayjs(values.established_date)
    form.setFieldsValue(values)
    setFormUserType(record.user_type || 'enterprise')
    setModalOpen(true)
  }

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields()
      if (editingUser) {
        // established_date dayjs 序列化
        const payload = { ...values }
        if (payload.established_date && typeof payload.established_date === 'object'
          && payload.established_date.format) {
          payload.established_date = payload.established_date.format('YYYY-MM-DD')
        }
        await apiClient.updateUser(editingUser.id, payload)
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
            user_type: values.user_type || 'enterprise',
            company_type: values.company_type || '',
            unified_credit_code: values.unified_credit_code || '',
            legal_person: values.legal_person || '',
            registered_capital: values.registered_capital || '',
            business_scope: values.business_scope || '',
            established_date: values.established_date
              ? (typeof values.established_date.format === 'function'
                ? values.established_date.format('YYYY-MM-DD')
                : values.established_date)
              : '',
            business_phone: values.business_phone || '',
            business_address: values.business_address || '',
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
      title: '账号类型', dataIndex: 'user_type', key: 'user_type', width: 100,
      filters: USER_TYPE_OPTIONS.map(o => ({ text: o.label, value: o.value })),
      onFilter: (v, r) => r.user_type === v,
      render: (t) => t === 'personal'
        ? <Tag color="purple">个人账号</Tag>
        : <Tag color="blue">企业账号</Tag>
    },
    {
      title: '企业类型', dataIndex: 'company_type', key: 'company_type', width: 130,
      filters: COMPANY_TYPE_OPTIONS.map(o => ({ text: o.label, value: o.value })),
      onFilter: (v, r) => r.company_type === v,
      render: (t) => t
        ? <Tag color="gold">{t}</Tag>
        : <span style={{ color: '#ccc' }}>—</span>
    },
    {
      title: '性别/法人', dataIndex: 'user_type', key: 'legal_or_gender', width: 110,
      render: (_, r) => {
        if (r.user_type === 'personal') return r.gender || <span style={{ color: '#ccc' }}>—</span>
        return r.legal_person || <span style={{ color: '#ccc' }}>—</span>
      }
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
        destroyOnClose
        width={640}
      >
        <Form form={form} layout="vertical" initialValues={{ user_type: 'enterprise' }}>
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
          <Form.Item label="账号类型" name="user_type" rules={[{ required: true }]}>
            <Select
              options={USER_TYPE_OPTIONS}
              onChange={(v) => {
                setFormUserType(v)
                // 切类型时清掉对比类型字段，避免数据库被串改
                const clearKeys = v === 'personal'
                  ? ['unified_credit_code', 'legal_person', 'registered_capital', 'company_type',
                     'business_scope', 'established_date', 'business_phone', 'business_address']
                  : ['gender', 'company_name', 'address', 'id_card_no', 'occupation']
                form.setFieldsValue(Object.fromEntries(clearKeys.map(k => [k, undefined])))
              }}
            />
          </Form.Item>
          {formUserType === 'personal' ? (
            <>
              <Divider orientation="left" plain style={{ margin: '8px 0 8px' }}>个人账号信息</Divider>
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item name="gender" label="性别">
                    <Select options={GENDER_OPTIONS} placeholder="请选择" allowClear />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="occupation" label="职业">
                    <Input placeholder="如：工程师 / 教师 / 自由职业" />
                  </Form.Item>
                </Col>
              </Row>
              <Form.Item name="company_name" label="所属企业">
                <Input placeholder="如：郴州鑫盛电子有限公司" />
              </Form.Item>
              <Form.Item name="address" label="联系地址">
                <Input placeholder="省市区详细门牌" />
              </Form.Item>
              <Form.Item name="id_card_no" label="身份证号">
                <Input placeholder="18 位身份证号" />
              </Form.Item>
            </>
          ) : (
            <>
              <Divider orientation="left" plain style={{ margin: '8px 0 8px' }}>企业账号信息</Divider>
              <Form.Item name="unified_credit_code" label="统一社会信用代码">
                <Input placeholder="18 位信用代码" />
              </Form.Item>
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item name="legal_person" label="法定代表人">
                    <Input placeholder="法定代表人姓名" />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="registered_capital" label="注册资本">
                    <Input placeholder="如：500.00 万元" />
                  </Form.Item>
                </Col>
              </Row>
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item name="company_type" label="企业类型">
                    <Select options={COMPANY_TYPE_OPTIONS} placeholder="请选择" allowClear />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="established_date" label="成立日期">
                    <DatePicker style={{ width: '100%' }} placeholder="YYYY-MM-DD" />
                  </Form.Item>
                </Col>
              </Row>
              <Form.Item name="business_scope" label="经营范围">
                <Input.TextArea rows={2} placeholder="企业经营范围" />
              </Form.Item>
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item name="business_phone" label="企业联系电话">
                    <Input placeholder="座机或手机" />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="business_address" label="企业注册地址">
                    <Input placeholder="省市区详细门牌" />
                  </Form.Item>
                </Col>
              </Row>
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
              <Select options={roleOptions} />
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
