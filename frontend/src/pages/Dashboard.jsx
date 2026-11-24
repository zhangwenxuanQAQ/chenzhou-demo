import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Card, Row, Col, Typography, Space, Tag, Statistic, Progress } from 'antd'
import {
  FormOutlined, MessageOutlined, BarChartOutlined, FileTextOutlined,
  RobotOutlined, UserOutlined, TableOutlined, BookOutlined,
  CheckCircleOutlined, ClockCircleOutlined, ExclamationCircleOutlined
} from '@ant-design/icons'
import { useAuth } from '../context'
import apiClient from '../services/api'

const { Title, Text } = Typography

const quickActions = [
  { key: '/filling', icon: <FormOutlined />, title: '智能填报', desc: 'AI辅助填报，智能预填数据', color: '#1677ff' },
  { key: '/qa', icon: <MessageOutlined />, title: '智能问答', desc: '多模态问答，知识库驱动', color: '#52c41a' },
  { key: '/supervision', icon: <BarChartOutlined />, title: '分级分类监管', desc: '智能分级，任务派发', color: '#fa541c' },
  { key: '/report', icon: <FileTextOutlined />, title: '报告自动生成', desc: '多维报表，一键生成', color: '#722ed1' },
  { key: '/forms', icon: <TableOutlined />, title: '表单管理', desc: '表单模板配置与版本管理', color: '#eb2f96' },
  { key: '/users', icon: <UserOutlined />, title: '用户管理', desc: '用户权限与API Key管理', color: '#8c8c8c' },
]

export default function Dashboard() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const [stats, setStats] = useState(null)

  useEffect(() => {
    // Load supervision stats for dashboard
    apiClient.getSupervisionStats().then(res => setStats(res.data)).catch(() => {})
  }, [])

  return (
    <div className="animate-fade-in">
      {/* Welcome Section */}
      <Card style={{ marginBottom: 16, background: 'linear-gradient(135deg, #1677ff 0%, #4096ff 100%)', border: 0 }}>
        <div style={{ color: '#fff', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <Title level={4} style={{ color: '#fff', margin: 0 }}>
              欢迎使用，{user?.display_name || user?.username || '用户'}
            </Title>
            <Text style={{ color: 'rgba(255,255,255,0.85)' }}>
              郴州市经营主体AI年报服务平台 — 智能填报 · 智能问答 · 分级分类监管 · 报告自动生成
            </Text>
          </div>
          <div style={{ display: 'flex', gap: 16 }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: 28, fontWeight: 700 }}>4</div>
              <div style={{ fontSize: 12, opacity: 0.8 }}>核心场景</div>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: 28, fontWeight: 700 }}>AI</div>
              <div style={{ fontSize: 12, opacity: 0.8 }}>大模型</div>
            </div>
          </div>
        </div>
      </Card>

      {/* Quick Actions */}
      <Title level={5} style={{ marginBottom: 12 }}>快捷功能</Title>
      <Row gutter={[12, 12]}>
        {quickActions.map(item => (
          <Col span={8} key={item.key}>
            <Card
              hoverable
              onClick={() => navigate(item.key)}
              style={{ borderColor: item.color, borderWidth: 1 }}
              bodyStyle={{ padding: '20px 16px' }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                <div style={{
                  width: 44, height: 44, borderRadius: 8,
                  background: item.color + '15',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: 20, color: item.color
                }}>
                  {item.icon}
                </div>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 15 }}>{item.title}</div>
                  <div style={{ fontSize: 12, color: '#999' }}>{item.desc}</div>
                </div>
              </div>
            </Card>
          </Col>
        ))}
      </Row>

      {/* Stats */}
      <Title level={5} style={{ margin: '20px 0 12px' }}>监管概览</Title>
      <Row gutter={[12, 12]}>
        <Col span={6}>
          <Card>
            <Statistic title="监管任务总数" value={stats?.total || 0} prefix={<BarChartOutlined />} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic
              title="高风险任务"
              value={stats?.by_level?.high || 0}
              valueStyle={{ color: '#ff4d4f' }}
              prefix={<ExclamationCircleOutlined />}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic
              title="已分配任务"
              value={stats?.by_status?.assigned || 0}
              valueStyle={{ color: '#fa8c16' }}
              prefix={<ClockCircleOutlined />}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic
              title="平均风险分"
              value={stats?.avg_risk_score || 0}
              precision={1}
              suffix="分"
              prefix={<CheckCircleOutlined />}
            />
          </Card>
        </Col>
      </Row>
    </div>
  )
}
