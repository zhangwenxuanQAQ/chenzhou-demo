import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Card, Row, Col, Typography, Tag, Statistic } from 'antd'
import {
  FormOutlined, MessageOutlined,
  UserOutlined, TableOutlined,
} from '@ant-design/icons'
import { useAuth } from '../context'

const { Title, Text } = Typography

const quickActions = [
  { key: '/filling', icon: <FormOutlined />, title: '智能填报', desc: 'AI 辅助填报，自动填充数据', color: '#1677ff' },
  { key: '/qa', icon: <MessageOutlined />, title: '智能问答', desc: '多模态问答，知识库驱动', color: '#52c41a' },
  { key: '/forms', icon: <TableOutlined />, title: '填报表单', desc: '表单模板配置与版本管理', color: '#eb2f96' },
  { key: '/users', icon: <UserOutlined />, title: '用户管理', desc: '用户、角色与 API Key 管理', color: '#8c8c8c' },
]

// 月度填报（演示数据）
const MONTHLY = [
  { label: '6月', value: 46 },
  { label: '7月', value: 58 },
  { label: '8月', value: 73 },
  { label: '9月', value: 81 },
  { label: '10月', value: 95 },
  { label: '11月', value: 132 },
]
// 状态占比
const STATUS = [
  { label: '已完成', value: 72, color: '#1677ff' },
  { label: '待审核', value: 19, color: '#faad14' },
  { label: '草稿', value: 9, color: '#d9d9d9' },
]

/* 数字滚动（纯 useEffect，无 useMemo） */
function useCountUp(target, duration = 800) {
  const [n, setN] = useState(0)
  useEffect(() => {
    let raf
    const start = performance.now()
    const tick = (t) => {
      const p = Math.min(1, (t - start) / duration)
      const eased = 1 - Math.pow(1 - p, 3)
      setN(target * eased)
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target, duration])
  return n
}

function StatNum({ value, suffix = '', suffixSm = false }) {
  const n = useCountUp(value)
  const isNum = typeof value === 'number'
  const display = isNum ? (Number.isInteger(value) ? Math.round(n) : n.toFixed(1)) : value
  return (
    <span style={{ fontSize: 26, fontWeight: 700, color: '#fff', lineHeight: 1 }}>
      {display}
      <span style={{ fontSize: suffixSm ? 13 : 15, marginLeft: 4 }}>{suffix}</span>
    </span>
  )
}

/* 环形占比（纯 SVG，无 hooks） */
function DonutChart({ data, size = 140, thickness = 18 }) {
  const r = (size - thickness) / 2
  const c = 2 * Math.PI * r
  let offsetAcc = 0
  return (
    <div style={{ position: 'relative', width: size, height: size }}>
      <svg width={size} height={size}>
        <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
          {data.map((d, i) => {
            const len = (d.value / 100) * c
            const seg = (
              <circle
                key={i}
                cx={size / 2}
                cy={size / 2}
                r={r}
                fill="transparent"
                stroke={d.color}
                strokeWidth={thickness}
                strokeDasharray={`${len} ${c - len}`}
                strokeDashoffset={-offsetAcc}
              />
            )
            offsetAcc += len
            return seg
          })}
        </g>
      </svg>
      <div style={{
        position: 'absolute', inset: 0,
        display: 'flex', flexDirection: 'column',
        alignItems: 'center', justifyContent: 'center',
      }}>
        <div style={{ fontSize: 22, fontWeight: 700 }}>100%</div>
        <Text type="secondary" style={{ fontSize: 12 }}>填报状态</Text>
      </div>
    </div>
  )
}

/* 月度柱状（静态高度，纯 div） */
function MonthlyChart() {
  const max = Math.max(...MONTHLY.map(m => m.value))
  return (
    <div style={{ display: 'flex', alignItems: 'flex-end', gap: 14, height: 180, padding: '10px 4px' }}>
      {MONTHLY.map((m) => (
        <div key={m.label} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6 }}>
          <div style={{ height: 130, width: '100%', display: 'flex', alignItems: 'flex-end', justifyContent: 'center' }}>
            <div
              style={{
                width: '60%',
                height: `${(m.value / max) * 100}%`,
                background: 'linear-gradient(180deg, #1677ff 0%, #69b1ff 100%)',
                borderRadius: 6,
              }}
            />
          </div>
          <Text type="secondary" style={{ fontSize: 11 }}>{m.value}</Text>
          <div style={{ fontSize: 11, color: '#999' }}>{m.label}</div>
        </div>
      ))}
    </div>
  )
}

export default function Dashboard() {
  const navigate = useNavigate()
  const { user, menus } = useAuth()
  const isAllMenu = menus === 'ALL'
  const menusArray = Array.isArray(menus) ? menus : []
  const visibleActions = quickActions.filter(item => isAllMenu || menusArray.includes(item.key))

  return (
    <div className="animate-fade-in" style={{ position: 'relative' }}>
      {/* Welcome banner */}
      <Card
        style={{
          marginBottom: 16, border: 0, overflow: 'hidden',
          background: 'linear-gradient(135deg, #1677ff 0%, #4096ff 70%, #69b1ff 100%)',
        }}
        bodyStyle={{ position: 'relative', padding: '22px 24px' }}
      >
        <svg
          style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: 0.08 }}
          viewBox="0 0 800 200"
          preserveAspectRatio="none"
        >
          <path d="M0,80 Q200,0 400,80 T800,80" stroke="#fff" strokeWidth="2" fill="none" />
          <path d="M0,120 Q200,200 400,120 T800,120" stroke="#fff" strokeWidth="2" fill="none" />
        </svg>
        <div style={{ position: 'relative', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <Title level={4} style={{ color: '#fff', margin: 0 }}>
              欢迎使用，{user?.display_name || user?.username || '用户'}
            </Title>
            <Text style={{ color: 'rgba(255,255,255,0.85)' }}>
              郴州市经营主体 AI 年报服务平台 — 智能填报 · 智能问答 · 分级监管
            </Text>
          </div>
          <div style={{ display: 'flex', gap: 32 }}>
            <div style={{ textAlign: 'center' }}>
              <StatNum value={2} />
              <Text style={{ color: 'rgba(255,255,255,0.75)', fontSize: 12 }}>核心场景</Text>
            </div>
            <div style={{ textAlign: 'center' }}>
              <StatNum value={132} suffix="份" suffixSm />
              <Text style={{ color: 'rgba(255,255,255,0.75)', fontSize: 12 }}>本月填报</Text>
            </div>
            <div style={{ textAlign: 'center' }}>
              <StatNum value={96.4} suffix="个点" suffixSm />
              <Text style={{ color: 'rgba(255,255,255,0.75)', fontSize: 12 }}>数据精准度</Text>
            </div>
          </div>
        </div>
      </Card>

      {/* KPI cards */}
      <Row gutter={[12, 12]} style={{ marginBottom: 12 }}>
        {[
          { label: '已发布模板', value: 24, color: '#1677ff', suffix: '个' },
          { label: '接入智能体', value: 12, color: '#52c41a', suffix: '个' },
          { label: '本月问答', value: 342, color: '#eb2f96', suffix: '次' },
          { label: '注册企业', value: 1876, color: '#faad14', suffix: '家' },
        ].map((k) => (
          <Col span={6} key={k.label}>
            <Card size="small" style={{ borderLeft: `4px solid ${k.color}` }}>
              <Statistic
                value={k.value}
                suffix={k.suffix}
                valueStyle={{ color: k.color, fontSize: 22, fontWeight: 700 }}
                title={<span style={{ fontSize: 13, color: '#666' }}>{k.label}</span>}
              />
            </Card>
          </Col>
        ))}
      </Row>

      {/* Charts row */}
      <Row gutter={[12, 12]} style={{ marginBottom: 12 }}>
        <Col span={14}>
          <Card size="small" title="月度填报趋势" extra={<Tag color="blue">演示数据</Tag>}>
            <MonthlyChart />
          </Card>
        </Col>
        <Col span={10}>
          <Card size="small" title="填报状态占比">
            <Row gutter={16}>
              <Col span={10}>
                <DonutChart data={STATUS} />
              </Col>
              <Col span={14}>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 14, paddingTop: 10 }}>
                  {STATUS.map((s) => (
                    <div key={s.label} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span style={{
                        width: 12, height: 12, borderRadius: 3,
                        background: s.color,
                      }} />
                      <Text style={{ flex: 1 }}>{s.label}</Text>
                      <span style={{ fontWeight: 600 }}>{s.value}%</span>
                    </div>
                  ))}
                </div>
              </Col>
            </Row>
          </Card>
        </Col>
      </Row>

      {/* Quick actions */}
      <Title level={5} style={{ marginBottom: 12 }}>快捷功能</Title>
      <Row gutter={[12, 12]}>
        {visibleActions.map(item => (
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
    </div>
  )
}
