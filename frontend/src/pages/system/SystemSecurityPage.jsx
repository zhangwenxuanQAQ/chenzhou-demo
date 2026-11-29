import React, { useEffect, useState } from 'react'
import { Button, Card, Col, Row, Statistic, Table, Tag, Timeline, message } from 'antd'
import {
  CheckCircleOutlined, CloudServerOutlined, FileProtectOutlined, LockOutlined,
  SafetyCertificateOutlined, ShareAltOutlined, WarningOutlined,
} from '@ant-design/icons'
import { apiClient } from '../../services/api'
import './system.css'

const LEVEL_COLOR = { L1: 'green', L2: 'blue', L3: 'orange', L4: 'red' }
const LEVEL_TEXT = { L1: '公开', L2: '内部', L3: '敏感', L4: '核心' }

export default function SystemSecurityPage() {
  const [data, setData] = useState({ fields: [], policies: [], share: [], summary: {}, auditRecent: [] })
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    setLoading(true)
    apiClient.dataSecurity()
      .then(res => setData(res.data || {}))
      .catch(() => message.error('安全数据加载失败'))
      .finally(() => setLoading(false))
  }, [])

  const summary = data.summary || {}

  return (
    <div className="sys-page">
      <Row gutter={12} className="sys-kpis">
        <Col span={4}><Card size="small"><Statistic title="字段级打标" value={summary.fields || 0} suffix="项" prefix={<FileProtectOutlined />} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="敏感字段 L3" value={summary.level3 || 0} suffix="项" valueStyle={{ color: '#e07b12' }} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="核心字段 L4" value={summary.level4 || 0} suffix="项" valueStyle={{ color: '#d4380d' }} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="生效共享授权" value={summary.shareActive || 0} suffix="个" prefix={<ShareAltOutlined />} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="提示词注入拦截" value={summary.injectionBlocked || 0} suffix="次" prefix={<LockOutlined />} valueStyle={{ color: '#2f7cf6' }} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="越权调用拦截" value={summary.overreachBlocked || 0} suffix="次" prefix={<WarningOutlined />} valueStyle={{ color: '#8a5cf6' }} /></Card></Col>
      </Row>

      <Row gutter={12}>
        <Col span={15}>
          <Card
            size="small"
            className="sys-card"
            title={<span><SafetyCertificateOutlined /> 数据分级分类与脱敏规则</span>}
            extra={<Button size="small" onClick={() => message.success('已生成数据安全合规报告（演示）')}>导出合规报告</Button>}
          >
            <Table
              rowKey="name"
              size="small"
              loading={loading}
              pagination={false}
              dataSource={data.fields || []}
              columns={[
                { title: '数据字段', dataIndex: 'name', width: 190 },
                { title: '敏感度', dataIndex: 'sensitivity', width: 90 },
                {
                  title: '分级', dataIndex: 'level', width: 110,
                  render: v => <Tag color={LEVEL_COLOR[v]}>{v} · {LEVEL_TEXT[v]}</Tag>,
                },
                { title: '脱敏 / 保护规则', dataIndex: 'rule' },
                {
                  title: '默认脱敏', dataIndex: 'masked', width: 90,
                  render: v => <Tag color={v ? 'green' : 'default'}>{v ? '是' : '否'}</Tag>,
                },
              ]}
            />
          </Card>

          <Card size="small" className="sys-card" title={<span><ShareAltOutlined /> 跨部门数据共享授权</span>} style={{ marginTop: 12 }}>
            <Table
              rowKey="dept"
              size="small"
              pagination={false}
              dataSource={data.share || []}
              columns={[
                { title: '共享部门', dataIndex: 'dept', width: 150 },
                { title: '共享数据范围', dataIndex: 'scope', width: 200 },
                { title: '使用用途', dataIndex: 'purpose', width: 180 },
                { title: '共享方式', dataIndex: 'mode', width: 100 },
                { title: '授权状态', dataIndex: 'status', width: 96, render: v => <Tag color={v === '生效中' ? 'green' : 'orange'}>{v}</Tag> },
                { title: '到期日', dataIndex: 'expire', width: 110 },
              ]}
            />
          </Card>
        </Col>

        <Col span={9}>
          <Card size="small" className="sys-card" title={<span><SafetyCertificateOutlined /> 安全管控策略</span>}>
            <ul className="sys-policy">
              {(data.policies || []).map(p => (
                <li key={p.name}>
                  <CheckCircleOutlined />
                  <div>
                    <strong>{p.name}<Tag color="green" style={{ marginLeft: 8 }}>{p.status}</Tag></strong>
                    <p>{p.detail}</p>
                  </div>
                </li>
              ))}
            </ul>
          </Card>

          <Card size="small" className="sys-card" title={<span><CloudServerOutlined /> 最近审计事件</span>} style={{ marginTop: 12 }}>
            <Timeline
              items={(data.auditRecent || []).map(a => ({
                color: a.result === '失败' ? 'red' : 'green',
                children: (
                  <div className="sys-audit">
                    <strong>{a.action}</strong>
                    <span>{a.user_name} · {a.created_at}</span>
                    <em>{a.resource}</em>
                  </div>
                ),
              }))}
            />
          </Card>
        </Col>
      </Row>
    </div>
  )
}
