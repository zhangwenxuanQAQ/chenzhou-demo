import React, { useState, useEffect, useMemo } from 'react'
import {
  Tabs, Table, Button, Space, Tag, Modal, Form, Input,
  message, Popconfirm, Card, Row, Col, Statistic,
  Tooltip, Select, InputNumber, Drawer, Typography, Breadcrumb
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, DeleteOutlined,
  EditOutlined, ExclamationCircleOutlined,
  FileTextOutlined, TableOutlined, LinkOutlined,
  ArrowLeftOutlined
} from '@ant-design/icons'
import apiClient from '../services/api'
import SearchBar from '../components/SearchBar'

const { Text } = Typography

const ITEM_CATEGORIES = [
  { label: '基本信息', value: 'basic' },
  { label: '财务状况', value: 'finance' },
  { label: '社保信息', value: 'social_security' },
  { label: '税务信息', value: 'tax' },
  { label: '资产信息', value: 'asset' },
  { label: '其他信息', value: 'other' },
]

const ITEM_TYPES = [
  { label: '文本', value: 'text' },
  { label: '数字', value: 'number' },
  { label: '金额', value: 'amount' },
  { label: '日期', value: 'date' },
  { label: '下拉选择', value: 'select' },
  { label: '复选框', value: 'checkbox' },
  { label: '是/否', value: 'boolean' },
]

export default function FormManage() {
  // Current selected template; null means we're on the list page
  const [currentTmpl, setCurrentTmpl] = useState(null)

  // Items state
  const [items, setItems] = useState([])
  const [itemsLoading, setItemsLoading] = useState(true)
  const [itemFilter, setItemFilter] = useState()
  const [itemModal, setItemModal] = useState(false)
  const [editingItem, setEditingItem] = useState(null)
  const [itemForm] = Form.useForm()
  const [itemSearch, setItemSearch] = useState({})

  // Templates state
  const [templates, setTemplates] = useState([])
  const [tmplLoading, setTmplLoading] = useState(true)
  const [tmplModal, setTmplModal] = useState(false)
  const [editingTmpl, setEditingTmpl] = useState(null)
  const [tmplForm] = Form.useForm()
  const [tmplSearch, setTmplSearch] = useState({})

  // Template detail tabs
  const [detailTab, setDetailTab] = useState('items')
  const [linkageModal, setLinkageModal] = useState(false)
  const [linkageRows, setLinkageRows] = useState([])
  const [selectedTmpl, setSelectedTmpl] = useState(null)

  const filteredTemplates = useMemo(() => {
    const s = tmplSearch || {}
    const n = (s.name || '').toLowerCase()
    const d = (s.description || '').toLowerCase()
    return (templates || []).filter((t) => {
      if (n && !(t.name || '').toLowerCase().includes(n)) return false
      if (d && !(t.description || '').toLowerCase().includes(d)) return false
      return true
    })
  }, [templates, tmplSearch])

  const filteredItems = useMemo(() => {
    const s = itemSearch || {}
    const n = (s.name || '').toLowerCase()
    const c = (s.code || '').toLowerCase()
    return (items || []).filter((it) => {
      if (n && !(it.name || '').toLowerCase().includes(n)) return false
      if (c && !(it.code || '').toLowerCase().includes(c)) return false
      return true
    })
  }, [items, itemSearch])

  // ---- Items ----
  const loadItems = async (category) => {
    setItemsLoading(true)
    try {
      const res = await apiClient.getFormItems(category)
      setItems(res.data || [])
    } catch (e) {
      console.error(e)
    } finally {
      setItemsLoading(false)
    }
  }

  // When entering detail (or on mount), load items once. We intentionally don't re-load
  // each time currentTmpl changes because items are a shared pool.
  useEffect(() => {
    if (currentTmpl) loadItems(itemFilter)
  }, [currentTmpl?.id])

  const openItemCreate = () => {
    setEditingItem(null)
    itemForm.resetFields()
    setItemModal(true)
  }

  const openItemEdit = (record) => {
    setEditingItem(record)
    itemForm.setFieldsValue(record)
    setItemModal(true)
  }

  const handleItemSubmit = async () => {
    try {
      const values = await itemForm.validateFields()
      if (editingItem) {
        await apiClient.updateFormItem(editingItem.id, values)
        message.success('信息项已更新')
      } else {
        await apiClient.createFormItem(values)
        message.success('信息项创建成功')
      }
      setItemModal(false)
      loadItems(itemFilter)
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleItemDelete = async (id) => {
    try {
      await apiClient.deleteFormItem(id)
      message.success('信息项已删除')
      loadItems(itemFilter)
    } catch (e) {
      message.error(e.response?.data?.detail || '删除失败')
    }
  }

  // ---- Templates ----
  const loadTemplates = async () => {
    setTmplLoading(true)
    try {
      const res = await apiClient.getTemplates()
      setTemplates(res.data || [])
    } catch (e) {
      console.error(e)
    } finally {
      setTmplLoading(false)
    }
  }

  useEffect(() => { loadTemplates() }, [])

  const openTmplCreate = () => {
    setEditingTmpl(null)
    tmplForm.resetFields()
    setTmplModal(true)
  }

  const openTmplEdit = (record) => {
    setEditingTmpl(record)
    tmplForm.setFieldsValue(record)
    setTmplModal(true)
  }

  const handleTmplSubmit = async () => {
    try {
      const values = await tmplForm.validateFields()
      if (editingTmpl) {
        await apiClient.updateTemplate(editingTmpl.id, values)
        message.success('模板已更新')
      } else {
        await apiClient.createTemplate(values)
        message.success('模板创建成功')
      }
      setTmplModal(false)
      loadTemplates()
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || '操作失败')
    }
  }

  const handleTmplDelete = async (id) => {
    try {
      await apiClient.deleteTemplate(id)
      message.success('模板已删除')
      loadTemplates()
    } catch (e) {
      message.error(e.response?.data?.detail || '删除失败')
    }
  }

  const openDetail = async (record) => {
    setDetailTab('items')
    // Load full detail including fields and linkage
    try {
      const res = await apiClient.getTemplate(record.id)
      const full = res.data
      setSelectedTmpl(full)
      let rows = []
      try {
        if (full.linkage) {
          const l = typeof full.linkage === 'string' ? JSON.parse(full.linkage) : full.linkage
          rows = Array.isArray(l) ? l : []
        }
      } catch {}
      setLinkageRows(rows)
      setCurrentTmpl(full)
    } catch (e) {
      setSelectedTmpl(record)
      setLinkageRows([])
      setCurrentTmpl(record)
    }
  }

  const openLinkageConfig = (record) => {
    setSelectedTmpl(record)
    let rows = []
    try {
      if (record.linkage) {
        const l = typeof record.linkage === 'string' ? JSON.parse(record.linkage) : record.linkage
        rows = Array.isArray(l) ? l : []
      }
    } catch {}
    setLinkageRows(rows)
    setLinkageModal(true)
  }

  const handleLinkageSave = async () => {
    if (!selectedTmpl) return
    try {
      await apiClient.updateTemplate(selectedTmpl.id, {
        linkage: JSON.stringify(linkageRows)
      })
      message.success('联动规则已保存')
      setLinkageModal(false)
      loadTemplates()
    } catch (e) {
      message.error(e.response?.data?.detail || '保存失败')
    }
  }

  const addLinkageRow = () => {
    setLinkageRows([...linkageRows, {
      trigger_field: '',
      trigger_value: '',
      target_field: '',
      action: 'show',
      value: ''
    }])
  }

  const updateLinkageRow = (idx, field, value) => {
    setLinkageRows(prev => prev.map((r, i) => i === idx ? { ...r, [field]: value } : r))
  }

  const removeLinkageRow = (idx) => {
    setLinkageRows(prev => prev.filter((_, i) => i !== idx))
  }

  // ---- Item Columns ----
  const itemColumns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '编码', dataIndex: 'code', key: 'code', width: 160, render: (t) => <code style={{ fontSize: 12 }}>{t}</code> },
    {
      title: '名称', dataIndex: 'name', key: 'name', width: 160,
      render: (t) => <b>{t}</b>
    },
    {
      title: '类型', dataIndex: 'field_type', key: 'type', width: 100,
      filters: ITEM_TYPES.map(t => ({ text: t.label, value: t.value })),
      onFilter: (v, r) => r.field_type === v,
      render: (t) => {
        const found = ITEM_TYPES.find(x => x.value === t)
        return <Tag>{found?.label || t}</Tag>
      }
    },
    {
      title: '分类', dataIndex: 'category', key: 'category', width: 110,
      filters: ITEM_CATEGORIES.map(c => ({ text: c.label, value: c.value })),
      onFilter: (v, r) => r.category === v,
      render: (c) => {
        const found = ITEM_CATEGORIES.find(x => x.value === c)
        return <Tag color="blue">{found?.label || c}</Tag>
      }
    },
    {
      title: '必填', dataIndex: 'required', key: 'required', width: 70, align: 'center',
      filters: [
        { text: '是', value: true },
        { text: '否', value: false },
      ],
      onFilter: (v, r) => !!r.required === v || (!!r.is_required === v),
      render: (v, r) => (v || r.is_required) ? <Tag color="red">必填</Tag> : <Tag>选填</Tag>
    },
    { title: '描述', dataIndex: 'description', key: 'description', width: 160, ellipsis: true,
      render: (t) => t ? <Tooltip title={t}><Text type="secondary">{t.slice(0, 24)}</Text></Tooltip> : '—' },
    {
      title: '操作', key: 'actions', width: 140, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />} onClick={(e) => { e.stopPropagation(); openItemEdit(r) }} />
          </Tooltip>
          <Popconfirm title="确定删除？" onConfirm={() => handleItemDelete(r.id)}>
            <Button type="text" size="small" danger icon={<DeleteOutlined />} onClick={(e) => e.stopPropagation()} />
          </Popconfirm>
        </Space>
      )
    }
  ]

  // ---- Template Columns ----
  const tmplColumns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    {
      title: '模板名称', dataIndex: 'name', key: 'name', width: 200,
      render: (t, r) => (
        <Space>
          <FileTextOutlined style={{ color: '#1677ff' }} />
          <a onClick={(e) => { e.stopPropagation(); openDetail(r) }} style={{ fontWeight: 500 }}>{t}</a>
          {r.is_current === 1 && <Tag color="blue" style={{ fontSize: 10 }}>当前版本</Tag>}
        </Space>
      )
    },
    {
      title: '企业类型', dataIndex: 'entity_type', key: 'entity', width: 140,
      filters: [
        { text: '私营企业', value: 'private' },
        { text: '非私营企业', value: 'non_private' },
        { text: '个体工商户', value: 'individual' },
        { text: '其他', value: 'other' },
      ],
      onFilter: (v, r) => r.entity_type === v,
      render: (t) => {
        const labels = { private: '私营企业', non_private: '非私营企业', individual: '个体工商户', other: '其他' }
        return <Tag>{labels[t] || t}</Tag>
      }
    },
    { title: '版本号', dataIndex: 'version', key: 'version', width: 90, align: 'center' },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      filters: [
        { text: '已发布', value: 'published' },
        { text: '草稿', value: 'draft' },
      ],
      onFilter: (v, r) => r.status === v,
      render: (s) => s === 'published'
        ? <Tag color="success">已发布</Tag>
        : <Tag color="default">草稿</Tag>
    },
    {
      title: '字段数', key: 'field_count', width: 90, align: 'center',
      render: (_, r) => {
        try {
          const f = r.fields ? (typeof r.fields === 'string' ? JSON.parse(r.fields) : r.fields) : []
          if (Array.isArray(f)) return f.length
          return r.item_count ?? 0
        } catch { return r.item_count ?? 0 }
      }
    },
    {
      title: '联动规则', key: 'linkage_count', width: 90, align: 'center',
      render: (_, r) => {
        try {
          const l = r.linkage ? (typeof r.linkage === 'string' ? JSON.parse(r.linkage) : r.linkage) : []
          return Array.isArray(l) ? l.length : 0
        } catch { return 0 }
      }
    },
    { title: '更新时间', dataIndex: 'updated_at', key: 'updated_at', width: 170 },
    {
      title: '操作', key: 'actions', width: 180, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="查看详情">
            <Button type="text" size="small" icon={<TableOutlined />} onClick={(e) => { e.stopPropagation(); openDetail(r) }} />
          </Tooltip>
          <Tooltip title="配置联动规则">
            <Button type="text" size="small" icon={<LinkOutlined />} onClick={(e) => { e.stopPropagation(); openLinkageConfig(r) }} />
          </Tooltip>
          <Tooltip title="编辑">
            <Button type="text" size="small" icon={<EditOutlined />} onClick={(e) => { e.stopPropagation(); openTmplEdit(r) }} />
          </Tooltip>
          <Popconfirm title="确定删除？" onConfirm={() => handleTmplDelete(r.id)}>
            <Button type="text" size="small" danger icon={<DeleteOutlined />} onClick={(e) => e.stopPropagation()} />
          </Popconfirm>
        </Space>
      )
    }
  ]

  // Determine which page to show
  if (!currentTmpl) {
    return (
      <div className="admin-panel">
        <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600, marginBottom: 16 }}>填报表单</h2>

        <Space wrap align="center" size={8} style={{ width: '100%', marginBottom: 12 }}>
          <SearchBar
            fields={[{ key: 'name', tip: '按名称搜索表单' }, { key: 'description', tip: '按描述搜索' }]}
            onSearch={setTmplSearch}
            onCancel={() => setTmplSearch({})}
          />
          <Button icon={<ReloadOutlined />} onClick={loadTemplates}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={openTmplCreate}>新建表单</Button>
        </Space>

        <Table
          columns={tmplColumns}
          dataSource={filteredTemplates}
          rowKey="id"
          loading={tmplLoading}
          pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 个表单`, position: ['bottomCenter'] }}
          size="small"
          onRow={(record) => ({
            onClick: () => openDetail(record),
            style: { cursor: 'pointer' }
          })}
        />

        {/* Template Modal */}
        <Modal
          title={editingTmpl ? `编辑表单 - ${editingTmpl.name}` : '新增表单'}
          open={tmplModal}
          onCancel={() => setTmplModal(false)}
          onOk={handleTmplSubmit}
          okText="保存"
        >
          <Form form={tmplForm} layout="vertical">
            <Form.Item label="表单名称 *" name="name" rules={[{ required: true }]}>
              <Input placeholder="例如：2026年私营企业年报" />
            </Form.Item>
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item label="适用企业类型" name="entity_type" initialValue="private">
                  <Select options={[
                    { label: '私营企业', value: 'private' },
                    { label: '非私营企业', value: 'non_private' },
                    { label: '个体工商户', value: 'individual' },
                    { label: '其他', value: 'other' }
                  ]} />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item label="版本号" name="current_version" initialValue="1.0">
                  <Input placeholder="如：2.1" />
                </Form.Item>
              </Col>
            </Row>
            <Form.Item label="状态" name="is_published" valuePropName="checked" initialValue={false}>
              <Select options={[
                { label: '草稿', value: 0 },
                { label: '已发布', value: 1 }
              ]} />
            </Form.Item>
            <Form.Item label="说明" name="description">
              <Input.TextArea rows={2} placeholder="表单用途说明" />
            </Form.Item>
          </Form>
        </Modal>
      </div>
    )
  }

  // ===== Detail page =====
  return (
    <div className="admin-panel">
      <Breadcrumb style={{ marginBottom: 12 }} items={[
        { title: <a onClick={() => setCurrentTmpl(null)}><ArrowLeftOutlined style={{ marginRight: 4 }} />返回列表</a> },
        { title: <span style={{ fontWeight: 600 }}>{currentTmpl.name}</span> }
      ]} />
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>表单详情 — {currentTmpl.name}</h2>
          <p style={{ margin: '4px 0 0', color: '#666', fontSize: 13 }}>
            {currentTmpl.description || '该表单暂无描述'}
          </p>
        </div>
        <Space>
          <Button icon={<EditOutlined />} onClick={() => openTmplEdit(currentTmpl)}>编辑</Button>
          <Popconfirm title="确定删除该表单？" onConfirm={() => {
            handleTmplDelete(currentTmpl.id)
            setCurrentTmpl(null)
          }}>
            <Button danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      </div>

      <Tabs
        activeKey={detailTab}
        onChange={setDetailTab}
        items={[
          // "信息项管理"放前面
          { key: 'items', label: `信息项管理（${items.length}）`, children: (
            <>
              <div style={{ marginBottom: 12, display: 'flex', justifyContent: 'space-between' }}>
                <Space wrap>
                  <Select
                    placeholder="按分类筛选" allowClear style={{ width: 150 }}
                    options={ITEM_CATEGORIES}
                    value={itemFilter}
                    onChange={(v) => { setItemFilter(v); loadItems(v) }}
                  />
                  <SearchBar
                    fields={[{ key: 'name', tip: '按名称搜索信息项' }, { key: 'code', tip: '按编码搜索' }]}
                    onSearch={setItemSearch}
                    onCancel={() => setItemSearch({})}
                  />
                </Space>
                <Button type="primary" icon={<PlusOutlined />} onClick={openItemCreate}>新增信息项</Button>
              </div>
              <Table
                columns={itemColumns}
                dataSource={filteredItems}
                rowKey="id"
                loading={itemsLoading}
                pagination={{ pageSize: 15, showTotal: (t) => `共 ${t} 个信息项`, position: ['bottomCenter'] }}
                size="small"
                scroll={{ x: 900 }}
              />
            </>
          )},
          { key: 'info', label: '基本信息', children: (
            <Card size="small" title="基本信息">
              <Row gutter={24}>
                <Col span={8}><Text strong>表单名称：</Text>{currentTmpl.name}</Col>
                <Col span={8}><Text strong>企业类型：</Text>{currentTmpl.entity_type || '—'}</Col>
                <Col span={8}><Text strong>状态：</Text><Tag color={currentTmpl.is_published ? 'green' : 'default'}>{currentTmpl.is_published ? '已发布' : '草稿'}</Tag></Col>
                <Col span={24}><Text strong>说明：</Text>{currentTmpl.description || '—'}</Col>
                <Col span={12}><Text strong>创建时间：</Text>{currentTmpl.created_at || '—'}</Col>
                <Col span={12}><Text strong>更新时间：</Text>{currentTmpl.updated_at || '—'}</Col>
              </Row>
            </Card>
          )},
          { key: 'linkage', label: `联动规则（${linkageRows.length}）`, children: (
            <Card size="small" title={`联动规则（${linkageRows.length} 条）`}
              extra={<Button size="small" icon={<LinkOutlined />} onClick={() => openLinkageConfig(currentTmpl)}>编辑联动</Button>}>
              {linkageRows.length === 0 ? (
                <Text type="secondary">暂无联动规则</Text>
              ) : (
                <Table
                  size="small"
                  pagination={false}
                  dataSource={linkageRows}
                  rowKey={(r, i) => `lg-${i}`}
                  columns={[
                    { title: '触发字段', dataIndex: 'trigger_field', key: 'tf' },
                    { title: '触发值', dataIndex: 'trigger_value', key: 'tv' },
                    { title: '目标字段', dataIndex: 'target_field', key: 'gf' },
                    { title: '动作', dataIndex: 'action', key: 'action', width: 90,
                      render: (a) => <Tag color={a === 'show' ? 'green' : a === 'hide' ? 'orange' : 'blue'}>{a === 'show' ? '显示' : a === 'hide' ? '隐藏' : '赋值'}</Tag> },
                    { title: '赋值', dataIndex: 'value', key: 'val' }
                  ]}
                />
              )}
            </Card>
          )},
        ]}
      />

      {/* Item Modal */}
      <Modal
        title={editingItem ? `编辑信息项 - ${editingItem.name}` : '新增信息项'}
        open={itemModal}
        onCancel={() => setItemModal(false)}
        onOk={handleItemSubmit}
        okText="保存"
      >
        <Form form={itemForm} layout="vertical">
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="字段编码 *" name="code" rules={[{ required: true }]}>
                <Input placeholder="英文标识，如 registered_capital" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="显示名称 *" name="name" rules={[{ required: true }]}>
                <Input placeholder="中文显示名" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={8}>
              <Form.Item label="字段类型" name="field_type" initialValue="text">
                <Select options={ITEM_TYPES} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item label="分类" name="category" initialValue="basic">
                <Select options={ITEM_CATEGORIES} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item label="是否必填" name="required" valuePropName="checked" initialValue={false}>
                <Select options={[
                  { label: '选填', value: 0 },
                  { label: '必填', value: 1 }
                ]} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item label="提示说明" name="placeholder">
            <Input placeholder="输入框内的提示文字" />
          </Form.Item>
          <Form.Item label="描述" name="description">
            <Input.TextArea rows={2} placeholder="字段说明" />
          </Form.Item>
          <Form.Item label="校验规则" name="verification">
            <Input placeholder="可选，正则或说明" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Template Modal */}
      <Modal
        title={editingTmpl ? `编辑表单 - ${editingTmpl.name}` : '新增表单'}
        open={tmplModal}
        onCancel={() => setTmplModal(false)}
        onOk={handleTmplSubmit}
        okText="保存"
      >
        <Form form={tmplForm} layout="vertical">
          <Form.Item label="表单名称 *" name="name" rules={[{ required: true }]}>
            <Input placeholder="例如：2026年私营企业年报" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="适用企业类型" name="entity_type" initialValue="private">
                <Select options={[
                  { label: '私营企业', value: 'private' },
                  { label: '非私营企业', value: 'non_private' },
                  { label: '个体工商户', value: 'individual' },
                  { label: '其他', value: 'other' }
                ]} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="版本号" name="current_version" initialValue="1.0">
                <Input placeholder="如：2.1" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item label="状态" name="is_published" valuePropName="checked" initialValue={false}>
            <Select options={[
              { label: '草稿', value: 0 },
              { label: '已发布', value: 1 }
            ]} />
          </Form.Item>
          <Form.Item label="说明" name="description">
            <Input.TextArea rows={2} placeholder="表单用途说明" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Linkage Config Modal */}
      <Modal
        title="配置字段联动规则"
        open={linkageModal}
        onCancel={() => setLinkageModal(false)}
        onOk={async () => {
          await handleLinkageSave()
          // 同步刷新当前详情
          if (currentTmpl) {
            setTemplates((prev) =>
              prev.map((t) => t.id === currentTmpl.id ? { ...t, linkage: JSON.stringify(linkageRows) } : t)
            )
            setCurrentTmpl((t) => t && t.id === currentTmpl.id ? { ...t, linkage: JSON.stringify(linkageRows) } : t)
          }
        }}
        okText="保存规则"
        width={780}
      >
        <p style={{ color: '#666', fontSize: 12, marginBottom: 12 }}>
          当「触发字段」的值为「触发值」时，对「目标字段」执行对应动作
        </p>
        <Table
          size="small"
          pagination={false}
          dataSource={linkageRows}
          rowKey={(r, i) => i}
          columns={[
            {
              title: '触发字段', dataIndex: 'trigger_field', key: 'tf', width: 140,
              render: (v, r, i) => (
                <Input size="small" value={v} onChange={e => updateLinkageRow(i, 'trigger_field', e.target.value)} placeholder="字段标识" />
              )
            },
            {
              title: '触发值', dataIndex: 'trigger_value', key: 'tv', width: 120,
              render: (v, r, i) => (
                <Input size="small" value={v} onChange={e => updateLinkageRow(i, 'trigger_value', e.target.value)} placeholder="等于此值时" />
              )
            },
            {
              title: '目标字段', dataIndex: 'target_field', key: 'gf', width: 140,
              render: (v, r, i) => (
                <Input size="small" value={v} onChange={e => updateLinkageRow(i, 'target_field', e.target.value)} placeholder="字段标识" />
              )
            },
            {
              title: '动作', dataIndex: 'action', key: 'action', width: 100,
              render: (v, r, i) => (
                <Select size="small" value={v} onChange={e => updateLinkageRow(i, 'action', e)}
                  options={[
                    { label: '显示', value: 'show' },
                    { label: '隐藏', value: 'hide' },
                    { label: '赋值', value: 'set_value' }
                  ]}
                />
              )
            },
            {
              title: '赋值', dataIndex: 'value', key: 'val', width: 120,
              render: (v, r, i) => (
                <Input size="small" value={v} onChange={e => updateLinkageRow(i, 'value', e.target.value)}
                  placeholder="set_value 时生效" disabled={r.action !== 'set_value'} />
              )
            },
            {
              key: 'del', width: 40,
              render: (_, r, i) => (
                <Button type="link" size="small" danger icon={<DeleteOutlined />} onClick={() => removeLinkageRow(i)} />
              )
            }
          ]}
        />
        <Button type="dashed" icon={<PlusOutlined />} onClick={addLinkageRow}
          style={{ width: '100%', marginTop: 12 }}>
          添加联动规则
        </Button>
      </Modal>
    </div>
  )
}
