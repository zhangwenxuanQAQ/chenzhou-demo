import React, { useState, useEffect, useCallback, useMemo } from 'react'
import {
  Table, Button, Space, message, Modal, Form, Input, Tree,
  Tag, Popconfirm, Spin, Card,
} from 'antd'
import {
  PlusOutlined, ReloadOutlined,
  EditOutlined, DeleteOutlined, SafetyOutlined,
} from '@ant-design/icons'
import { apiClient } from '../services/api'
import { useAuth } from '../context'

const SYSTEM_NAMES = ['admin', 'user']
const ROLE_LABEL_MAP = {
  admin: '超级管理员',
  user: '普通用户',
}

function buildTreeData(groups) {
  // groups: [{ group, label, children: [{key, label}] }]
  // 节点 key 不带 group: 前缀；checkStrictly 下父节点 key 与叶子 key 同空间
  return groups.flatMap(g => (g.children || [])
    .map(c => ({ key: c.key, title: c.label })))
}

export default function RolePage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'

  const [roles, setRoles] = useState([])
  const [tree, setTree] = useState([])
  const [loading, setLoading] = useState(false)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null) // null = 新建
  const [saving, setSaving] = useState(false)
  const [checkedKeys, setCheckedKeys] = useState([])
  const [form] = Form.useForm()

  const fetchAll = useCallback(async () => {
    setLoading(true)
    try {
      const [rolesRes, treeRes] = await Promise.all([
        apiClient.getRoles(),
        apiClient.getRoleMenusTree(),
      ])
      setRoles(rolesRes.data || [])
      setTree(treeRes.data || [])
    } catch (err) {
      message.error(`加载失败: ${err.message}`)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchAll()
  }, [fetchAll])

  const treeData = useMemo(() => buildTreeData(tree), [tree])

  const openCreate = () => {
    setEditing(null)
    setCheckedKeys([])
    form.resetFields()
    setModalOpen(true)
  }

  const openEdit = (record) => {
    setEditing(record)
    setCheckedKeys(record.menu_keys || [])
    form.setFieldsValue({
      description: record.description,
    })
    setModalOpen(true)
  }

  const handleSave = async () => {
    try {
      const values = await form.validateFields()
      const keys = Array.isArray(checkedKeys) ? checkedKeys : []
      setSaving(true)
      if (editing) {
        const res = await apiClient.updateRole(editing.name, {
          description: values.description,
          menu_keys: keys,
        })
        message.success(`角色「${res.data?.name || editing.name}」已更新`)
      } else {
        const res = await apiClient.createRole({
          name: values.name,
          description: values.description,
          menu_keys: keys,
        })
        message.success(`角色「${res.data?.name}」已创建`)
      }
      setModalOpen(false)
      form.resetFields()
      setCheckedKeys([])
      fetchAll()
    } catch (err) {
      if (err?.errorFields) return // form 校验
      message.error(`保存失败: ${err.message}`)
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (record) => {
    try {
      await apiClient.deleteRole(record.name)
      message.success('角色已删除')
      fetchAll()
    } catch (err) {
      message.error(`删除失败: ${err.message}`)
    }
  }

  const renderName = (val, record) => {
    if (record.is_system) {
      return (
        <Space size={4}>
          <span style={{ fontWeight: 600 }}>{ROLE_LABEL_MAP[val] || val}</span>
          <Tag color="blue">系统</Tag>
        </Space>
      )
    }
    return <span>{val}</span>
  }

  const columns = [
    { title: '角色', dataIndex: 'name', key: 'name', width: 200, render: renderName },
    { title: '描述', dataIndex: 'description', key: 'description', ellipsis: true },
    {
      title: '类型', key: 'type', width: 100,
      render: (_, r) => (
        <Tag color={r.is_system ? 'blue' : 'default'}>
          {r.is_system ? '系统角色' : '自定义'}
        </Tag>
      ),
    },
    {
      title: '关联用户数', dataIndex: 'user_count', key: 'user_count', width: 110, align: 'right',
      render: (v) => <span>{v ?? 0} 人</span>,
    },
    {
      title: '授权菜单数', dataIndex: 'menu_keys', key: 'menu_keys_count', width: 120, align: 'right',
      render: (keys) => (keys?.length || 0) + ' 项',
    },
    {
      title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 170,
    },
    {
      title: '操作', key: 'action', width: 140, align: 'right',
      render: (_, record) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          {!record.is_system && (
            <Popconfirm title={`确认删除角色「${record.name}」？`} onConfirm={() => handleDelete(record)}>
              <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ]

  return (
    <div>
      <Card
        title={<Space><SafetyOutlined />角色管理</Space>}
        extra={
          <Space>
            <Button icon={<ReloadOutlined />} onClick={fetchAll}>刷新</Button>
            {isAdmin && <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建角色</Button>}
          </Space>
        }
      >
        <Spin spinning={loading}>
          <Table
            rowKey="name"
            columns={columns}
            dataSource={roles}
            pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 个角色` }}
            size="middle"
          />
        </Spin>
      </Card>

      <Modal
        title={editing ? `编辑角色：${ROLE_LABEL_MAP[editing.name] || editing.name}` : '新建角色'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSave}
        confirmLoading={saving}
        width={680}
        okText="保存"
        cancelText="取消"
        destroyOnClose
      >
        <Form form={form} layout="vertical" style={{ marginTop: 16 }}>
          {!editing && (
            <Form.Item
              name="name"
              label="角色名（唯一 code）"
              rules={[
                { required: true, message: '请输入角色名' },
                {
                  validator: async (_, v) => {
                    if (!v) return
                    if (SYSTEM_NAMES.includes(v)) throw new Error('系统内置角色名不可用')
                    if (roles.some(r => r.name === v)) throw new Error('角色名已存在')
                  },
                },
              ]}
            >
              <Input placeholder="如：人工审核员 / data_reviewer" />
            </Form.Item>
          )}
          <Form.Item name="description" label="描述">
            <Input.TextArea
              rows={2}
              placeholder="角色用途说明（可选）"
              disabled={editing?.name === 'admin'}
            />
          </Form.Item>
          <Form.Item
            label="菜单授权"
            required
            extra={editing?.name === 'admin' ? '超级管理员默认拥有全部菜单，不可修改' : '勾选该角色可访问的功能菜单'}
          >
            <div style={{
              border: '1px solid #f0f0f0', borderRadius: 6,
              padding: 12, maxHeight: 320, overflowY: 'auto',
              background: '#fafafa',
            }}>
              {editing?.name === 'admin' ? (
                <div style={{ height: 200, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <Tag color="blue">超级管理员：可访问全部菜单</Tag>
                </div>
              ) : (
                <Tree
                  checkable
                  selectable={false}
                  defaultExpandAll
                  treeData={treeData}
                  checkedKeys={checkedKeys}
                  onCheck={(checked) => {
                    // checkable 默认（非 strictly）下 checked 为选中叶子 key 数组
                    setCheckedKeys(Array.isArray(checked) ? checked : [])
                  }}
                />
              )}
            </div>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
