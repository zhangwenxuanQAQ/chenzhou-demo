import React, { useEffect, useState } from 'react'
import { Button, message } from 'antd'
import {
  BarChartOutlined, DownloadOutlined, ReloadOutlined, ArrowRightOutlined,
} from '@ant-design/icons'
import {
  LEVELS, LEVEL_LABEL, LEVEL_COLOR, LEVEL_CLASS, MEASURE,
  SCOPE, fmt, pct, getStats,
} from './creditRiskData'
import './creditRisk.css'

/* 信用风险分类统计分析
   依据原型 credit-risk-statistics.html：报送口径卡 + 8 项 KPI + 4 组分析视图 */
export default function CreditRiskStats({ onGoQuery, version = 0 }) {
  const s = getStats()
  const counts = s.levelCounts
  const total = s.total
  const [updatedAt, setUpdatedAt] = useState(() => new Date().toLocaleString('zh-CN', { hour12: false }))

  // 年报报送事件到达后刷新统计时间，KPI 由 getStats() 重新计算
  useEffect(() => {
    setUpdatedAt(new Date().toLocaleString('zh-CN', { hour12: false }))
  }, [version])

  const refresh = () => {
    setUpdatedAt(new Date().toLocaleString('zh-CN', { hour12: false }))
    message.success(`统计完成，共 ${fmt(total)} 家经营主体`)
  }

  const exportStats = () => {
    const rows = [
      ['统计指标', '数量', '占比'],
      ['辖区经营主体总数', total, '100.0%'],
      ['应报主体', SCOPE.shouldReport, `${pct(SCOPE.shouldReport, total)}%`],
      ['已报主体', SCOPE.reported, `${pct(SCOPE.reported, SCOPE.shouldReport)}%`],
      ...LEVELS.map(k => [LEVEL_LABEL[k], counts[k], `${pct(counts[k], total)}%`]),
      ['经营异常名录（当前列入）', s.abnormalCount, `${pct(s.abnormalCount, total)}%`],
      ['严重违法失信（当前列入）', s.dishonestyCount, `${pct(s.dishonestyCount, total)}%`],
      ['有行政处罚记录', s.penalizedCount, `${pct(s.penalizedCount, total)}%`],
    ]
    const csv = '\ufeff' + rows.map(r => r.map(v => '"' + String(v).replace(/"/g, '""') + '"').join(',')).join('\r\n')
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `信用风险分类统计分析_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
    message.success('统计结果已导出')
  }

  const bars = (items, color) => items.map(([name, c]) => {
    const p = pct(c, total)
    return (
      <div className="cr-bar-row" key={name}>
        <span className="cr-bar-label" title={name}>{name}</span>
        <div className="cr-bar-track">
          <div className="cr-bar-fill" style={{ width: `${p}%`, background: color || '#2563eb' }}>{p}%</div>
        </div>
        <span className="cr-bar-value">{fmt(c)} 家</span>
      </div>
    )
  })

  let acc = 0
  const stops = LEVELS.map(k => {
    const p = pct(counts[k], total)
    const from = acc
    acc += p
    return `${LEVEL_COLOR[k]} ${from}% ${acc}%`
  })

  const typeEntries = Object.entries(s.typeCounts).sort((a, b) => b[1] - a[1])
  const riskBars = LEVELS.map(k => [LEVEL_LABEL[k], counts[k]])

  return (
    <div className="cr-page">
      <div className="cr-breadcrumb">首页 / 信用风险监管 / <span>信用风险分类统计分析</span></div>
      <div className="cr-page-head">
        <div>
          <h1>信用风险分类统计分析 <span className="cr-scope-note">◆ 监管对象：经营主体（不含自然人）</span></h1>
          <div className="cr-subtitle">全量经营主体的 A/B/C/D 四级分布、经营异常与严重违法失信情况概览</div>
        </div>
        <div className="cr-actions">
          <Button icon={<ReloadOutlined />} onClick={refresh}>刷新数据</Button>
          <Button icon={<DownloadOutlined />} onClick={exportStats}>导出统计结果</Button>
        </div>
      </div>

      <div className="cr-scope-bar">
        <span className="cr-tag">📌 统计范围：全部经营主体（无筛选条件）</span>
        <span>若需按地区、行业、风险分值等条件组合检索，请前往「经营主体信用风险分类查询」</span>
        <span className="cr-spacer" />
        <span>更新时间：{updatedAt}</span>
      </div>

      {/* 年报报送口径（辖区主体 / 应报 / 已报 / 报送率） */}
      <div className="cr-report-row">
        <div className="cr-report-card">
          <div className="cr-label">辖区经营主体</div>
          <div className="cr-value">{fmt(SCOPE.total)}<em>户</em></div>
          <div className="cr-trend">全量主体 · 统计基数</div>
          <div className="cr-progress"><i style={{ width: '100%' }} /></div>
        </div>
        <div className="cr-report-card">
          <div className="cr-label">应报主体</div>
          <div className="cr-value">{fmt(SCOPE.shouldReport)}<em>户</em></div>
          <div className="cr-trend">占辖区主体 {pct(SCOPE.shouldReport, SCOPE.total)}%</div>
          <div className="cr-progress"><i style={{ width: `${pct(SCOPE.shouldReport, SCOPE.total)}%` }} /></div>
        </div>
        <div className="cr-report-card">
          <div className="cr-label">已报主体</div>
          <div className="cr-value" style={{ color: 'var(--cr-primary)' }}>{fmt(SCOPE.reported)}<em>户</em></div>
          <div className="cr-trend">未报 {fmt(SCOPE.notReported)} 户 · 无需报送 {fmt(SCOPE.noNeedReport)} 户</div>
          <div className="cr-progress"><i style={{ width: `${pct(SCOPE.reported, SCOPE.shouldReport)}%` }} /></div>
        </div>
        <div className="cr-report-card">
          <div className="cr-label">年报报送率</div>
          <div className="cr-value" style={{ color: 'var(--cr-green)' }}>{SCOPE.reportRate}<em>%</em></div>
          <div className="cr-trend">
            {s.added ? `已报 / 应报 · 本期新增 ${s.added} 户年报公示` : '已报 / 应报 · 年报公示口径'}
          </div>
          <div className="cr-progress"><i style={{ width: `${SCOPE.reportRate}%`, background: 'var(--cr-green)' }} /></div>
        </div>
      </div>

      {/* 8 项 KPI */}
      <div className="cr-kpis">
        <div className="cr-kpi">
          <div className="cr-label">📊 经营主体总数</div>
          <div className="cr-value">{fmt(total)}</div>
          <div className="cr-trend">全量主体</div>
        </div>
        {LEVELS.map(k => (
          <div className="cr-kpi" key={k}>
            <div className="cr-label"><span className="cr-dot" style={{ background: LEVEL_COLOR[k] }} />{LEVEL_LABEL[k]}</div>
            <div className="cr-value" style={{ color: LEVEL_COLOR[k] }}>{fmt(counts[k])}</div>
            <div className="cr-trend">占比 {pct(counts[k], total)}%</div>
          </div>
        ))}
        <div className="cr-kpi">
          <div className="cr-label">⚠ 经营异常名录</div>
          <div className="cr-value" style={{ color: '#d97706' }}>{fmt(s.abnormalCount)}</div>
          <div className="cr-trend">当前列入 · {pct(s.abnormalCount, total)}%</div>
        </div>
        <div className="cr-kpi">
          <div className="cr-label">⛔ 严重违法失信</div>
          <div className="cr-value" style={{ color: 'var(--cr-red)' }}>{fmt(s.dishonestyCount)}</div>
          <div className="cr-trend">当前列入 · {pct(s.dishonestyCount, total)}%</div>
        </div>
        <div className="cr-kpi">
          <div className="cr-label">⚖ 有行政处罚记录</div>
          <div className="cr-value" style={{ color: 'var(--cr-purple)' }}>{fmt(s.penalizedCount)}</div>
          <div className="cr-trend">占比 {pct(s.penalizedCount, total)}%</div>
        </div>
      </div>

      <div className="cr-analysis-grid">
        <div className="cr-chart-card">
          <h3>信用风险等级分布</h3>
          <div className="cr-desc">按 A/B/C/D 四级展示主体数量与占比</div>
          {LEVELS.map(k => {
            const c = counts[k], p = pct(c, total)
            return (
              <div className="cr-bar-row" key={k}>
                <span className="cr-bar-label">{LEVEL_LABEL[k]}</span>
                <div className="cr-bar-track">
                  <div className="cr-bar-fill" style={{ width: `${p}%`, background: LEVEL_COLOR[k] }}>{p}%</div>
                </div>
                <span className="cr-bar-value">{fmt(c)} 家</span>
              </div>
            )
          })}
        </div>

        <div className="cr-chart-card">
          <h3>风险等级占比</h3>
          <div className="cr-desc">低风险与高风险主体的结构关系</div>
          <div className="cr-donut-wrap">
            <div className="cr-donut" style={{ background: `conic-gradient(${stops.join(',')})` }}>
              <div className="cr-donut-center"><b>{fmt(total)}</b><span>主体总数</span></div>
            </div>
            <div className="cr-legend">
              {LEVELS.map(k => (
                <div className="cr-legend-row" key={k}>
                  <span className="cr-dot" style={{ background: LEVEL_COLOR[k] }} />
                  {LEVEL_LABEL[k]}
                  <b>{fmt(counts[k])} ({pct(counts[k], total)}%)</b>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="cr-analysis-grid" style={{ marginTop: 16 }}>
        <div className="cr-chart-card">
          <h3>主体类型分布</h3>
          <div className="cr-desc">经营主体登记类型构成</div>
          {typeEntries.length
            ? bars(typeEntries, 'var(--cr-primary)')
            : <div className="cr-empty-hint">暂无主体类型数据</div>}
        </div>

        <div className="cr-chart-card">
          <h3>差异化监管措施对照</h3>
          <div className="cr-desc">依据风险等级自动映射监管措施</div>
          <table className="cr-table cr-measure-table">
            <thead>
              <tr><th>风险等级</th><th>监管措施</th><th>主体数量</th><th>占比</th></tr>
            </thead>
            <tbody>
              {LEVELS.map(k => (
                <tr key={k}>
                  <td><span className={`cr-risk-tag ${LEVEL_CLASS[k]}`}><span className="cr-dot" />{LEVEL_LABEL[k]}</span></td>
                  <td>{MEASURE[k]}</td>
                  <td>{fmt(counts[k])} 家</td>
                  <td>{pct(counts[k], total)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="cr-analysis-entry" style={{ marginTop: 16, marginBottom: 0 }}>
        <span>🔍 需要按名称、信用代码、风险等级、行业、辖区等条件组合检索经营主体？</span>
        <Button type="primary" size="small" icon={<BarChartOutlined />} onClick={onGoQuery}>
          前往经营主体信用风险分类查询 <ArrowRightOutlined />
        </Button>
      </div>

      <div className="cr-tip" style={{ marginTop: 12 }}>
        口径说明：依据市场监管总局通用型企业信用风险分类指标体系，按 A/B/C/D 四类实施差异化监管；
        统计基数为辖区经营主体 {fmt(SCOPE.total)} 户，其中应报 {fmt(SCOPE.shouldReport)} 户、已报 {fmt(SCOPE.reported)} 户，
        报送率 {SCOPE.reportRate}%。A 类包容审慎监管、B 类常规监管、C 类重点监管、D 类严格监管。
      </div>
    </div>
  )
}
