import React, { useEffect, useMemo, useState } from 'react'
import {
  AlertOutlined, ApartmentOutlined, ApiOutlined, AuditOutlined, BarChartOutlined,
  BellOutlined, CheckCircleOutlined, CloudSyncOutlined, DatabaseOutlined, FileDoneOutlined,
  FilterOutlined, FireOutlined, FormOutlined, FundOutlined, HeatMapOutlined, HistoryOutlined,
  ReloadOutlined, RiseOutlined, SafetyCertificateOutlined, SaveOutlined, ShareAltOutlined, ShopOutlined,
  SolutionOutlined, StarOutlined, TeamOutlined, WarningOutlined,
} from '@ant-design/icons'
import { Button, Empty, Radio, Select, Spin, Tag, Tooltip, message } from 'antd'
import apiClient from '../../services/api'
import {
  BarChart, DeltaTag, DonutChart, GaugeRing, Heatmap, LineChart, ProgressBar,
  RadarChart, RankList, Sparkline,
} from '../../components/charts'
import './bigscreen.css'

const VIEWS = [
  { value: 'decision', label: '领导决策视角' },
  { value: 'dept', label: '科室条线视角' },
  { value: 'duty', label: '值班值守视角' },
]

const RISK_COLORS = { 高风险: '#ef5f5f', 中风险: '#f2a33c', 低风险: '#13b5a6' }
const gradeColor = { 'A 级': '#13b5a6', 'B 级': '#2f7cf6', 'C 级': '#f2a33c', 'D 级': '#ef5f5f' }

function Section({ icon, title, sub, extra, lead, children, className = '' }) {
  return (
    <section className={`bsv-card ${lead ? 'lead' : ''} ${className}`}>
      <header className="bsv-card-head">
        <span className="bsv-card-icon">{icon}</span>
        <div className="bsv-card-title">
          <h3>{title}</h3>
          {sub && <p>{sub}</p>}
        </div>
        {extra && <div className="bsv-card-extra">{extra}</div>}
      </header>
      <div className="bsv-card-body">{children}</div>
    </section>
  )
}

function Kpi({ item }) {
  const icons = {
    total: <ShopOutlined />, declared: <FileDoneOutlined />, rate: <RiseOutlined />,
    warning: <WarningOutlined />, handled: <SafetyCertificateOutlined />, check: <AuditOutlined />,
  }
  const colors = {
    blue: '#2f7cf6', green: '#13b5a6', cyan: '#25a6d9',
    orange: '#f2a33c', purple: '#8a5cf6', teal: '#1fb3a3',
  }
  return (
    <div className={`bsv-kpi tone-${item.tone}`}>
      <span className="bsv-kpi-icon" style={{ color: colors[item.tone] }}>{icons[item.key]}</span>
      <div className="bsv-kpi-main">
        <span className="bsv-kpi-label">{item.label}</span>
        <strong className="bsv-kpi-value">
          {typeof item.value === 'number' ? item.value.toLocaleString() : item.value}
          <em>{item.unit}</em>
        </strong>
        <span className="bsv-kpi-delta">
          <DeltaTag value={parseFloat(item.delta)} suffix={item.delta.includes('pp') ? 'pp' : '%'} />
          <span className="bsv-kpi-delta-label">较上期</span>
        </span>
      </div>
      <Sparkline data={item.trend} color={colors[item.tone]} />
    </div>
  )
}

export default function BigscreenPage({ onBack }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [view, setView] = useState('decision')
  const [filters, setFilters] = useState({ period: '2026年度', level: '市级', region: '全部', industry: '全部' })
  const [refreshedAt, setRefreshedAt] = useState('')

  const load = async (next = filters) => {
    setLoading(true)
    try {
      const res = await apiClient.dashboardOverview(next)
      setData(res.data || {})
      setRefreshedAt(new Date().toLocaleTimeString('zh-CN', { hour12: false }))
    } catch (e) {
      message.error('大屏数据加载失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const change = (patch) => {
    const next = { ...filters, ...patch }
    setFilters(next)
    load(next)
  }

  const snapshot = () => {
    const text = `【郴州年报监管大屏快照】${refreshedAt} · ${filters.period} · ${filters.level} · ${filters.region} · 主体 ${data?.base?.total || 0} 户 · 申报率 ${data?.declare?.rate || 0}% · 预警 ${data?.warning?.total || 0} 条 · 核查完成率 ${data?.check?.rate || 0}%`
    if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).catch(() => {})
    message.success('已生成快照并复制口径信息，可粘贴到汇报材料')
  }

  const dims = data?.dimensions
  const showAll = view === 'decision'
  const showDuty = view === 'duty'
  const showDept = view === 'dept'

  const warningTypes = useMemo(
    () => (data?.warning?.byType || []).map((d, i) => ({ ...d, color: ['#ef5f5f', '#f2a33c', '#8a5cf6', '#25a6d9', '#6c8cb5'][i % 5] })),
    [data],
  )
  const creditGrades = useMemo(
    () => (data?.credit?.grades || []).map(d => ({ ...d, color: gradeColor[d.name] || '#6c8cb5' })),
    [data],
  )
  const riskLevels = useMemo(
    () => (data?.credit?.risk || []).map(d => ({ ...d, color: RISK_COLORS[d.name] || '#6c8cb5' })),
    [data],
  )
  const checkStatus = useMemo(
    () => (data?.check?.byStatus || []).map((d, i) => ({ name: d.name, value: d.c, color: ['#f2a33c', '#2f7cf6', '#25a6d9', '#13b5a6', '#ef5f5f'][i % 5] })),
    [data],
  )

  if (loading && !data) {
    return <div className="bsv bsv-loading on-dark"><Spin size="large" /><span>正在汇聚跨部门数据…</span></div>
  }
  if (!data) return <div className="bsv bsv-loading"><Empty description="暂无数据" /></div>

  return (
    <div className={`bsv on-dark view-${view}`}>
      <div className="bsv-bg" aria-hidden />
      <header className="bsv-top">
        <div className="bsv-brand">
          {onBack && <Button type="text" className="bsv-back" onClick={onBack}>← 返回</Button>}
          <div>
            <h1>郴州市经营主体年报监管决策大屏</h1>
            <p>数据同源 · 分级分类 · 风险预警 · 核查闭环 · 报告留档</p>
          </div>
        </div>
        <div className="bsv-filters">
          <span className="bsv-filter-icon"><FilterOutlined /></span>
          <Select value={filters.period} options={(dims?.periods || []).map(v => ({ value: v, label: v }))}
            onChange={v => change({ period: v })} popupMatchSelectWidth={false} />
          <Select value={filters.level} options={(dims?.levels || []).map(v => ({ value: v, label: v }))}
            onChange={v => change({ level: v })} popupMatchSelectWidth={false} />
          <Select value={filters.region} options={(dims?.regions || []).map(v => ({ value: v, label: v }))}
            onChange={v => change({ region: v })} popupMatchSelectWidth={false} showSearch />
          <Select value={filters.industry} options={(dims?.industries || []).map(v => ({ value: v, label: v }))}
            onChange={v => change({ industry: v })} popupMatchSelectWidth={false} showSearch />
          <Radio.Group value={view} onChange={e => setView(e.target.value)} optionType="button" buttonStyle="solid"
            size="small" options={VIEWS} />
          <Tooltip title="保存当前筛选条件为常用视图">
            <Button size="small" icon={<SaveOutlined />}
              onClick={() => message.success(`已保存常用视图：${filters.period} · ${filters.level} · ${filters.region} · ${filters.industry}`)}>保存</Button>
          </Tooltip>
          <Tooltip title="手动触发跨部门数据同步">
            <Button size="small" icon={<CloudSyncOutlined />}
              onClick={() => message.success('已发起手动同步，6 个跨部门接口任务已进入队列')} />
          </Tooltip>
          <Tooltip title="刷新数据">
            <Button size="small" icon={<ReloadOutlined />} onClick={() => load()} loading={loading} />
          </Tooltip>
          <Tooltip title="生成快照">
            <Button size="small" icon={<ShareAltOutlined />} onClick={snapshot}>快照</Button>
          </Tooltip>
        </div>
      </header>

      <div className="bsv-scope">
        <span><HistoryOutlined /> 口径：{filters.period} · {filters.level} · {filters.region} · {filters.industry}</span>
        <span><CloudSyncOutlined /> 跨部门数据同步：{data.api.sources.length} 个接口 · 最近同步 {String(data.scope.updatedAt || '').slice(11, 16)}</span>
        <span className="bsv-scope-live"><i /> 实时 {refreshedAt}</span>
      </div>

      <div className="bsv-kpis">
        {data.kpis.map(item => <Kpi key={item.key} item={item} />)}
      </div>

      <div className="bsv-grid">
        {showAll || showDuty ? (
          <Section icon={<DatabaseOutlined />} title="市场主体底数" sub={`全量 ${data.base.total.toLocaleString()} 户 · 12 个县区`}
            extra={<Tag color="blue">底数一屏清</Tag>}>
            <div className="bsv-duo">
              <DonutChart data={data.base.types.map(d => ({ name: d.name, value: d.value }))}
                size={168} thickness={20} centerLabel="市场主体" centerValue={data.base.total.toLocaleString()} />
              <div className="bsv-sub">
                <h4><ApartmentOutlined /> 存续状态</h4>
                <BarChart data={data.base.alive.map(d => ({ name: d.name, value: d.value }))} showRate unit="户" />
              </div>
            </div>
            <div className="bsv-divider" />
            <h4 className="bsv-sub-title"><BarChartOutlined /> 行业门类分布（Top 9）</h4>
            <BarChart data={data.base.industries.map(d => ({ name: d.name, value: d.value }))} showRate unit="户" />
          </Section>
        ) : null}

        <Section icon={<FormOutlined />} title="年报申报监管" sub={`截止 ${data.declare.deadline} · 申报率 ${data.declare.rate}%`}
          extra={<Tag color={data.declare.rate >= 90 ? 'green' : 'gold'}>{data.declare.rate >= 90 ? '进度正常' : '需督办'}</Tag>}>
          <div className="bsv-row3">
            <GaugeRing value={data.declare.rate} label="申报率" color="#13b5a6" />
            <div className="bsv-stat-mini">
              <div><span>已申报</span><strong>{data.declare.declared.toLocaleString()}</strong></div>
              <div><span>待申报</span><strong>{data.declare.pending.toLocaleString()}</strong></div>
              <div><span>历史复用率</span><strong>{data.declare.reuseRate}%</strong></div>
              <div><span>平均填报时长</span><strong>{data.declare.avgMinutes} 分钟</strong></div>
            </div>
            <div className="bsv-sub">
              <h4><TeamOutlined /> 申报渠道</h4>
              <BarChart data={data.declare.channel} unit="%" height={12} />
            </div>
          </div>
          <div className="bsv-divider" />
          <div className="bsv-legend-row">
            {data.declare.quality.map((d, i) => (
              <span key={d.name} className="bsv-quality">
                <i style={{ background: ['#13b5a6', '#2f7cf6', '#ef5f5f'][i] }} />
                {d.name}<b>{d.value}%</b>
              </span>
            ))}
          </div>
          <LineChart
            labels={data.declare.trend.map(d => d.name)}
            series={[{ name: '申报率', data: data.declare.trend.map(d => d.rate), color: '#13b5a6' }]}
            height={132}
          />
        </Section>

        <Section icon={<StarOutlined />} title="信用等级评估" sub={`平均信用分 ${data.credit.avgScore} · 升级 ${data.credit.upgradeCount} 户`}
          extra={<Tag color="purple">信用赋能</Tag>}>
          <div className="bsv-credit-top">
            <DonutChart data={creditGrades} size={158} thickness={18}
              centerLabel="信用等级" centerValue={`${Math.round(data.credit.grades[0].rate + data.credit.grades[1].rate)}%`} />
            <div className="bsv-sub">
              <h4><WarningOutlined /> 风险等级</h4>
              <BarChart data={riskLevels} unit="户" height={12} />
              <div className="bsv-trend-note">
                <span>异常率趋势</span>
                <b>{data.credit.anomalyTrend[data.credit.anomalyTrend.length - 1].rate}%</b>
              </div>
            </div>
          </div>
          <div className="bsv-divider" />
          <h4 className="bsv-sub-title"><AlertOutlined /> 风险类型分布</h4>
          <BarChart data={warningTypes} unit="条" showRate height={12} />
        </Section>

        {showAll || showDept ? (
          <Section icon={<TeamOutlined />} title="跨部门协同监管" sub={`比对 ${(data.collab.compared / 10000).toFixed(1)} 万条 · 差异率 ${data.collab.mismatchRate}%`}
            extra={<Tag color="geekblue">{data.collab.depts.length} 个部门</Tag>}>
            <div className="bsv-collab">
              {data.collab.depts.map((d, i) => (
                <div key={`${d.name}-${i}`} className="bsv-collab-item">
                  <span className="bsv-collab-name">{d.name}</span>
                  <span className="bsv-collab-dataset">{d.dataset}</span>
                  <span className="bsv-collab-bar">
                    <i style={{ width: `${d.successRate}%`, background: d.status === '正常' ? '#13b5a6' : '#f2a33c' }} />
                  </span>
                  <span className="bsv-collab-rate">{d.successRate}%</span>
                </div>
              ))}
            </div>
            <div className="bsv-divider" />
            <div className="bsv-collab-foot">
              <div><span>比对总量</span><strong>{data.collab.compared.toLocaleString()}</strong></div>
              <div><span>发现差异</span><strong className="warn">{data.collab.mismatch.toLocaleString()}</strong></div>
              <div><span>协同处置率</span><strong className="ok">{data.collab.handledRate}%</strong></div>
            </div>
          </Section>
        ) : null}

        <Section icon={<WarningOutlined />} title="风险预警处置" sub={`预警 ${data.warning.total} 条 · 处置率 ${data.warning.rate}%`}
          extra={<Tag color="red">重大 {data.warning.major} 条</Tag>}>
          <div className="bsv-row3">
            <GaugeRing value={data.warning.rate} label="处置率" color="#f2a33c" size={118} />
            <div className="bsv-stat-mini">
              <div><span>已处置</span><strong>{data.warning.handled.toLocaleString()}</strong></div>
              <div><span>处置中</span><strong>{(data.warning.total - data.warning.handled).toLocaleString()}</strong></div>
              <div><span>重大已办结</span><strong>{data.warning.majorHandled}/{data.warning.major}</strong></div>
            </div>
          </div>
          <div className="bsv-divider" />
          <ul className="bsv-feed">
            {data.warning.recent.map((item, i) => (
              <li key={i}>
                <span className={`bsv-dot ${item.level === '重大' ? 'red' : 'gold'}`} />
                <span className="bsv-feed-time">{item.time}</span>
                <span className="bsv-feed-subject">{item.subject}</span>
                <span className="bsv-feed-type">{item.type}</span>
                <Tag color={item.status === '已处置' ? 'green' : 'orange'}>{item.status}</Tag>
              </li>
            ))}
          </ul>
          <BarChart data={warningTypes} unit="条" height={10} />
        </Section>

        {showAll || showDept ? (
          <Section icon={<ApiOutlined />} title="数据接口同步" sub={`调用 ${(data.api.calls / 10000).toFixed(1)} 万次 · 成功率 ${data.api.successRate}%`}
            extra={<span className="bsv-latency">平均延迟 {data.api.latency}ms</span>}>
            <LineChart labels={data.api.series.map(d => d.name)}
              series={[{ name: '成功率', data: data.api.series.map(d => d.rate), color: '#25a6d9' }]}
              height={116} yMax={100} />
            <table className="bsv-table">
              <thead><tr><th>接口 / 部门</th><th>数据域</th><th>调用量</th><th>成功率</th><th>状态</th></tr></thead>
              <tbody>
                {data.api.sources.map((s, i) => (
                  <tr key={`${s.name}-${i}`}>
                    <td>{s.name}</td>
                    <td className="muted">{s.dataset}</td>
                    <td>{(s.calls / 10000).toFixed(1)} 万</td>
                    <td>{s.successRate}%</td>
                    <td><Tag color={s.status === '正常' ? 'green' : 'orange'}>{s.status}</Tag></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Section>
        ) : null}

        <Section icon={<SolutionOutlined />} title="监管核查成效" sub={`任务 ${data.check.total} 件 · 完成率 ${data.check.rate}%`}
          extra={<Tag color="cyan">闭环跟踪</Tag>}>
          <div className="bsv-row3">
            <DonutChart data={checkStatus} size={150} thickness={17}
              centerLabel="核查任务" centerValue={data.check.total} />
            <div className="bsv-stat-mini">
              <div><span>已完成</span><strong className="ok">{data.check.done}</strong></div>
              <div><span>进行中</span><strong>{data.check.doing}</strong></div>
              <div><span>待派发</span><strong className="warn">{data.check.pending}</strong></div>
              <div><span>逾期</span><strong className="danger">{data.check.overdue}</strong></div>
            </div>
          </div>
          <div className="bsv-divider" />
          <h4 className="bsv-sub-title"><AuditOutlined /> 任务类型</h4>
          <BarChart data={data.check.byType.map((d, i) => ({ ...d, color: ['#2f7cf6', '#13b5a6', '#f2a33c', '#8a5cf6'][i % 4] }))} unit="件" height={11} />
          <div className="bsv-divider" />
          <h4 className="bsv-sub-title"><TeamOutlined /> 人员负荷</h4>
          <div className="bsv-loads">
            {data.check.officers.map(o => (
              <ProgressBar key={o.name} label={`${o.name}（${o.region}）`} value={o.load}
                color={o.load > 80 ? '#f2a33c' : '#2f7cf6'} />
            ))}
          </div>
          <div className="bsv-rate">
            <span>整改办结</span>
            <b>{data.check.rectification.done}/{data.check.rectification.total}</b>
            <em>{data.check.rectification.rate}% · 平均 {data.check.rectification.avgDays} 天</em>
          </div>
        </Section>

        {showAll || showDept ? (
          <Section icon={<HeatMapOutlined />} title="区域风险热力与排名" sub="点击条形可下钻到区域"
            extra={<Tag color="orange">阈值告警 {data.alerts.length} 条</Tag>}>
            <BarChart data={data.base.regions.map((d, i) => ({
              name: d.name, value: d.value, color: ['#2f7cf6', '#13b5a6', '#f2a33c', '#8a5cf6', '#25a6d9', '#ef5f5f'][i % 6],
            }))}
              showRate unit="户" height={11}
              onClickRow={(row) => change({ region: row.name })} />
            <div className="bsv-divider" />
            <Heatmap rows={data.heatmap.rows} cols={data.heatmap.cols} data={data.heatmap.data} />
            <div className="bsv-divider" />
            <div className="bsv-rank-row">
              <div>
                <h4 className="bsv-sub-title"><FundOutlined /> 申报率排名</h4>
                <RankList data={data.ranking.regions.map(r => ({ name: r.name, value: r.rate, delta: r.delta }))} />
              </div>
              <div>
                <h4 className="bsv-sub-title"><FireOutlined /> 行业异常率</h4>
                <RankList data={data.ranking.industries.map(r => ({ name: r.name, value: r.rate }))} colorful={false} />
              </div>
            </div>
          </Section>
        ) : null}

        {showDuty ? (
          <Section icon={<BellOutlined />} title="值班告警与待办" sub="阈值触发 · 一键派单">
            <ul className="bsv-alerts">
              {data.alerts.map((a, i) => (
                <li key={i} className={`lv-${a.level}`}>
                  <span className="bsv-alert-lv">{a.level}</span>
                  <div>
                    <strong>{a.title}</strong>
                    <p>{a.detail}</p>
                  </div>
                  <span className="bsv-alert-time">{a.time}</span>
                </li>
              ))}
            </ul>
            <div className="bsv-duty">
              <GaugeRing value={data.check.rate} label="核查完成" size={112} color="#13b5a6" />
              <GaugeRing value={data.warning.rate} label="预警处置" size={112} color="#f2a33c" />
              <GaugeRing value={data.declare.rate} label="申报进度" size={112} color="#2f7cf6" />
            </div>
          </Section>
        ) : null}

        {!showDuty && <Section icon={<SafetyCertificateOutlined />} title="阈值告警与监管建议" sub="规则引擎自动比对 · 支持派单"
          extra={<Tag color="red">需关注 {data.alerts.filter(a => a.level !== '低').length} 条</Tag>}>
          <ul className="bsv-alerts">
            {data.alerts.map((a, i) => (
              <li key={i} className={`lv-${a.level}`}>
                <span className="bsv-alert-lv">{a.level}</span>
                <div>
                  <strong>{a.title}</strong>
                  <p>{a.detail}</p>
                </div>
                <span className="bsv-alert-time">{a.time}</span>
              </li>
            ))}
          </ul>
          <div className="bsv-divider" />
          <div className="bsv-suggest">
            <h4><CheckCircleOutlined /> 本期监管建议</h4>
            {(data.suggestions || []).map((p, i) => <p key={i}>· {p}</p>)}
          </div>
        </Section>}
      </div>

      <footer className="bsv-foot">
        <span>数据来源：{data.api.sources.length} 个数据接口（部门数据源） · 年报申报库 · 分级分类监管库（同源口径）</span>
        <span>{data.note} · 更新时间 {data.scope.updatedAt}</span>
      </footer>
    </div>
  )
}
