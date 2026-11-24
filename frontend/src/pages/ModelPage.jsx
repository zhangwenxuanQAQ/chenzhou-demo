import React, { useState, useEffect, useMemo } from 'react'
import {
  Table, Button, Space, Tag, Modal, Form, Input,
  message, Popconfirm, Card, Row, Col, Statistic,
  Tooltip, InputNumber, Select
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, DeleteOutlined,
  EditOutlined, SettingOutlined, ApiOutlined
} from '@ant-design/icons'
import apiClient from '../services/api'
import SearchBar from '../components/SearchBar'

const PROVIDER_COLORS = {
  openai: 'green',
  anthropic: 'blue',
  aliyun: 'orange',
  tencent: 'purple',
  zhipu: 'red',
  local: 'default',
}

const MODEL_TYPES = [
  { value: 'text', label: '文本模型' },
  { value: 'vision', label: '视觉模型' },
  { value: 'audio', label: '音频模型' },
  { value: 'embedding', label: 'Embedding' },
  { value: 'rerank', label: 'Rerank' },
]

const MODEL_TYPE_COLORS = {
  text: 'blue',
  vision: 'purple',
  audio: 'orange',
  embedding: 'green',
  rerank: 'cyan',
}

export default function ModelPage() {
  const [models, setModels] = useState([])
  const [loading, setLoading] = useState(true)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form] = Form.useForm()
  const [search, setSearch] = useState({})

  const filteredModels = useMemo(() => {
    const s = search || {}
    const q = (s.name || '').toLowerCase()
    const d = (s.description || '').toLowerCase()
    const t = s.model_type
    return (models || []).filter((m) => {
      if (q && !(m.name || '').toLowerCase().includes(q)) return false
      if (d && !(m.description || '').toLowerCase().includes(d)) return false
      if (t && m.model_type !== t) return false
      return true
    })
  }, [models, search])

  const loadModels = async () => {
    setLoading(true)
    try {
      const res = await apiClient.getModels()
      setModels(res.data || [])
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadModels() }, [])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({
      provider: 'alibaba',
      model_type: 'text',
      max_tokens: 4096,
      temperature: 0.7,
      top_p: 0.9,
      status: 'active',
    })
    setModalOpen(true)
  }

  const openEdit = (record) => {
    setEditing(record)
    let params = {}
    try {
      if (record.params) {
        params = typeof record.params === 'string' ? JSON.parse(record.params) : record.params
      }
    } catch {}
    form.setFieldsValue({
      ...record,
      max_tokens: params.max_tokens ?? 4096,
      temperature: params.temperature ?? 0.7,
      top_p: params.top_p ?? 0.9,
      context_length: params.context_length,
    })
    setModalOpen(true)
  }

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields()
      const payload = {
        name: values.name,
        provider: values.provider,
        model_type: values.model_type,
        model_version: values.model_version,
        description: values.description,
        api_base: values.api_base,
        status: values.status,
        params: JSON.stringify({
          max_tokens: values.max_tokens,
          temperature: values.temperature,
          top_p: values.top_p,
          context_length: values.context_length,
        })
      }
      if (editing) {
        await apiClient.updateModel(editing.id, payload)
        message.success('模型配置已更新')
      } else {
        await apiClient.createModel(payload)
        message.success('模型创建成功')
      }
      setModalOpen(false)
      loadModels()
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleDelete = async (id) => {
    try {
      await apiClient.deleteModel(id)
      message.success('模型已删除')
      loadModels()
    } catch (e) {
      message.error(e.response?.data?.detail || '删除失败')
    }
  }

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    {
      title: '模型名称', dataIndex: 'name', key: 'name', width: 200,
      render: (t, r) => (
        <Space>
          <ApiOutlined style={{ color: '#1677ff' }} />
          <span style={{ fontWeight: 500 }}>{t}</span>
          {r.is_default === 1 && <Tag color="gold" style={{ fontSize: 10 }}>默认</Tag>}
        </Space>
      )
    },
    {
      title: '版本', dataIndex: 'model_version', key: 'version', width: 100
    },
    {
      title: '类型', dataIndex: 'model_type', key: 'model_type', width: 110,
      filters: MODEL_TYPES.map(t => ({ text: t.label, value: t.value })),
      onFilter: (v, r) => r.model_type === v,
      render: (t) => <Tag color={MODEL_TYPE_COLORS[t] || 'default'}>
        {MODEL_TYPES.find(x => x.value === t)?.label || t || '—'}
      </Tag>
    },
    {
      title: '提供商', dataIndex: 'provider', key: 'provider', width: 110,
      filters: Object.keys(PROVIDER_COLORS).map(k => ({ text: k, value: k })),
      onFilter: (v, r) => r.provider === v,
      render: (p) => <Tag color={PROVIDER_COLORS[p] || 'default'}>{p}</Tag>
    },
    {
      title: '最大 TOKEN', key: 'max_tokens', width: 110, align: 'center',
      render: (_, r) => {
        try {
          const p = r.params ? (typeof r.params === 'string' ? JSON.parse(r.params) : r.params) : {}
          return p.max_tokens || '—'
        } catch { return '—' }
      }
    },
    {
      title: '温度', key: 'temperature', width: 80, align: 'center',
      render: (_, r) => {
        try {
          const p = r.params ? (typeof r.params === 'string' ? JSON.parse(r.params) : r.params) : {}
          return p.temperature ?? '—'
        } catch { return '—' }
      }
    },
    {
      title: '描述', dataIndex: 'description', key: 'description', width: 140, ellipsis: true,
      render: (t) => t || <span style={{ color: '#ccc' }}>—</span>
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 90,
      filters: [
        { text: '启用', value: 'active' },
        { text: '停用', value: 'disabled' },
      ],
      onFilter: (v, r) => r.status === v,
      render: (s) => s === 'active'
        ? <Tag color="success">启用</Tag>
        : <Tag color="default">停用</Tag>
    },
    {
      title: '操作', key: 'actions', width: 150, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />} onClick={() => openEdit(r)} />
          </Tooltip>
          <Popconfirm title="确定删除该模型？" onConfirm={() => handleDelete(r.id)}>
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
      <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600, marginBottom: 16 }}>模型库</h2>

      <Space wrap align="center" size={8} style={{ width: '100%', marginBottom: 12 }}>
        <SearchBar
          fields={[{ key: 'name', tip: '按名称搜索模型' }, { key: 'description', tip: '按描述搜索' }]}
          onSearch={setSearch}
          onCancel={() => setSearch({})}
          extra={
            <Select
              allowClear
              placeholder="按类型筛选"
              options={MODEL_TYPES}
              style={{ width: 160 }}
              value={search.model_type}
              onChange={(v) => setSearch((s) => ({ ...s, model_type: v }))}
            />
          }
        />
        <Button icon={<ReloadOutlined />} onClick={loadModels}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>添加模型</Button>
      </Space>

      <Table
        columns={columns}
        dataSource={filteredModels}
        rowKey="id"
        loading={loading}
        pagination={{
          pageSize: 10,
          showTotal: (t) => `共 ${t} 个模型`,
          position: ['bottomCenter'],
        }}
        size="small"
      />

      {/* Create/Edit Modal */}
      <Modal
        title={editing ? `编辑模型 - ${editing.name}` : '添加新模型'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSubmit}
        okText="保存"
        width={640}
      >
        <Form form={form} layout="vertical">
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="模型名称 *" name="name" rules={[{ required: true }]}>
                <Input placeholder="例如：qwen-max" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="模型版本" name="model_version">
                <Input placeholder="例如：2025-01" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="模型类型" name="model_type" rules={[{ required: true }]}>
                <Select options={MODEL_TYPES} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="提供商" name="provider" rules={[{ required: true }]}>
                <Select
                  options={[
                    { label: '阿里云百炼 (DashScope)', value: 'alibaba' },
                    { label: 'OpenAI', value: 'openai' },
                    { label: 'Tencent Hunyuan', value: 'tencent' },
                    { label: 'Zhipu GLM', value: 'zhipu' },
                    { label: '本地部署', value: 'local' },
                  ]}
                />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="API Base URL" name="api_base">
                <Input placeholder="例如：https://dashscope.aliyuncs.com/compatible-mode/v1" />
              </Form.Item>
            </Col>
            <Col span={12} />
          </Row>
          <Form.Item label="模型描述" name="description">
            <Input.TextArea rows={2} placeholder="模型用途说明" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item label="最大输出 TOKEN" name="max_tokens">
                <InputNumber min={256} max={128000} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item label="温度" name="temperature">
                <InputNumber min={0} max={2} step={0.1} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item label="TOP_P" name="top_p">
                <InputNumber min={0} max={1} step={0.05} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item label="上下文长度" name="context_length">
                <InputNumber min={1024} max={200000} style={{ width: '100%' }} placeholder="例如：32768" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item label="状态" name="status">
                <Select options={[
                  { label: '启用', value: 'active' },
                  { label: '停用', value: 'disabled' }
                ]} />
              </Form.Item>
            </Col>
          </Row>
        </Form>
      </Modal>
    </div>
  )
}
