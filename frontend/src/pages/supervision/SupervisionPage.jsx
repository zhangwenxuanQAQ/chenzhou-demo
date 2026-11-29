import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Card, Row, Col, Statistic, Select, InputNumber, Input, Button, Space,
  Table, Tag, Tabs, Drawer, Modal, Form, message,
} from 'antd'
import { SearchOutlined, RadarChartOutlined, ThunderboltOutlined } from '@ant-design/icons'
import { apiClient } from '../../services/api'
import GovShell from '../demo/GovShell'
import './supervision.css'

const RISK_COLORS = { high: 'red', medium: 'orange', low: 'green' }
const RISK_TEXTS = { high: '高风险', medium: '中风险', low: '低风险' }

function SupervisionContent() {
  const [filters, setFilters] = useState({})
  const [subjects, setSubjects] = useState([])
  const [rules, setRules] = useState([])
  const [tasks, setTasks] = useState([])
  const [stats, setStats] = useState({})
  const [selected, setSelected] = useState([])
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(false)
  const [findingTask, setFindingTask] = useState(null)
  const [form] = Form.useForm()

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [s, r, t, st] = await Promise.all([
        apiClient.listSupervisionSubjects(filters),
        apiClient.listSupervisionRules(),
        apiClient.listSupervisionTasks(),
        apiClient.supervisionStats(),
      ])
      setSubjects(s.data || [])
      setRules(r.data || [])
      setTasks(t.data || [])
      setStats(st.data || {})
    } catch (e) {
      message.error(e?.response?.data?.detail || '监管数据加载失败')
    } finally {
      setLoading(false)
    }
  }, [filters])

  useEffect(() => { load() }, [load])

  const generate = async () => {
    if (!selected.length) { message.warning('请先勾选监管对象'); return }
    try {
      const res = await apiClient.generateSupervisionTasks({ subject_ids: selected })
      message.success(`已生成 ${res.data.created.length} 个核查任务`)
      setSelected([])
      load()
    } catch (e) { message.error('任务生成失败') }
  }

  const saveFinding = async () => {
    const values = await form.validateFields()
    try {
      await apiClient.saveSupervisionFinding(findingTask.id, {
        conclusion: values.conclusion,
        description: values.description,
        evidence: (values.evidence || '').split(/[，,；;]/).map(x => x.trim()).filter(Boolean),
        rectification: { requirement: values.requirement || '', due_date: values.due_date || '' },
      })
      message.success('核查结论已录入，异常项已自动生成整改任务')
      setFindingTask(null)
      form.resetFields()
      load()
    } catch (e) { message.error('录入失败') }
  }

  const subjectColumns = useMemo(() => [
    { title: '监管对象', dataIndex: 'name', render: (v, r) => <a onClick={() => setDetail(r)}>{v}</a> },
    { title: '信用代码', dataIndex: 'credit_code' },
    { title: '信用等级', dataIndex: 'credit_level', render: v => <Tag color={v === 'A' ? 'green' : v === 'D' ? 'red' : 'gold'}>{v}</Tag> },
    { title: '行业', dataIndex: 'industry' },
    { title: '辖区', dataIndex: 'region' },
    { title: '异常率', dataIndex: 'anomaly_rate', render: v => `${v}%` },
    { title: '风险等级', dataIndex: 'risk_level', render: v => <Tag color={RISK_COLORS[v]}>{RISK_TEXTS[v]}</Tag> },
    { title: '状态', dataIndex: 'status' },
  ], [])

  const taskColumns = useMemo(() => [
    { title: '对象', dataIndex: 'subject_name' },
    { title: '任务类型', dataIndex: 'task_type' },
    { title: '优先级', dataIndex: 'priority', render: v => <Tag color={v === 'high' ? 'red' : 'blue'}>{v === 'high' ? '优先' : '常规'}</Tag> },
    { title: '承办人', dataIndex: 'assignee' },
    { title: '状态', dataIndex: 'status' },
    {
      title: '核查结论', dataIndex: 'conclusion',
      render: (_, r) => {
        const conclusion = r.result?.conclusion
        if (!conclusion) return <span style={{ color: '#999' }}>待录入</span>
        const color = conclusion.includes('异常') ? 'red' : (conclusion.includes('整改') ? 'orange' : 'green')
        return <Tag color={color}>{conclusion}</Tag>
      },
    },
    { title: '截止日期', dataIndex: 'due_date' },
    {
      title: '操作', key: 'op', render: (_, r) => (
        <Space>
          <a onClick={() => {
            form.setFieldsValue({ conclusion: '异常属实', description: '', evidence: '', requirement: '', due_date: r.due_date })
            setFindingTask(r)
          }}>录入结果</a>
          {r.status === '待派发' && <a onClick={async () => {
            await apiClient.updateSupervisionTask(r.id, { status: '已派发', assignee: r.assignee || '李示例' })
            load()
          }}>派发</a>}
        </Space>
      ),
    },
  ], [form, load])

  const riskItems = stats.by_risk || []
  const taskItems = stats.by_task || []

  return (
    <div className="supervision-page">
      <Card title="分级分类监管" extra={<Tag color="gold">演示数据</Tag>}>
        <Row gutter={12} className="supervision-stats">
          <Col span={6}><Card size="small"><Statistic title="监管对象" value={subjects.length} suffix="户" /></Card></Col>
          <Col span={6}><Card size="small"><Statistic title="高风险" value={riskItems.find(x => x.risk_level === 'high')?.c || 0} suffix="户" /></Card></Col>
          <Col span={6}><Card size="small"><Statistic title="核查任务" value={tasks.length} suffix="条" /></Card></Col>
          <Col span={6}><Card size="small"><Statistic title="已完成" value={taskItems.find(x => x.status === '已完成')?.c || 0} suffix="条" /></Card></Col>
        </Row>

        <Space wrap className="supervision-filters">
          <Select allowClear placeholder="信用等级" style={{ width: 120 }} onChange={v => setFilters(f => ({ ...f, credit_level: v }))}
            options={['A', 'B', 'C', 'D'].map(v => ({ label: v, value: v }))} />
          <Select allowClear placeholder="风险等级" style={{ width: 130 }} onChange={v => setFilters(f => ({ ...f, risk_level: v }))}
            options={Object.keys(RISK_TEXTS).map(v => ({ label: RISK_TEXTS[v], value: v }))} />
          <Select allowClear placeholder="行业" style={{ width: 140 }} onChange={v => setFilters(f => ({ ...f, industry: v }))}
            options={[...new Set(subjects.map(s => s.industry))].map(v => ({ label: v, value: v }))} />
          <Select allowClear placeholder="辖区" style={{ width: 130 }} onChange={v => setFilters(f => ({ ...f, region: v }))}
            options={[...new Set(subjects.map(s => s.region))].map(v => ({ label: v, value: v }))} />
          <InputNumber placeholder="异常率≥" min={0} max={100} onChange={v => setFilters(f => ({ ...f, anomaly_min: v }))} />
          <Input prefix={<SearchOutlined />} placeholder="名称/信用代码" style={{ width: 180 }}
            onChange={e => setFilters(f => ({ ...f, keyword: e.target.value }))} />
          <Button type="primary" icon={<SearchOutlined />} onClick={load}>查询</Button>
          <Button icon={<ThunderboltOutlined />} onClick={generate} disabled={!selected.length}>生成核查任务</Button>
        </Space>

        <Table rowKey="id" columns={subjectColumns} dataSource={subjects} loading={loading}
          size="small" pagination={{ pageSize: 8 }}
          rowSelection={{ selectedRowKeys: selected, onChange: setSelected }} />

        <div className="supervision-section-title">规则清单与任务看板</div>
        <Tabs items={[
          {
            key: 'rules', label: '分级规则', children: (
              <Table rowKey="id" size="small" pagination={false} dataSource={rules}
                columns={[
                  { title: '规则名称', dataIndex: 'name' },
                  { title: '类别', dataIndex: 'category' },
                  { title: '权重', dataIndex: 'weight' },
                  { title: '版本', dataIndex: 'version' },
                  { title: '条件', dataIndex: 'condition', render: v => <code>{JSON.stringify(v)}</code> },
                ]} />
            ),
          },
          {
            key: 'tasks', label: '核查任务', children: (
              <Table rowKey="id" size="small" pagination={{ pageSize: 8 }} dataSource={tasks} columns={taskColumns} />
            ),
          },
        ]} />
      </Card>

      <Drawer title="风险溯源" open={!!detail} onClose={() => setDetail(null)} width={480}>
        {detail && (
          <div className="risk-drawer">
            <h3>{detail.name}</h3>
            <p><b>信用代码：</b>{detail.credit_code}</p>
            <p><b>信用等级：</b>{detail.credit_level}　<b>异常率：</b>{detail.anomaly_rate}%</p>
            <p><b>数据来源：</b>{detail.source_label}</p>
            <p><b>触发标签：</b></p>
            <Space wrap>{(detail.tags || []).map(t => <Tag key={t} color="orange">{t}</Tag>)}</Space>
            <p><b>适用规则：</b></p>
            {rules.slice(0, 4).map(r => <div key={r.id} className="risk-rule">{r.name}（权重 {r.weight}，{r.version}）</div>)}
          </div>
        )}
      </Drawer>

      <Modal title="录入核查结果" open={!!findingTask} onCancel={() => setFindingTask(null)} onOk={saveFinding} okText="提交">
        <Form form={form} layout="vertical">
          <Form.Item name="conclusion" label="核查结论" rules={[{ required: true }]}>
            <Select options={['正常', '异常属实', '部分属实', '不属实', '已整改完成', '未整改'].map(v => ({ label: v, value: v }))} />
          </Form.Item>
          <Form.Item name="description" label="情况说明"><Input.TextArea rows={3} /></Form.Item>
          <Form.Item name="evidence" label="佐证材料（逗号分隔，演示以文字代替上传）"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item name="requirement" label="整改要求"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item name="due_date" label="整改时限"><Input placeholder="YYYY-MM-DD" /></Form.Item>
        </Form>
      </Modal>
    </div>
  )
}

export default function SupervisionPage({ standalone = false }) {
  if (!standalone) return <SupervisionContent />
  return <GovShell subtitle="场景三 · 分级分类监管"><SupervisionContent /></GovShell>
}
