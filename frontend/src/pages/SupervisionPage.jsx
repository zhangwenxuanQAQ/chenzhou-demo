import React, { useState, useEffect } from 'react'
import {
  Card, Row, Col, Table, Tag, Statistic, Select, Button, Space,
  Progress, Typography, message, Dropdown
} from 'antd'
import {
  BarChartOutlined, AlertOutlined, CheckCircleOutlined,
  ClockCircleOutlined, PlusOutlined
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import apiClient from '../services/api'
import { useTabContext } from '../context'

const { Text } = Typography

const levelConfig = {
  high: { color: 'red', label: '高风险' },
  medium: { color: 'orange', label: '中风险' },
  low: { color: 'gold', label: '低风险' },
  good: { color: 'green', label: '信用良好' }
}

const statusConfig = {
  discovered: { color: 'default', label: '已发现' },
  assigned: { color: 'processing', label: '已分配' },
  processing: { color: 'warning', label: '处理中' },
  completed: { color: 'success', label: '已完成' },
  overdue: { color: 'error', label: '已超时' },
  closed: { color: 'default', label: '已关闭' }
}

export default function SupervisionPage() {
  const [tasks, setTasks] = useState([])
  const [stats, setStats] = useState(null)
  const [classification, setClassification] = useState(null)
  const [filterLevel, setFilterLevel] = useState(undefined)
  const [filterStatus, setFilterStatus] = useState(undefined)
  const navigate = useNavigate()

  const loadData = async () => {
    try {
      const [tasksRes, statsRes, classRes] = await Promise.all([
        apiClient.getSupervisionTasks({ level: filterLevel, status: filterStatus }),
        apiClient.getSupervisionStats(),
        apiClient.getClassification()
      ])
      setTasks(tasksRes.data || [])
      setStats(statsRes.data)
      setClassification(classRes.data)
    } catch (e) {
      message.error('加载数据失败')
    }
  }

  useEffect(() => { loadData() }, [filterLevel, filterStatus])

  const columns = [
    {
      title: '任务名称',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
      render: (name, record) => (
        <div>
          <Text strong>{name}</Text>
          {record.description && (
            <div style={{ fontSize: 12, color: '#999' }}>{record.description.slice(0, 40)}…</div>
          )}
        </div>
      )
    },
    {
      title: '企业类型',
      dataIndex: 'entity_type',
      key: 'entity_type',
      width: 120
    },
    {
      title: '风险等级',
      dataIndex: 'level',
      key: 'level',
      width: 100,
      render: (level) => {
        const cfg = levelConfig[level] || { color: 'default', label: level }
        return <Tag color={cfg.color}>{cfg.label}</Tag>
      }
    },
    {
      title: '任务类型',
      dataIndex: 'category',
      key: 'category',
      width: 100
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (status) => {
        const cfg = statusConfig[status] || { color: 'default', label: status }
        return <Tag color={cfg.color}>{cfg.label}</Tag>
      }
    },
    {
      title: '风险分',
      dataIndex: 'risk_score',
      key: 'risk_score',
      width: 100,
      render: (score) => (
        <Progress
          percent={score}
          size="small"
          strokeColor={score > 70 ? '#ff4d4f' : score > 40 ? '#fa8c16' : '#52c41a'}
          format={(p) => `${p}分`}
        />
      )
    },
    {
      title: '处理人',
      dataIndex: 'assignee',
      key: 'assignee',
      width: 160,
      render: (v) => v ? v : <Text type="secondary">未分配</Text>
    },
    {
      title: '截止日期',
      dataIndex: 'deadline',
      key: 'deadline',
      width: 110
    }
  ]

  return (
    <div className="animate-fade-in">
      {/* Stats Row */}
      <Row gutter={[12, 12]}>
        <Col span={6}>
          <Card size="small" style={{ borderLeft: '3px solid #1677ff' }}>
            <Statistic title="任务总数" value={stats?.total || 0} prefix={<BarChartOutlined />} />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" style={{ borderLeft: '3px solid #ff4d4f' }}>
            <Statistic title="高风险" value={stats?.by_level?.high || 0} valueStyle={{ color: '#ff4d4f' }}
              prefix={<AlertOutlined />} />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" style={{ borderLeft: '3px solid #fa8c16' }}>
            <Statistic title="已分配" value={stats?.by_status?.assigned || 0} valueStyle={{ color: '#fa8c16' }}
              prefix={<ClockCircleOutlined />} />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" style={{ borderLeft: '3px solid #52c41a' }}>
            <Statistic title="已完成" value={stats?.by_status?.completed || 0} valueStyle={{ color: '#52c41a' }}
              prefix={<CheckCircleOutlined />} />
          </Card>
        </Col>
      </Row>

      {/* Classification Section */}
      {classification && (
        <Card size="small" title="监管对象分级分布" style={{ marginTop: 12 }}>
          <Row gutter={16}>
            {classification.levels?.map(level => (
              <Col span={6} key={level.level}>
                <div style={{ textAlign: 'center', padding: 8 }}>
                  <div style={{ width: 48, height: 48, borderRadius: '50%', margin: '0 auto 8px',
                    background: level.color, display: 'flex', alignItems: 'center', justifyContent: 'center',
                    color: '#fff', fontSize: 16, fontWeight: 700 }}>
                    {level.count?.toLocaleString()}
                  </div>
                  <div style={{ fontWeight: 600, fontSize: 14 }}>{level.label}</div>
                  <div style={{ fontSize: 11, color: '#999' }}>{level.description}</div>
                </div>
              </Col>
            ))}
          </Row>
        </Card>
      )}

      {/* Filter + Table */}
      <Card size="small" style={{ marginTop: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
          <Space>
            <Select placeholder="筛选风险等级" allowClear style={{ width: 140 }}
              onChange={v => setFilterLevel(v)}
              options={[
                { value: 'high', label: '高风险' },
                { value: 'medium', label: '中风险' },
                { value: 'low', label: '低风险' },
                { value: 'good', label: '信用良好' }
              ]}
              value={filterLevel}
            />
            <Select placeholder="筛选状态" allowClear style={{ width: 140 }}
              onChange={v => setFilterStatus(v)}
              options={Object.entries(statusConfig).map(([k, v]) => ({ value: k, label: v.label }))}
              value={filterStatus}
            />
          </Space>
        </div>
        <Table
          columns={columns}
          dataSource={tasks}
          rowKey="id"
          size="small"
          pagination={{ pageSize: 10 }}
        />
      </Card>
    </div>
  )
}
