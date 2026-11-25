import React, { useState, useEffect, useMemo } from 'react'
import {
  Table, Button, Space, Tag, Modal, Form, Input, InputNumber,
  message, Popconfirm, Card, Row, Col, Switch, Slider,
  Tooltip, Select, Divider, Collapse
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, DeleteOutlined,
  EditOutlined, ThunderboltOutlined, ApiOutlined,
  CheckCircleFilled, CloseCircleFilled, QuestionCircleOutlined,
  StarFilled
} from '@ant-design/icons'
import apiClient from '../services/api'
import SearchBar from '../components/SearchBar'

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

const PROVIDER_OPTIONS = [
  { label: '阿里巴巴 — DashScope (百炼)', value: 'alibaba' },
  { label: 'OpenAI', value: 'openai' },
  { label: '腾讯混元 (Hunyuan)', value: 'tencent' },
  { label: '智谱 (GLM)', value: 'zhipu' },
  { label: 'MiniMax', value: 'minimax' },
  { label: 'DeepSeek', value: 'deepseek' },
  { label: '自定义地址 / 本地部署', value: 'local' },
]

const PROVIDER_LABELS = Object.fromEntries(PROVIDER_OPTIONS.map(o => [o.value, o.label]))

/**
 * SliderWithInput —— 滑块 + 右侧数值输入框
 * 通过 Form.Item valuePropName 透传 value / onChange，可嵌入 Form.Item
 */
function SliderWithInput(props) {
  const { value, onChange, inputNumberProps = {}, ...rest } = props
  const handleChange = (v) => {
    if (v == null || Number.isNaN(v)) { onChange?.(undefined); return }
    onChange?.(Number(v))
  }
  return (
    <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
      <div style={{ flex: 1 }}>
        <Slider value={value} onChange={handleChange} {...rest} />
      </div>
      <InputNumber
        size="small"
        style={{ width: 96 }}
        value={value ?? undefined}
        onChange={handleChange}
        min={rest.min}
        max={rest.max}
        step={rest.step}
        {...inputNumberProps}
      />
    </div>
  )
}

export default function ModelPage() {
  const [models, setModels] = useState([])
  const [loading, setLoading] = useState(true)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form] = Form.useForm()
  const [search, setSearch] = useState({})

  const [testedInForm, setTestedInForm] = useState(false)
  const [testingId, setTestingId] = useState(null)       // 表格中正在测试的 id
  const [testingInForm, setTestingInForm] = useState(false)
  const [testResult, setTestResult] = useState(null)      // {success, message, result?}

  useEffect(() => { loadModels() }, [])

  const filteredModels = useMemo(() => {
    const s = search || {}
    const q = (s.name || '').toLowerCase()
    const d = (s.description || '').toLowerCase()
    const t = s.model_type
    return (models || []).filter((m) => {
      if (q && !((m.display_name || '') + (m.name || '')).toLowerCase().includes(q)) return false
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

  // ── 表单辅助 ─────────────────────────────────
  const buildFormConfigFromValues = async () => {
    const v = form.getFieldsValue(true)
    const params = {}
    if (v.max_tokens != null) params.max_tokens = v.max_tokens
    if (v.temperature != null) params.temperature = v.temperature
    if (v.top_p != null) params.top_p = v.top_p
    if (v.top_k != null) params.top_k = v.top_k
    return {
      name: v.model_id,
      model_type: v.model_type,
      base_url: v.base_url,
      api_key: v.api_key,
      model_id: v.model_id,
      support_image: !!v.support_image,
      enable_deep_thinking: !!v.enable_deep_thinking,
      params,
    }
  }

  const runTest = async (config) => {
    setTestingInForm(true)
    setTestResult(null)
    try {
      const res = await apiClient.testModelConfig(config)
      const r = res.data || { success: false, message: res.message || '未知错误' }
      setTestResult(r)
      setTestedInForm(true)
      if (r.success) {
        message.success(r.message || '测试成功')
      } else {
        message.error(r.message || '测试失败')
      }
      if (r.support_image != null) {
        form.setFieldsValue({ support_image: !!r.support_image })
      }
      return r
    } catch (e) {
      const msg = e.response?.data?.message || e.response?.data?.detail || e.message || '测试请求失败'
      const r = { success: false, message: msg }
      setTestResult(r)
      setTestedInForm(true)
      message.error(msg)
      return r
    } finally {
      setTestingInForm(false)
    }
  }

  const handleTestInForm = async () => {
    try {
      // 不强制校验，只要关键三项有值就能测试
      const v = form.getFieldsValue(true)
      if (!v.api_key) { message.warning('请先填写 API 密钥'); return }
      if (!v.base_url) { message.warning('请先填写 API 地址'); return }
      if (!v.model_id && !v.name) { message.warning('请先填写模型名称'); return }
      const config = await buildFormConfigFromValues()
      runTest(config)
    } catch {
      /* ignore */
    }
  }

  const handleTestInTable = async (record) => {
    setTestingId(record.id)
    setTestResult(null)
    try {
      const res = await apiClient.testModelById(record.id)
      const r = res.data || { success: false, message: res.message || '未知错误' }
      setTestResult(r)
      if (r.success) message.success(r.message || '测试成功')
      else message.error(r.message || '测试失败')
      await loadModels()
    } catch (e) {
      const msg = e.response?.data?.message || e.response?.data?.detail || e.message || '测试请求失败'
      setTestResult({ success: false, message: msg })
      message.error(msg)
    } finally {
      setTestingId(null)
    }
  }

  // ── CRUD ──
  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({
      model_type: 'text',
      support_image: false,
      enable_deep_thinking: false,
      is_default: false,
      is_active: true,
      max_tokens: 4096,
      temperature: 0.3,
      top_p: 0.1,
      top_k: 20,
    })
    setTestResult(null)
    setTestedInForm(false)
    setModalOpen(true)
  }

  const openEdit = (record) => {
    setEditing(record)
    let full = record
    let params = {}
    try {
      if (full.params) {
        params = typeof full.params === 'string' ? JSON.parse(full.params) : full.params
      }
    } catch { /* ignore */ }
    const fillForm = (source) => {
      let p = {}
      try {
        if (source.params) {
          p = typeof source.params === 'string' ? JSON.parse(source.params) : source.params
        }
      } catch { /* ignore */ }
      form.setFieldsValue({
        id: source.id,
        model_id: source.model_id || source.name,
        display_name: source.display_name || source.name,
        model_type: source.model_type,
        base_url: source.base_url || '',
        api_key: source.api_key || '',
        description: source.description || '',
        support_image: !!source.support_image,
        enable_deep_thinking: !!source.enable_deep_thinking,
        is_default: !!source.is_default,
        is_active: source.is_active === 1 ? true : false,
        max_tokens: p.max_tokens ?? 4096,
        temperature: p.temperature ?? 0.3,
        top_p: p.top_p ?? 0.1,
        top_k: p.top_k ?? 20,
      })
    }
    fillForm(full)
    // 列表接口不返回 api_key，补全字段（不阻塞弹窗打开）
    if (!full.api_key) {
      apiClient.getModel(record.id).then((res) => {
        const f = res.data || {}
        if (f.api_key) {
          setEditing((prev) => prev && prev.id === record.id ? { ...prev, ...f, api_key: f.api_key } : prev)
          form.setFieldsValue({ api_key: f.api_key })
        }
      }).catch(() => { /* ignore */ })
    }
    setTestResult(null)
    setTestedInForm(false)
    setModalOpen(true)
  }

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields()
      // Collapse 默认关闭时滑块字段未注册，validateFields 取不到，
      // 用 getFieldsValue(true) 拿到所有字段（含未挂载的）。
      const all = form.getFieldsValue(true)
      const merged = { ...all, ...values }
      const params = {}
      if (merged.max_tokens != null) params.max_tokens = merged.max_tokens
      if (merged.temperature != null) params.temperature = merged.temperature
      if (merged.top_p != null) params.top_p = merged.top_p
      if (merged.top_k != null) params.top_k = merged.top_k
      // 新增模型 & 未手动测过 → 自动跑一次测试连接
      if (!editing && !testedInForm) {
        const v = form.getFieldsValue(true)
        if (!v.api_key || !v.base_url || !v.model_id) {
          message.warning('请先填写 API 密钥 / 地址 / 模型名称')
          return
        }
        const cfg = await buildFormConfigFromValues()
        await runTest(cfg)
      }
      const payload = {
        name: merged.model_id,
        display_name: merged.display_name || merged.model_id,
        model_type: merged.model_type,
        base_url: merged.base_url,
        api_key: merged.api_key,
        description: merged.description || '',
        support_image: !!merged.support_image,
        enable_deep_thinking: !!merged.enable_deep_thinking,
        is_default: !!merged.is_default,
        is_active: merged.is_active ? 1 : 0,
        params,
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
      message.error(e.response?.data?.detail || e.response?.data?.message || '操作失败')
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

  const handleSetDefault = async (record) => {
    try {
      await apiClient.setDefaultModel(record.id)
      message.success('已设为默认模型')
      loadModels()
    } catch (e) {
      message.error(e.response?.data?.detail || '设置默认失败')
    }
  }

  // ── columns ──
  const columns = [
    {
      title: '模型名称', dataIndex: 'name', key: 'name', width: 180,
      render: (t, r) => (
        <Space>
          <ApiOutlined style={{ color: '#1677ff' }} />
          <span style={{ fontWeight: 500 }}>{r.display_name || t}</span>
          {r.is_default === 1 && <StarFilled style={{ color: '#fadb14' }} />}
        </Space>
      )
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
      title: '参数', key: 'params', width: 220,
      render: (_, r) => {
        let p = {}
        try {
          p = r.params || {}
        } catch { p = {} }
        const items = [
          `max:${p.max_tokens != null ? p.max_tokens : '—'}`,
          `temp:${p.temperature ?? '—'}`,
          `top_p:${p.top_p ?? '—'}`,
          `top_k:${p.top_k ?? '—'}`,
        ]
        return (
          <Space size={4} wrap>
            {items.map((s, i) => (
              <Tag key={i} bordered={false} color="default" style={{ fontSize: 12, marginInlineEnd: 0 }}>
                {s}
              </Tag>
            ))}
          </Space>
        )
      }
    },
    {
      title: '图片', dataIndex: 'support_image', key: 'support_image', width: 70, align: 'center',
      render: (v) => v ? <Tag color="green">支持</Tag> : <Tag>—</Tag>
    },
    {
      title: '连接状态', dataIndex: 'connection_status', key: 'connection_status', width: 100,
      filters: [
        { text: '正常', value: 1 },
        { text: '失败', value: 0 },
      ],
      onFilter: (v, r) => r.connection_status === v,
      render: (s, r) => (
        <Tooltip title={r.last_test_at ? `上次测试: ${r.last_test_at}` : '未测试'}>
          <Space size={4}>
            {s === 1
              ? <CheckCircleFilled style={{ color: '#52c41a' }} />
              : <CloseCircleFilled style={{ color: '#ff4d4f' }} />}
            <span>{s === 1 ? '正常' : '失败'}</span>
          </Space>
        </Tooltip>
      )
    },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active', width: 80,
      filters: [
        { text: '启用', value: 1 },
        { text: '停用', value: 0 },
      ],
      onFilter: (v, r) => r.is_active === v,
      render: (s) => s === 1 ? <Tag color="success">启用</Tag> : <Tag color="default">停用</Tag>
    },
    {
      title: '操作', key: 'actions', width: 200, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="测试连接">
            <Button
              type="text" size="small"
              icon={<ThunderboltOutlined />}
              loading={testingId === r.id}
              onClick={() => handleTestInTable(r)}
            />
          </Tooltip>
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />} onClick={() => openEdit(r)} />
          </Tooltip>
          {r.is_default !== 1 && (
            <Tooltip title="设为默认">
              <Button type="text" size="small" icon={<StarFilled style={{ color: '#fadb14' }} />}
                    onClick={() => handleSetDefault(r)} />
            </Tooltip>
          )}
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
          fields={[{ key: 'name', tip: '按名称搜索模型' }]}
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
        scroll={{ x: 1200 }}
      />

      {/* Create/Edit Modal */}
      <Modal
        title={editing ? `编辑模型 - ${editing.display_name || editing.name}` : '添加新模型'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
        width={720}
        footer={(
          <Space>
            <Button onClick={() => setModalOpen(false)}>取消</Button>
            <Button icon={<ApiOutlined />} loading={testingInForm} onClick={handleTestInForm}>
              测试连接
            </Button>
            <Button type="primary" onClick={handleSubmit}>保存</Button>
          </Space>
        )}
      >
        <Form form={form} layout="vertical">
          <Form.Item label="模型ID（实际调用名） *" name="model_id" rules={[{ required: true }]}>
            <Input placeholder="例如：qwen-max" />
          </Form.Item>

          <Form.Item label="模型名称（显示名）" name="display_name">
            <Input placeholder="例如：通义千问-Max" />
          </Form.Item>

          <Form.Item label="模型类型" name="model_type" rules={[{ required: true }]}>
            <Select options={MODEL_TYPES} />
          </Form.Item>

          <Form.Item label="API 地址 (Base URL)" name="base_url" rules={[{ required: true }]}>
            <Input placeholder="例如：https://dashscope.aliyuncs.com/compatible-mode/v1" />
          </Form.Item>

          <Form.Item label="API 密钥" name="api_key" rules={[{ required: true }]}>
            <Input.Password placeholder="sk-..." autoComplete="new-password" />
          </Form.Item>

          <Form.Item label="模型描述" name="description">
            <Input.TextArea rows={3} placeholder="模型用途与能力说明" />
          </Form.Item>

          <Divider style={{ margin: '8px 0' }} />
          <Collapse
            defaultActiveKey={[]}
            ghost
            items={[{
              key: 'params',
              label: '模型参数预设',
              children: (
                <>
                  <Form.Item label="最大输出 TOKEN" name="max_tokens"
                    tooltip="单次回复最大 token 数，越大生成更长回答" style={{ marginBottom: 12 }}>
                    <SliderWithInput
                      min={256} max={128000} step={256}
                      marks={{ 256: '256', 4096: '4K', 8192: '8K', 16384: '16K', 32768: '32K', 128000: '128K' }}
                    />
                  </Form.Item>
                  <Form.Item label="温度 (Temperature)" name="temperature"
                    tooltip="回答多样性，0~2，越大越随机" style={{ marginBottom: 12 }}>
                    <SliderWithInput
                      min={0} max={2} step={0.1}
                      marks={{ 0: '0', 0.5: '0.5', 1: '1', 1.5: '1.5', 2: '2' }}
                    />
                  </Form.Item>
                  <Form.Item label="TOP_P" name="top_p" tooltip="核采样阈值，0~1" style={{ marginBottom: 12 }}>
                    <SliderWithInput min={0} max={1} step={0.05} marks={{ 0: '0', 0.5: '0.5', 1: '1' }} />
                  </Form.Item>
                  <Form.Item label="TOP_K" name="top_k" tooltip="候选 token 数，越大越多样" style={{ marginBottom: 0 }}>
                    <SliderWithInput min={1} max={100} step={1} />
                  </Form.Item>
                </>
              ),
            }]}
          />

          <Space size="large" style={{ marginTop: 12, display: 'flex', flexDirection: 'column', alignItems: 'flex-start', flexWrap: 'nowrap' }}>
            <Form.Item name="support_image" valuePropName="checked" label="支持图片" style={{ marginBottom: 4 }}>
              <Switch />
            </Form.Item>
            <Form.Item name="enable_deep_thinking" valuePropName="checked" label="深度思考" style={{ marginBottom: 4 }}>
              <Switch />
            </Form.Item>
          </Space>

          <Row gutter={16} style={{ marginTop: 4 }}>
            <Col span={24}>
              <Form.Item name="is_default" valuePropName="checked" label="默认模型" style={{ marginBottom: 8 }}>
                <Switch />
              </Form.Item>
            </Col>
            <Col span={24}>
              <Form.Item name="is_active" valuePropName="checked" label="启用状态" style={{ marginBottom: 0 }}>
                <Switch />
              </Form.Item>
            </Col>
          </Row>

          {/* 测试结果 */}
          {testResult && (
            <Card
              size="small"
              style={{ marginTop: 12, borderColor: testResult.success ? '#52c41a' : '#ff4d4f', background: testResult.success ? '#f6ffed' : '#fff2f0' }}
              title={
                <Space>
                  {testResult.success
                    ? <CheckCircleFilled style={{ color: '#52c41a' }} />
                    : <CloseCircleFilled style={{ color: '#ff4d4f' }} />}
                  <span>{testResult.success ? '测试成功' : '测试失败'}</span>
                </Space>
              }
            >
              <div style={{ fontSize: 13 }}>{testResult.message}</div>
              {testResult.result && (
                <div style={{ marginTop: 8, fontSize: 12, color: '#666' }}>
                  回复示例: {String(testResult.result).slice(0, 200)}
                </div>
              )}
            </Card>
          )}
        </Form>
      </Modal>
    </div>
  )
}
