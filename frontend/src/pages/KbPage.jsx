import React, { useState, useEffect } from 'react'
import {
  Table, Button, Space, Tag, Modal, Form, Input,
  message, Popconfirm, Card, Row, Col, Statistic,
  Tooltip, Select, Upload
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, DeleteOutlined,
  SearchOutlined, UploadOutlined, BookOutlined,
  FileTextOutlined, FilePdfOutlined, FileMarkdownOutlined
} from '@ant-design/icons'
import apiClient from '../services/api'

const KB_CATEGORIES = [
  { label: '法规政策', value: 'policy' },
  { label: '办事指南', value: 'guide' },
  { label: '常见问题', value: 'faq' },
  { label: '表格说明', value: 'form_desc' },
  { label: '其他', value: 'other' },
]

const FILE_ICONS = {
  pdf: <FilePdfOutlined style={{ color: '#f5222d' }} />,
  doc: <FileTextOutlined style={{ color: '#1677ff' }} />,
  docx: <FileTextOutlined style={{ color: '#1677ff' }} />,
  txt: <FileTextOutlined style={{ color: '#666' }} />,
  md: <FileMarkdownOutlined style={{ color: '#52c41a' }} />,
}

function getFileIcon(filename) {
  const ext = (filename || '').split('.').pop()?.toLowerCase()
  return FILE_ICONS[ext] || <FileTextOutlined />
}

export default function KbPage() {
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchQ, setSearchQ] = useState('')
  const [catFilter, setCatFilter] = useState()
  const [modalOpen, setModalOpen] = useState(false)
  const [detailModal, setDetailModal] = useState(null)
  const [form] = Form.useForm()

  const loadDocs = async (q, category) => {
    setLoading(true)
    try {
      if (q) {
        const res = await apiClient.searchKb(q)
        setDocs(res.data || [])
      } else {
        const res = await apiClient.getKbDocuments(category)
        setDocs(res.data || [])
      }
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadDocs() }, [])

  const handleSearch = () => {
    loadDocs(searchQ, catFilter)
  }

  const openCreate = () => {
    form.resetFields()
    setModalOpen(true)
  }

  const handleCreate = async () => {
    try {
      const values = await form.validateFields()
      await apiClient.addKbDoc({
        name: values.title,
        category: values.category,
        content: values.content,
        file_type: 'txt',
      })
      message.success('知识库条目已添加')
      setModalOpen(false)
      loadDocs(searchQ, catFilter)
    } catch (e) {
      if (e.errorFields) return
      message.error(e.response?.data?.detail || '添加失败')
    }
  }

  const handleDelete = (id) => {
    Popconfirm({
      title: '确定删除该知识库文档？',
      onConfirm: async () => {
        try {
          await apiClient.deleteKbDoc(id)
          message.success('已删除')
          loadDocs(searchQ, catFilter)
        } catch (e) {
          message.error(e.response?.data?.detail || '删除失败')
        }
      }
    })
  }

  const handleUpload = async (file) => {
    const formData = new FormData()
    formData.append('file', file)
    try {
      const res = await apiClient.uploadKbFile(formData)
      message.success('文件已上传到知识库')
      loadDocs(searchQ, catFilter)
    } catch (e) {
      message.error(e.response?.data?.detail || '上传失败')
    }
    return false // prevent antd default upload
  }

  const columns = [
    {
      title: '名称/标题', dataIndex: 'name', key: 'name', width: 280,
      render: (t) => (
        <Space>
          {t && getFileIcon(t)}
          <span style={{ fontWeight: 500 }}>{t}</span>
        </Space>
      )
    },
    {
      title: '分类', dataIndex: 'category', key: 'category', width: 110,
      render: (c) => <Tag color="blue">{c}</Tag>
    },
    {
      title: '类型', dataIndex: 'file_type', key: 'file_type', width: 80,
      render: (t) => <Tag>{t}</Tag>
    },
    {
      title: '内容摘要', dataIndex: 'content_preview', key: 'content', width: 160, ellipsis: true,
      render: (t) => t ? (
        <span style={{ fontSize: 12, color: '#666' }}>{t.length > 24 ? t.slice(0, 24) + '…' : t}</span>
      ) : '—'
    },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 170 },
    {
      title: '操作', key: 'actions', width: 150, fixed: 'right',
      render: (_, r) => (
        <Space size={4}>
          <Tooltip title="查看内容">
            <Button type="text" size="small" icon={<FileTextOutlined />}
              onClick={() => setDetailModal(r)} />
          </Tooltip>
          <Popconfirm title="确定删除？" onConfirm={() => {
            apiClient.deleteKbDoc(r.id).then(() => {
              message.success('已删除')
              loadDocs(searchQ, catFilter)
            }).catch(() => message.error('删除失败'))
          }}>
            <Button type="text" size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      )
    }
  ]

  return (
    <div className="admin-panel">
      <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600, marginBottom: 16 }}>知识库</h2>

      <Space wrap align="center" size={8} style={{ width: '100%', marginBottom: 12 }}>
        <Input.Search
          placeholder="搜索知识库内容..."
          allowClear
          onSearch={handleSearch}
          onChange={e => setSearchQ(e.target.value)}
          style={{ width: 280 }}
        />
        <Select
          placeholder="按分类筛选"
          allowClear
          style={{ width: 160 }}
          options={KB_CATEGORIES}
          value={catFilter}
          onChange={(v) => { setCatFilter(v); loadDocs(searchQ, v) }}
        />
        <Upload beforeUpload={handleUpload} showUploadList={false} accept=".pdf,.doc,.docx,.txt,.md">
          <Button icon={<UploadOutlined />}>上传文档</Button>
        </Upload>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建条目</Button>
      </Space>

      <Table
        columns={columns}
        dataSource={docs}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 12, showTotal: (t) => `共 ${t} 篇文档`, position: ['bottomCenter'] }}
        size="small"
      />

      {/* Add Modal */}
      <Modal
        title="添加知识库条目"
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleCreate}
        okText="添加"
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        <Form form={form} layout="vertical">
          <Form.Item label="标题" name="title" rules={[{ required: true, message: '请输入标题' }]}>
            <Input placeholder="文章标题" />
          </Form.Item>
          <Form.Item label="分类" name="category" initialValue="policy" rules={[{ required: true }]}>
            <Select options={KB_CATEGORIES} />
          </Form.Item>
          <Form.Item label="内容" name="content" rules={[{ required: true, message: '请输入内容' }]}>
            <Input.TextArea rows={6} placeholder="知识条目内容（支持 Markdown 格式）" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Detail Modal */}
      <Modal
        title={detailModal?.name || '文档详情'}
        open={!!detailModal}
        onCancel={() => setDetailModal(null)}
        footer={[<Button key="close" onClick={() => setDetailModal(null)}>关闭</Button>]}
        width={720}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        {detailModal && (
          <div>
            <div style={{ marginBottom: 12 }}>
              <Tag color="blue">{detailModal.category}</Tag>
              {detailModal.file_type && <Tag>{detailModal.file_type}</Tag>}
              {detailModal.created_at && <span style={{ color: '#999', fontSize: 12, marginLeft: 8 }}>创建：{detailModal.created_at}</span>}
            </div>
            <div style={{
              border: '1px solid #f0f0f0', borderRadius: 6, padding: 16,
              background: '#fafafa', maxHeight: 480, overflowY: 'auto',
              whiteSpace: 'pre-wrap', lineHeight: 1.8, fontSize: 13
            }}>
              {detailModal.content || detailModal.content_preview || <span style={{ color: '#ccc' }}>暂无内容</span>}
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
