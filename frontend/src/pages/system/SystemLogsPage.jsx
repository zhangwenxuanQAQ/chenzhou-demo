import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { Card, Col, Input, Row, Select, Space, Statistic, Table, Tag, Button, message } from 'antd'
import {
  AuditOutlined, ClockCircleOutlined, ExportOutlined, FileProtectOutlined,
  SearchOutlined, WarningOutlined,
} from '@ant-design/icons'
import { apiClient } from '../../services/api'
import { DonutChart } from '../../components/charts'
import './system.css'

const TYPE_COLOR = { 登录日志: 'blue', 操作日志: 'geekblue', 审计日志: 'gold' }
const RESULT_COLOR = { 成功: 'green', 失败: 'red' }

export default function SystemLogsPage() {
  const [filters, setFilters] = useState({})
  const [data, setData] = useState({ list: [], summary: {}, options: {} })
  const [loading, setLoading] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiClient.systemLogs(filters)
      setData(res.data || { list: [], summary: {}, options: {} })
    } catch (e) {
      message.error('日志加载失败')
    } finally {
      setLoading(false)
    }
  }, [filters])

  useEffect(() => { load() }, [load])

  const summary = data.summary || {}
  const typeData = useMemo(
    () => (summary.types || []).map(d => ({ name: d.name, value: d.c })),
    [summary],
  )

  return (
    <div className="sys-page">
      <Row gutter={12} className="sys-kpis">
        <Col span={6}><Card size="small"><Statistic title="日志总量" value={summary.total || 0} suffix="条" prefix={<AuditOutlined />} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="今日新增" value={summary.today || 0} suffix="条" prefix={<ClockCircleOutlined />} valueStyle={{ color: '#2f7cf6' }} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="失败 / 异常" value={summary.failed || 0} suffix="条" prefix={<WarningOutlined />} valueStyle={{ color: '#d4380d' }} /></Card></Col>
        <Col span={6}><Card size="small"><Statistic title="留存策略" value={180} suffix="天" prefix={<FileProtectOutlined />} /></Card></Col>
      </Row>

      <Card size="small" className="sys-card" title="日志采集与审计" extra={<Tag color="blue">登录 / 操作 / 审计三类全覆盖</Tag>}>
        <div className="sys-toolbar">
          <Space wrap>
            <Select allowClear placeholder="日志类型" style={{ width: 130 }} onChange={v => setFilters(f => ({ ...f, log_type: v }))}
              options={(data.options?.types || []).map(v => ({ label: v, value: v }))} />
            <Select allowClear placeholder="业务模块" style={{ width: 150 }} onChange={v => setFilters(f => ({ ...f, module: v }))}
              options={(data.options?.modules || []).map(v => ({ label: v, value: v }))} />
            <Select allowClear placeholder="执行结果" style={{ width: 110 }} onChange={v => setFilters(f => ({ ...f, result: v }))}
              options={(data.options?.results || []).map(v => ({ label: v, value: v }))} />
            <Input prefix={<SearchOutlined />} allowClear placeholder="操作人 / 操作内容 / 资源" style={{ width: 240 }}
              onChange={e => setFilters(f => ({ ...f, keyword: e.target.value }))} />
            <Button type="primary" onClick={load}>查询</Button>
            <Button icon={<ExportOutlined />} onClick={() => message.success('已按当前筛选条件生成审计导出文件（演示）')}>导出审计报告</Button>
          </Space>
          <span className="sys-toolbar-note">所有导出操作带水印与操作人，支持按人 / 按资源回溯</span>
        </div>

        <Row gutter={16}>
          <Col span={6}>
            <div className="sys-side">
              <h4>日志类型分布</h4>
              <DonutChart data={typeData} size={150} thickness={18} centerLabel="总计" centerValue={summary.total || 0} />
              <h4>高频业务模块</h4>
              <ul className="sys-modlist">
                {(summary.modules || []).slice(0, 6).map(m => (
                  <li key={m.name}>
                    <span>{m.name}</span>
                    <b>{m.c}</b>
                  </li>
                ))}
              </ul>
            </div>
          </Col>
          <Col span={18}>
            <Table
              rowKey="id"
              size="small"
              loading={loading}
              dataSource={data.list || []}
              pagination={{ pageSize: 10, showTotal: t => `共 ${t} 条` }}
              columns={[
                { title: '时间', dataIndex: 'created_at', width: 156 },
                { title: '操作人', dataIndex: 'user_name', width: 100 },
                { title: '类型', dataIndex: 'log_type', width: 96, render: v => <Tag color={TYPE_COLOR[v] || 'default'}>{v || '操作日志'}</Tag> },
                { title: '模块', dataIndex: 'module', width: 100 },
                { title: '操作', dataIndex: 'action', width: 130 },
                { title: '资源', dataIndex: 'resource', width: 150, ellipsis: true },
                { title: '来源 IP', dataIndex: 'client_ip', width: 116 },
                { title: '结果', dataIndex: 'result', width: 76, render: v => <Tag color={RESULT_COLOR[v] || 'default'}>{v || '成功'}</Tag> },
                { title: '详情', dataIndex: 'detail', ellipsis: true },
              ]}
            />
          </Col>
        </Row>
      </Card>
    </div>
  )
}
