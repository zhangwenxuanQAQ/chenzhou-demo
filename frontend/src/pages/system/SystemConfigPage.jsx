import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Alert, Button, Card, Input, Modal, Select, Space, Switch, Table, Tabs, Tag, Tooltip, message,
} from 'antd'
import {
  ApiOutlined, ControlOutlined, EditOutlined, FieldTimeOutlined, SafetyOutlined,
  SettingOutlined, ThunderboltOutlined,
} from '@ant-design/icons'
import { apiClient } from '../../services/api'
import './system.css'

const SCOPE_META = {
  申报: { icon: <FieldTimeOutlined />, desc: '申报期、提醒策略与历史数据复用' },
  核验: { icon: <ControlOutlined />, desc: '跨部门比对与逻辑校验阈值' },
  监管: { icon: <SafetyOutlined />, desc: '分级分类评分权重与核查时限' },
  智能体: { icon: <ThunderboltOutlined />, desc: '大模型工具调用与兜底策略' },
  接口: { icon: <ApiOutlined />, desc: '对外接口限流与数据同步窗口' },
  安全: { icon: <SafetyOutlined />, desc: '脱敏与日志留存等安全基线' },
}

export default function SystemConfigPage() {
  const [data, setData] = useState({ list: [], scopes: [] })
  const [loading, setLoading] = useState(false)
  const [editing, setEditing] = useState(null)
  const [draft, setDraft] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiClient.systemParams()
      setData(res.data || { list: [], scopes: [] })
    } catch (e) {
      message.error('参数加载失败')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const grouped = useMemo(() => {
    const map = {}
    ;(data.list || []).forEach(p => {
      map[p.scope] = map[p.scope] || []
      map[p.scope].push(p)
    })
    return map
  }, [data])

  const submit = async () => {
    if (!editing) return
    try {
      await apiClient.updateSystemParam(editing.key, draft)
      message.success(`参数 ${editing.key} 已更新并即时生效，变更已记入审计日志`)
      setEditing(null)
      load()
    } catch (e) {
      message.error(e?.response?.data?.detail || '参数更新失败')
    }
  }

  const renderValue = (record) => {
    if (record.value_type === 'bool') {
      return <Tag color={record.value === 'true' ? 'green' : 'default'}>{record.value === 'true' ? '启用' : '关闭'}</Tag>
    }
    return <code className="sys-code">{record.value}</code>
  }

  const columns = [
    { title: '参数说明', dataIndex: 'description', width: 260 },
    { title: '参数键', dataIndex: 'key', width: 250, render: v => <code className="sys-code">{v}</code> },
    { title: '当前值', dataIndex: 'value', width: 150, render: (_, r) => renderValue(r) },
    { title: '类型', dataIndex: 'value_type', width: 88, render: v => <Tag>{v}</Tag> },
    { title: '最近修改', width: 200, render: (_, r) => `${r.updated_by || '—'} · ${r.updated_at || '—'}` },
    {
      title: '操作', key: 'op', width: 90,
      render: (_, r) => (
        <Tooltip title="修改后即时生效并记录审计日志">
          <a onClick={() => { setEditing(r); setDraft(r.value) }}><EditOutlined /> 修改</a>
        </Tooltip>
      ),
    },
  ]

  return (
    <div className="sys-page">
      <Alert
        type="info"
        showIcon
        icon={<SettingOutlined />}
        message="参数配置统一入口：系统参数 / 业务参数 / 接口参数，支持即时生效与定时生效"
        description="参数修改留痕（操作人、变更前后值、时间），接口类参数支持灰度下发；分级部署时支持上级统配 + 下级微调。"
        style={{ marginBottom: 12 }}
      />

      <Card size="small" className="sys-card" loading={loading}>
        <Tabs
          items={(data.scopes || []).map(scope => ({
            key: scope,
            label: (
              <span className="sys-scope-tab">
                {SCOPE_META[scope]?.icon} {scope}
                <em>{(grouped[scope] || []).length}</em>
              </span>
            ),
            children: (
              <>
                <p className="sys-scope-desc">{SCOPE_META[scope]?.desc || '业务运行参数'}</p>
                <Table
                  rowKey="key"
                  size="small"
                  pagination={false}
                  dataSource={grouped[scope] || []}
                  columns={columns}
                />
              </>
            ),
          }))}
        />
      </Card>

      <Modal
        title={<span><EditOutlined /> 修改参数 · {editing?.key}</span>}
        open={!!editing}
        onCancel={() => setEditing(null)}
        onOk={submit}
        okText="保存并生效"
      >
        <p className="sys-modal-desc">{editing?.description}</p>
        {editing?.value_type === 'bool' ? (
          <Space>
            <Switch checked={draft === 'true'} onChange={v => setDraft(v ? 'true' : 'false')} />
            <span>{draft === 'true' ? '启用' : '关闭'}</span>
          </Space>
        ) : editing?.value_type === 'int' ? (
          <Input type="number" value={draft} onChange={e => setDraft(e.target.value)} addonAfter="数值" />
        ) : editing?.value_type === 'date' ? (
          <Select value={draft} onChange={setDraft} style={{ width: '100%' }}
            options={['2026-06-30', '2026-05-31', '2026-07-31'].map(v => ({ label: v, value: v }))} />
        ) : (
          <Input value={draft} onChange={e => setDraft(e.target.value)} />
        )}
        <p className="sys-modal-tip">保存后立即生效，并记录「参数修改」审计日志。</p>
      </Modal>

      <Card size="small" className="sys-card" title="版本与发布管理" style={{ marginTop: 12 }}>
        <div className="sys-release">
          {[
            ['填报模板版本', 'v2026.1（国家市场监管总局 2025 年度年报模板）', '生效中'],
            ['分级规则版本', 'v2026.11（12 条规则，含长期零申报 / 地址异常）', '生效中'],
            ['评分模型版本', 'v2026.11（信用 40 / 数据 35 / 行业 25）', '生效中'],
            ['接口网关版本', 'v1.4（限流 20 QPS，熔断阈值 50%）', '灰度中'],
          ].map(([name, detail, status]) => (
            <div key={name} className="sys-release-item">
              <div>
                <strong>{name}</strong>
                <em>{detail}</em>
              </div>
              <Space>
                <Tag color={status === '生效中' ? 'green' : 'blue'}>{status}</Tag>
                <Button size="small" type="link">版本对比</Button>
                <Button size="small" type="link" onClick={() => message.success('已创建回滚任务（演示）')}>回滚</Button>
              </Space>
            </div>
          ))}
        </div>
      </Card>
    </div>
  )
}
