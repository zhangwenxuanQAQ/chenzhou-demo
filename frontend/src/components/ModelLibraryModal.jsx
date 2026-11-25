import React, { useEffect, useState } from 'react'
import { Modal, Input, Table, Tag } from 'antd'
import { ApiOutlined } from '@ant-design/icons'
import { apiClient } from '../services/api'

/**
 * 从模型库选择模型：选择后通过 onPick 回调将 {name, url, api_key, provider, version} 回填到表单
 * - 模糊搜索：name / display_name / provider
 * - 列：显示名 / 模型名 / 提供商 / 版本 / 默认
 */
export default function ModelLibraryModal({ open, onClose, onPick }) {
  const [models, setModels] = useState([])
  const [loading, setLoading] = useState(false)
  const [selectedRow, setSelectedRow] = useState(null)
  const [search, setSearch] = useState('')

  useEffect(() => {
    if (!open) return
    let cancelled = false
    setLoading(true)
    apiClient.getModels()
      .then((res) => {
        if (cancelled) return
        setModels(res.data || [])
      })
      .catch(() => setModels([]))
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [open])

  const filtered = models.filter((m) => {
    const kw = search.trim().toLowerCase()
    if (!kw) return true
    return (
      (m.display_name || '').toLowerCase().includes(kw) ||
      (m.name || '').toLowerCase().includes(kw) ||
      (m.provider || '').toLowerCase().includes(kw)
    )
  })

  const handleOk = () => {
    if (!selectedRow) return
    onPick?.(selectedRow)
    onClose?.()
  }

  return (
    <Modal
      title={<span><ApiOutlined style={{ marginRight: 6 }} />从模型库选择</span>}
      open={open}
      onCancel={onClose}
      onOk={handleOk}
      okText="选择"
      cancelText="取消"
      okButtonProps={{ disabled: !selectedRow }}
      width={720}
      destroyOnClose
    >
      <div style={{ marginBottom: 12 }}>
        <Input.Search
          allowClear
          placeholder="搜索（显示名 / 模型名 / 提供商）"
          value={search}
          onChange={(e) => setSearch(e.target.value || '')}
        />
      </div>
      <Table
        rowKey="id"
        size="small"
        loading={loading}
        dataSource={filtered}
        rowSelection={{
          type: 'radio',
          selectedRowKeys: selectedRow ? [selectedRow.id] : [],
          onChange: (_keys, rows) => setSelectedRow(rows[0] || null),
        }}
        pagination={{ pageSize: 8, size: 'small', hideOnSinglePage: true }}
        columns={[
          { title: '显示名', dataIndex: 'display_name', key: 'display_name',
            render: (v) => v || <span style={{ color: '#bfbfbf' }}>-</span> },
          { title: '模型名', dataIndex: 'name', key: 'name', render: (v) => <code style={{ fontSize: 12 }}>{v}</code> },
          { title: '提供商', dataIndex: 'provider', key: 'provider', width: 90 },
          { title: '版本', dataIndex: 'version', key: 'version', width: 80,
            render: (v) => v ? <Tag>{v}</Tag> : <span style={{ color: '#bfbfbf' }}>-</span> },
          { title: '默认', dataIndex: 'is_default', key: 'is_default', width: 60,
            render: (v) => (v ? <Tag color="blue">默认</Tag> : <span style={{ color: '#bfbfbf' }}>-</span>) },
        ]}
      />
    </Modal>
  )
}
