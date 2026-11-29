import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Alert, Badge, Button, Card, Col, Empty, Form, Input,
  Modal, Progress, Row, Select, Space, Statistic, Table, Tabs, Tag, Tooltip, message,
} from 'antd'
import {
  ApartmentOutlined, AuditOutlined, CheckCircleOutlined, FileSearchOutlined,
  SafetyCertificateOutlined, SearchOutlined, ThunderboltOutlined, WarningOutlined,
} from '@ant-design/icons'
import { apiClient } from '../../services/api'
import GovShell from '../demo/GovShell'
import SubjectDrawer from './SubjectDrawer'
import StatisticsBoard from './StatisticsBoard'
import './supervision.css'

const RISK_COLORS = { high: 'red', medium: 'orange', low: 'green' }
const RISK_TEXTS = { high: '高风险', medium: '中风险', low: '低风险' }
const GRADE_COLOR = { A: 'green', B: 'blue', C: 'gold', D: 'red' }
const GRADE_CATEGORY = { A: '无事不扰', B: '常规监管', C: '重点监管', D: '严格监管' }
const TASK_STATUS_COLOR = {
  待派发: 'gold', 已派发: 'blue', 待核查: 'cyan', 核查中: 'geekblue',
  已完成: 'green', 逾期未完成: 'red', 整改中: 'orange',
}
const CONCLUSION_OPTIONS = ['正常', '异常属实', '部分属实', '不属实', '已整改完成', '未整改']

function GradeTag({ grade, showCategory = false }) {
  if (!grade) return <span className="sp-muted">—</span>
  return (
    <Tag color={GRADE_COLOR[grade]}>
      {grade} 类{showCategory ? ` · ${GRADE_CATEGORY[grade]}` : ''}
    </Tag>
  )
}

function SupervisionContent() {
  const [filters, setFilters] = useState({})
  const [subjects, setSubjects] = useState([])
  const [rules, setRules] = useState([])
  const [tasks, setTasks] = useState([])
  const [board, setBoard] = useState({})
  const [model, setModel] = useState(null)
  const [loading, setLoading] = useState(false)

  const [activeTab, setActiveTab] = useState('list')
  const [selectedSubjects, setSelectedSubjects] = useState([])
  const [selectedTasks, setSelectedTasks] = useState([])
  const [detailSubject, setDetailSubject] = useState(null)
  const [findingTask, setFindingTask] = useState(null)
  const [batch, setBatch] = useState({ status: undefined, assignee: '', priority: undefined })
  const [form] = Form.useForm()

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [s, r, t, st, md] = await Promise.all([
        apiClient.listSupervisionSubjects(filters),
        apiClient.listSupervisionRules(),
        apiClient.listSupervisionTasks(),
        apiClient.supervisionStatistics(),
        apiClient.supervisionModel(),
      ])
      setSubjects(s.data || [])
      setRules(r.data || [])
      setTasks(t.data || [])
      setBoard(st.data || {})
      setModel(md.data || null)
    } catch (e) {
      message.error(e?.response?.data?.detail || '监管数据加载失败')
    } finally {
      setLoading(false)
    }
  }, [filters])

  useEffect(() => { load() }, [load])

  const generate = async () => {
    if (!selectedSubjects.length) { message.warning('请先勾选监管对象'); return }
    try {
      const res = await apiClient.generateSupervisionTasks({ subject_ids: selectedSubjects })
      message.success(`已按风险模型自动生成 ${res.data.created.length} 个核查任务，任务优先级已按评分排序`)
      setSelectedSubjects([])
      setActiveTab('tasks')
      load()
    } catch (e) { message.error('任务生成失败') }
  }

  const applyBatch = async () => {
    if (!selectedTasks.length) { message.warning('请先勾选核查任务'); return }
    if (!batch.status && !batch.assignee && !batch.priority) {
      message.warning('请至少选择批量调整项')
      return
    }
    try {
      const res = await apiClient.batchSupervisionTasks({
        task_ids: selectedTasks,
        status: batch.status,
        assignee: batch.assignee || undefined,
        priority: batch.priority,
      })
      message.success(`已批量更新 ${res.data.updated} 条任务`)
      setSelectedTasks([])
      load()
    } catch (e) { message.error('批量操作失败') }
  }

  const quickDispatch = async (task) => {
    try {
      await apiClient.updateSupervisionTask(task.id, { status: '已派发', assignee: task.assignee || '李示例' })
      message.success('任务已派发至承办人')
      load()
    } catch (e) { message.error('派发失败') }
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
      message.success('核查结论已录入；异常项已自动生成整改任务并同步企业端台账')
      setFindingTask(null)
      form.resetFields()
      load()
    } catch (e) { message.error('录入失败') }
  }

  const gradeCount = useMemo(() => {
    const acc = { A: 0, B: 0, C: 0, D: 0 }
    subjects.forEach(s => { if (acc[s.grade] !== undefined) acc[s.grade] += 1 })
    return acc
  }, [subjects])

  const riskCount = useMemo(() => {
    const acc = { high: 0, medium: 0, low: 0 }
    subjects.forEach(s => { if (acc[s.risk_level] !== undefined) acc[s.risk_level] += 1 })
    return acc
  }, [subjects])

  const subjectColumns = useMemo(() => [
    {
      title: '监管对象', dataIndex: 'name', width: 220, fixed: 'left',
      render: (v, r) => <a onClick={() => setDetailSubject(r)}>{v}</a>,
    },
    { title: '统一社会信用代码', dataIndex: 'credit_code', width: 176 },
    { title: '行业', dataIndex: 'industry', width: 92 },
    { title: '辖区', dataIndex: 'region', width: 92 },
    {
      title: '信用等级', dataIndex: 'credit_level', width: 88,
      render: v => <Tag color={v === 'A' ? 'green' : v === 'D' ? 'red' : 'gold'}>{v} 级</Tag>,
    },
    {
      title: '异常率', dataIndex: 'anomaly_rate', width: 96,
      sorter: (a, b) => a.anomaly_rate - b.anomaly_rate,
      render: v => <span className={v >= 20 ? 'sp-danger' : ''}>{v}%</span>,
    },
    {
      title: '命中规则', dataIndex: 'rule_hits', width: 92,
      render: v => (v ? <Badge count={v} size="small" color="#f2a33c" /> : <span className="sp-muted">0</span>),
    },
    {
      title: '综合得分', dataIndex: 'total_score', width: 148,
      sorter: (a, b) => a.total_score - b.total_score,
      defaultSortOrder: 'descend',
      render: v => (
        <Progress percent={v} size="small" strokeColor={v >= 85 ? '#13b5a6' : v >= 70 ? '#2f7cf6' : v >= 55 ? '#f2a33c' : '#ef5f5f'}
          format={p => <span className="sp-score">{p}</span>} />
      ),
    },
    {
      title: '监管分级', dataIndex: 'grade', width: 120,
      filters: ['A', 'B', 'C', 'D'].map(g => ({ text: `${g} 类`, value: g })),
      onFilter: (v, r) => r.grade === v,
      render: v => <GradeTag grade={v} showCategory />,
    },
    {
      title: '风险等级', dataIndex: 'risk_level', width: 96,
      render: v => <Tag color={RISK_COLORS[v]}>{RISK_TEXTS[v]}</Tag>,
    },
    { title: '最近核查', dataIndex: 'last_check_at', width: 116, render: v => v || <span className="sp-muted">未开展</span> },
    { title: '状态', dataIndex: 'status', width: 92 },
    {
      title: '操作', key: 'op', width: 116, fixed: 'right',
      render: (_, r) => <a onClick={() => setDetailSubject(r)}><FileSearchOutlined /> 画像溯源</a>,
    },
  ], [])

  const taskColumns = useMemo(() => [
    { title: '监管对象', dataIndex: 'subject_name', width: 220 },
    {
      title: '任务类型', dataIndex: 'task_type', width: 128,
      render: v => <Tag color={v === '整改任务' ? 'orange' : 'blue'}>{v}</Tag>,
    },
    {
      title: '优先级', dataIndex: 'priority', width: 88,
      render: v => <Tag color={v === 'high' ? 'red' : 'default'}>{v === 'high' ? '优先' : '常规'}</Tag>,
    },
    { title: '承办人', dataIndex: 'assignee', width: 96, render: v => v || <span className="sp-muted">未指派</span> },
    {
      title: '状态', dataIndex: 'status', width: 110,
      render: v => <Tag color={TASK_STATUS_COLOR[v] || 'default'}>{v}</Tag>,
    },
    {
      title: '核查结论', dataIndex: 'conclusion', width: 110,
      render: (_, r) => {
        const conclusion = r.result?.conclusion
        if (!conclusion) return <span className="sp-muted">待录入</span>
        const color = conclusion.includes('异常') ? 'red' : (conclusion.includes('整改') ? 'orange' : 'green')
        return <Tag color={color}>{conclusion}</Tag>
      },
    },
    {
      title: '原因 / 派发依据', dataIndex: 'reason', ellipsis: true,
      render: v => <Tooltip title={v}><span>{v || '—'}</span></Tooltip>,
    },
    { title: '截止日期', dataIndex: 'due_date', width: 110 },
    {
      title: '操作', key: 'op', width: 140, fixed: 'right',
      render: (_, r) => (
        <Space size={8}>
          <a onClick={() => {
            form.setFieldsValue({ conclusion: '异常属实', description: '', evidence: '', requirement: '', due_date: r.due_date })
            setFindingTask(r)
          }}>录入结果</a>
          {r.status === '待派发' && <a onClick={() => quickDispatch(r)}>派发</a>}
        </Space>
      ),
    },
  ], [form]) // eslint-disable-line react-hooks/exhaustive-deps

  const listTab = (
    <>
      <div className="sp-toolbar">
        <Space wrap>
          <Select allowClear placeholder="信用等级" style={{ width: 112 }} onChange={v => setFilters(f => ({ ...f, credit_level: v }))}
            options={['A', 'B', 'C', 'D'].map(v => ({ label: `${v} 级`, value: v }))} />
          <Select allowClear placeholder="风险等级" style={{ width: 120 }} onChange={v => setFilters(f => ({ ...f, risk_level: v }))}
            options={Object.keys(RISK_TEXTS).map(v => ({ label: RISK_TEXTS[v], value: v }))} />
          <Select allowClear placeholder="行业" style={{ width: 130 }} onChange={v => setFilters(f => ({ ...f, industry: v }))}
            options={[...new Set(subjects.map(s => s.industry))].map(v => ({ label: v, value: v }))} />
          <Select allowClear placeholder="辖区" style={{ width: 120 }} onChange={v => setFilters(f => ({ ...f, region: v }))}
            options={[...new Set(subjects.map(s => s.region))].map(v => ({ label: v, value: v }))} />
          <Select allowClear placeholder="异常率≥" style={{ width: 120 }} onChange={v => setFilters(f => ({ ...f, anomaly_min: v }))}
            options={[5, 10, 20, 30].map(v => ({ label: `${v}% 以上`, value: v }))} />
          <Input prefix={<SearchOutlined />} allowClear placeholder="名称 / 信用代码" style={{ width: 200 }}
            onChange={e => setFilters(f => ({ ...f, keyword: e.target.value }))} />
          <Button type="primary" icon={<SearchOutlined />} onClick={load}>查询</Button>
          <Button icon={<ThunderboltOutlined />} onClick={generate} disabled={!selectedSubjects.length}>
            生成核查任务{selectedSubjects.length ? `（${selectedSubjects.length}）` : ''}
          </Button>
        </Space>
        <span className="sp-toolbar-note">
          评分模型：信用状况 40% + 数据质量 35% + 行业风险 25% · {model?.version || 'v2026.11'}
        </span>
      </div>

      <Table
        rowKey="id"
        className="sp-table"
        columns={subjectColumns}
        dataSource={subjects}
        loading={loading}
        size="small"
        scroll={{ x: 1480 }}
        pagination={{ pageSize: 10, showSizeChanger: true, showTotal: t => `共 ${t} 户监管对象` }}
        rowSelection={{ selectedRowKeys: selectedSubjects, onChange: setSelectedSubjects }}
        expandable={{
          expandedRowRender: r => (
            <div className="sp-expand">
              <span><b>风险标签：</b>{(r.tags || []).map(t => <Tag key={t} color="orange">{t}</Tag>)}</span>
              <span><b>风险类型：</b>{(r.risk_types || []).map(t => <Tag key={t} color="volcano">{t}</Tag>)}</span>
              <span><b>数据来源：</b>{r.source_label || '演示数据'}</span>
              <span><b>检查次数：</b>{r.check_count || 0} 次</span>
              <span><b>联络人：</b>{r.owner_name || '—'} {r.phone || ''}</span>
            </div>
          ),
        }}
        onRow={r => ({ onDoubleClick: () => setDetailSubject(r) })}
      />
    </>
  )

  const taskTab = (
    <>
      <div className={`sp-batchbar ${selectedTasks.length ? 'active' : ''}`}>
        <span className="sp-batch-count">已选 <b>{selectedTasks.length}</b> 条任务</span>
        <Select allowClear placeholder="批量调整状态" style={{ width: 150 }} value={batch.status}
          onChange={v => setBatch(b => ({ ...b, status: v }))}
          options={['待派发', '已派发', '核查中', '已完成', '逾期未完成'].map(v => ({ label: v, value: v }))} />
        <Select allowClear placeholder="批量调整优先级" style={{ width: 150 }} value={batch.priority}
          onChange={v => setBatch(b => ({ ...b, priority: v }))}
          options={[{ label: '优先处置', value: 'high' }, { label: '常规处置', value: 'normal' }]} />
        <Input placeholder="批量指派承办人" style={{ width: 160 }} value={batch.assignee}
          onChange={e => setBatch(b => ({ ...b, assignee: e.target.value }))} />
        <Button type="primary" onClick={applyBatch} disabled={!selectedTasks.length}>批量应用</Button>
        <Button onClick={() => { setSelectedTasks([]); setBatch({ status: undefined, assignee: '', priority: undefined }) }}>
          重置
        </Button>
        <span className="sp-batch-tip">支持按辖区 / 行业 / 风险等级批量派发、改期、退回重派</span>
      </div>
      <Table
        rowKey="id"
        className="sp-table"
        size="small"
        dataSource={tasks}
        columns={taskColumns}
        loading={loading}
        scroll={{ x: 1350 }}
        pagination={{ pageSize: 10, showTotal: t => `共 ${t} 条核查任务` }}
        rowSelection={{ selectedRowKeys: selectedTasks, onChange: setSelectedTasks }}
      />
    </>
  )

  const rulesTab = (
    <>
      <Alert
        type="info"
        showIcon
        icon={<SafetyCertificateOutlined />}
        message="规则库与评分模型解耦：规则负责「命中什么风险」，模型负责「算多少分、定什么级」"
        description="规则命中结果计入主体画像的风险标签与监管建议；评分结果决定检查频次与监管类别。规则版本变更留痕，可回溯历史口径。"
        style={{ marginBottom: 12 }}
      />
      <Table
        rowKey="id"
        size="small"
        pagination={false}
        dataSource={rules}
        columns={[
          { title: '规则名称', dataIndex: 'name', width: 220 },
          { title: '类别', dataIndex: 'category', width: 120, render: v => <Tag color="blue">{v}</Tag> },
          { title: '权重', dataIndex: 'weight', width: 90, render: v => <b>{v}</b> },
          { title: '版本', dataIndex: 'version', width: 100 },
          {
            title: '触发条件', dataIndex: 'condition',
            render: v => <code className="sp-code">{v?.field} {v?.op} {String(v?.value)}</code>,
          },
        ]}
      />
    </>
  )

  const modelTab = model && (
    <div className="sp-model">
      <Row gutter={12}>
        {(model.dims || []).map((d, i) => (
          <Col span={8} key={d.key}>
            <Card size="small" className="sp-model-card">
              <div className="sp-model-head">
                <span className={`sp-model-icon tone-${i}`}>
                  {i === 0 ? <SafetyCertificateOutlined /> : i === 1 ? <AuditOutlined /> : <ApartmentOutlined />}
                </span>
                <div>
                  <h4>{d.name}</h4>
                  <p>{d.source}</p>
                </div>
                <em>{d.weight}%</em>
              </div>
              <Progress percent={d.weight} showInfo={false} strokeColor={['#2f7cf6', '#13b5a6', '#f2a33c'][i]} />
              <p className="sp-model-desc">{d.desc}</p>
            </Card>
          </Col>
        ))}
      </Row>

      <Card size="small" title="分级阈值与监管策略" className="sp-model-grades">
        <Table
          rowKey="grade"
          size="small"
          pagination={false}
          dataSource={model.grades || []}
          columns={[
            { title: '监管分级', dataIndex: 'grade', width: 110, render: (v, r) => <Tag color={r.color}>{v} 类</Tag> },
            { title: '综合得分区间', dataIndex: 'range', width: 130 },
            { title: '监管类别', dataIndex: 'category', width: 120 },
            { title: '检查频次与方式', dataIndex: 'plan' },
          ]}
        />
      </Card>

      <Row gutter={12} className="sp-model-flow">
        {[
          ['① 数据归集', '年报数据 + 跨部门比对 + 信用评价 + 历史核查'],
          ['② 规则命中', `${model.ruleCount || 0} 条风险规则，命中即打标并计入画像`],
          ['③ 三维评分', '加权计算综合得分，输出 A/B/C/D 监管分级'],
          ['④ 差异监管', 'A 无事不扰 · B 常规抽查 · C 重点核查 · D 严格监管'],
          ['⑤ 闭环反馈', '核查结论回写评分，异常自动生成整改任务'],
        ].map(([t, d]) => (
          <Col span={5} key={t} className="sp-flow-step">
            <strong>{t}</strong>
            <p>{d}</p>
          </Col>
        ))}
      </Row>
    </div>
  )

  return (
    <div className="supervision-page">
      <Card
        className="sp-hero"
        title={<span><SafetyCertificateOutlined /> 分级分类监管</span>}
        extra={<Space><Tag color="blue">模型 {model?.version || 'v2026.11'}</Tag><Tag color="gold">演示数据</Tag></Space>}
      >
        <Row gutter={12} className="sp-kpis">
          <Col span={4}><Card size="small"><Statistic title="监管对象" value={subjects.length} suffix="户" /></Card></Col>
          <Col span={4}><Card size="small"><Statistic title="A 类 · 无事不扰" value={gradeCount.A} suffix="户" valueStyle={{ color: '#13b5a6' }} /></Card></Col>
          <Col span={4}><Card size="small"><Statistic title="C/D 类 · 重点严管" value={gradeCount.C + gradeCount.D} suffix="户" valueStyle={{ color: '#ef5f5f' }} /></Card></Col>
          <Col span={4}><Card size="small"><Statistic title="高风险主体" value={riskCount.high} suffix="户" valueStyle={{ color: '#f2a33c' }} /></Card></Col>
          <Col span={4}><Card size="small"><Statistic title="核查任务" value={board.total_tasks || 0} suffix="条" /></Card></Col>
          <Col span={4}>
            <Card size="small">
              <Statistic title="任务完成率" value={board.done_rate || 0} suffix="%" prefix={<CheckCircleOutlined />} />
            </Card>
          </Col>
        </Row>

        <div className="sp-grade-strip">
          {[
            ['A', '无事不扰', '3 年覆盖一次', '#13b5a6'],
            ['B', '常规监管', '每年 1 次双随机', '#2f7cf6'],
            ['C', '重点监管', '每半年 1 次专项', '#f2a33c'],
            ['D', '严格监管', '每季度全覆盖 + 整改跟踪', '#ef5f5f'],
          ].map(([g, cat, plan, color]) => (
            <div key={g} className="sp-grade-cell" style={{ borderColor: color }}>
              <span className="sp-grade-badge" style={{ background: color }}>{g}</span>
              <div>
                <strong>{cat}</strong>
                <em>{plan}</em>
              </div>
              <b>{gradeCount[g]}</b>
            </div>
          ))}
        </div>

        {board.backlog?.length > 0 && (
          <Alert
            type="warning"
            showIcon
            icon={<WarningOutlined />}
            style={{ marginTop: 12 }}
            message={`待办 / 逾期提醒：${board.backlog.length} 条任务需处置，最早截止 ${board.backlog[0]?.due_date || '—'}`}
            description={`涉及 ${board.backlog.slice(0, 3).map(t => t.subject_name).filter(Boolean).join('、')} 等主体，建议优先派发高风险与超期未整改任务。`}
            action={<Button size="small" onClick={() => setActiveTab('tasks')}>去处置</Button>}
          />
        )}

        <Tabs
          activeKey={activeTab}
          onChange={setActiveTab}
          className="sp-tabs"
          items={[
            { key: 'list', label: <span><FileSearchOutlined /> 监管对象清单</span>, children: listTab },
            { key: 'board', label: <span><AuditOutlined /> 统计看板</span>, children: <StatisticsBoard stats={board} /> },
            { key: 'tasks', label: <span><ThunderboltOutlined /> 核查任务（{tasks.length}）</span>, children: taskTab },
            { key: 'rules', label: <span><SafetyCertificateOutlined /> 分级规则库</span>, children: rulesTab },
            { key: 'model', label: <span><ApartmentOutlined /> 模型说明</span>, children: modelTab || <Empty description="模型信息加载中" /> },
          ]}
        />
      </Card>

      <SubjectDrawer subject={detailSubject} open={!!detailSubject} onClose={() => setDetailSubject(null)} />

      <Modal
        title={`录入核查结果 · ${findingTask?.subject_name || ''}`}
        open={!!findingTask}
        onCancel={() => setFindingTask(null)}
        onOk={saveFinding}
        okText="提交并生成整改任务"
        width={560}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="conclusion" label="核查结论" rules={[{ required: true }]}>
            <Select options={CONCLUSION_OPTIONS.map(v => ({ label: v, value: v }))} />
          </Form.Item>
          <Form.Item name="description" label="情况说明 / 问题明细">
            <Input.TextArea rows={3} placeholder="记录核查发现的问题、违规情形与处理依据" />
          </Form.Item>
          <Form.Item name="evidence" label="佐证材料（逗号分隔；演示以文字代替上传，实际支持图片/PDF/Word/zip 并加水印）">
            <Input.TextArea rows={2} placeholder="现场照片、企业证明材料、执法文书…" />
          </Form.Item>
          <Form.Item name="requirement" label="整改要求">
            <Input.TextArea rows={2} placeholder="结论为异常时自动生成整改任务单并同步企业端" />
          </Form.Item>
          <Form.Item name="due_date" label="整改时限">
            <Input placeholder="YYYY-MM-DD" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}

export default function SupervisionPage({ standalone = false, rail = 'enterprise' }) {
  if (!standalone) return <SupervisionContent />
  return (
    <GovShell rail={rail} subtitle="场景三 · 分级分类监管 · 监管端">
      <SupervisionContent />
    </GovShell>
  )
}
