import React, { useId } from 'react'
import './charts.css'

/* ────────────────────────────────────────────────────────────
   纯 SVG 图表组件：不引入额外依赖，暗色大屏 / 亮色后台通用
   颜色通过 palette 传入，尺寸自适应容器宽度
   ──────────────────────────────────────────────────────────── */

export const PALETTE = ['#2f7cf6', '#13b5a6', '#f2a33c', '#8a5cf6', '#ef5f5f', '#25a6d9', '#6c8cb5']

const norm = (data = []) => data.map((d, i) => ({
  name: d.name ?? d.label ?? `项${i + 1}`,
  value: Number(d.value ?? d.c ?? 0),
  color: d.color || PALETTE[i % PALETTE.length],
}))

/** 环形图：中间可显示总量 */
export function DonutChart({ data = [], size = 200, thickness = 24, centerLabel, centerValue, unit = '' }) {
  const items = norm(data)
  const total = items.reduce((s, d) => s + d.value, 0) || 1
  const r = (size - thickness) / 2
  const c = 2 * Math.PI * r
  let offset = 0
  return (
    <div className="chart-donut">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgba(120,150,190,.18)" strokeWidth={thickness} />
        {items.map((d, i) => {
          const len = (d.value / total) * c
          const el = (
            <circle
              key={i}
              cx={size / 2} cy={size / 2} r={r}
              fill="none" stroke={d.color} strokeWidth={thickness}
              strokeDasharray={`${Math.max(len - 2, 0)} ${c}`}
              strokeDashoffset={-offset}
              strokeLinecap="round"
              transform={`rotate(-90 ${size / 2} ${size / 2})`}
            />
          )
          offset += len
          return el
        })}
        {centerValue !== undefined && (
          <>
            <text x="50%" y="47%" textAnchor="middle" className="chart-donut-value">{centerValue}</text>
            <text x="50%" y="60%" textAnchor="middle" className="chart-donut-label">{centerLabel}{unit}</text>
          </>
        )}
      </svg>
      <ul className="chart-legend">
        {items.map((d, i) => (
          <li key={i}>
            <i style={{ background: d.color }} />
            <span className="chart-legend-name">{d.name}</span>
            <span className="chart-legend-value">{d.value.toLocaleString()}</span>
            <span className="chart-legend-rate">{Math.round((d.value / total) * 1000) / 10}%</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** 横向条形图：适合行业/区域分布 */
export function BarChart({ data = [], max, unit = '', showRate = false, height = 16, onClickRow }) {
  const items = norm(data)
  const top = max || Math.max(...items.map(d => d.value), 1)
  return (
    <ul className="chart-bars">
      {items.map((d, i) => (
        <li key={i} className={onClickRow ? 'clickable' : ''}
          onClick={onClickRow ? () => onClickRow(d, i) : undefined}
          title={onClickRow ? `${d.name}：点击下钻` : d.name}>
          <span className="chart-bar-name" title={d.name}>{d.name}</span>
          <span className="chart-bar-track" style={{ height }}>
            <span className="chart-bar-fill" style={{ width: `${(d.value / top) * 100}%`, background: d.color }} />
          </span>
          <span className="chart-bar-value">
            {d.value.toLocaleString()}{unit}
            {showRate && <em>{d.rate ?? ((d.value / top) * 100).toFixed(1)}%</em>}
          </span>
        </li>
      ))}
    </ul>
  )
}

/** 折线图（面积 + 多点）：多条序列 */
export function LineChart({ series = [], labels = [], height = 180, unit = '%', yMax, showArea = true }) {
  const uid = useId().replace(/[:]/g, '')
  const w = 560
  const h = height
  const pad = { l: 34, r: 12, t: 14, b: 24 }
  const innerW = w - pad.l - pad.r
  const innerH = h - pad.t - pad.b
  const all = series.flatMap(s => s.data || [])
  const top = yMax || Math.max(...all, 1)
  const x = i => pad.l + (innerW / Math.max(labels.length - 1, 1)) * i
  const y = v => pad.t + innerH - (v / top) * innerH
  return (
    <svg className="chart-line" viewBox={`0 0 ${w} ${h}`} role="img">
      <defs>
        {series.map((s, i) => (
          <linearGradient key={i} id={`${uid}-g${i}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={s.color || PALETTE[i]} stopOpacity=".34" />
            <stop offset="100%" stopColor={s.color || PALETTE[i]} stopOpacity="0" />
          </linearGradient>
        ))}
      </defs>
      {[0, 0.25, 0.5, 0.75, 1].map((p, i) => (
        <g key={i}>
          <line x1={pad.l} x2={w - pad.r} y1={pad.t + innerH * p} y2={pad.t + innerH * p}
            stroke="rgba(120,150,190,.22)" strokeDasharray="3 5" />
          <text x={pad.l - 6} y={pad.t + innerH * p + 4} textAnchor="end" className="chart-axis">
            {Math.round(top * (1 - p))}
          </text>
        </g>
      ))}
      {labels.map((l, i) => (
        (i % Math.ceil(labels.length / 8) === 0) && (
          <text key={l + i} x={x(i)} y={h - 6} textAnchor="middle" className="chart-axis">{l}</text>
        )
      ))}
      {series.map((s, si) => {
        const pts = (s.data || []).map((v, i) => `${x(i)},${y(v)}`).join(' ')
        const area = `${pad.l},${pad.t + innerH} ${pts} ${x((s.data || []).length - 1)},${pad.t + innerH}`
        return (
          <g key={si}>
            {showArea && <polygon points={area} fill={`url(#${uid}-g${si})`} />}
            <polyline points={pts} fill="none" stroke={s.color || PALETTE[si]} strokeWidth="2.4"
              strokeLinejoin="round" strokeLinecap="round" />
            {(s.data || []).map((v, i) => (
              <circle key={i} cx={x(i)} cy={y(v)} r="2.6" fill={s.color || PALETTE[si]} />
            ))}
          </g>
        )
      })}
      <text x={w - pad.r} y={pad.t - 2} textAnchor="end" className="chart-axis">{unit}</text>
    </svg>
  )
}

/** 雷达图：三维/五维得分 */
export function RadarChart({ data = [], size = 220, max = 100 }) {
  const items = norm(data)
  const cx = size / 2
  const cy = size / 2 + 4
  const R = size / 2 - 34
  const n = items.length || 1
  const angle = i => (Math.PI * 2 * i) / n - Math.PI / 2
  const point = (i, ratio) => [cx + Math.cos(angle(i)) * R * ratio, cy + Math.sin(angle(i)) * R * ratio]
  const poly = items.map((d, i) => point(i, Math.max(0.06, d.value / max)).join(',')).join(' ')
  return (
    <svg className="chart-radar" viewBox={`0 0 ${size} ${size}`} role="img">
      {[0.25, 0.5, 0.75, 1].map((r, i) => (
        <polygon key={i} points={items.map((_, k) => point(k, r).join(',')).join(' ')}
          fill="none" stroke="rgba(120,150,190,.26)" />
      ))}
      {items.map((d, i) => (
        <line key={i} x1={cx} y1={cy} x2={point(i, 1)[0]} y2={point(i, 1)[1]}
          stroke="rgba(120,150,190,.22)" />
      ))}
      <polygon points={poly} fill="rgba(47,124,246,.22)" stroke="#2f7cf6" strokeWidth="2" />
      {items.map((d, i) => {
        const [px, py] = point(i, 1.16)
        return (
          <g key={`t${i}`}>
            <text x={px} y={py} textAnchor="middle" className="chart-radar-label">{d.name}</text>
            <text x={px} y={py + 12} textAnchor="middle" className="chart-radar-value">{d.value}</text>
          </g>
        )
      })}
    </svg>
  )
}

/** 热力图：区域 × 风险维度 */
export function Heatmap({ rows = [], cols = [], data = [], unit = '' }) {
  const max = Math.max(...data.map(d => d[2]), 1)
  const cell = (v) => {
    const ratio = v / max
    if (ratio < 0.2) return 'rgba(47,124,246,.18)'
    if (ratio < 0.4) return 'rgba(47,124,246,.38)'
    if (ratio < 0.6) return 'rgba(242,163,60,.45)'
    if (ratio < 0.8) return 'rgba(242,163,60,.7)'
    return 'rgba(239,95,95,.82)'
  }
  return (
    <div className="chart-heatmap">
      <div className="chart-heatmap-grid" style={{ gridTemplateColumns: `64px repeat(${cols.length}, 1fr)` }}>
        <span />
        {cols.map(c => <span key={c} className="chart-heatmap-col">{c}</span>)}
        {rows.map((r, ri) => (
          <React.Fragment key={r}>
            <span className="chart-heatmap-row">{r}</span>
            {cols.map((c, ci) => {
              const hit = data.find(d => d[0] === ri && d[1] === ci)
              const v = hit ? hit[2] : 0
              return (
                <span key={`${r}-${c}`} className="chart-heatmap-cell" title={`${r} · ${c}：${v}${unit}`}
                  style={{ background: cell(v) }}>
                  {v}
                </span>
              )
            })}
          </React.Fragment>
        ))}
      </div>
      <div className="chart-heatmap-legend">
        <span>低</span>
        {[0.1, 0.3, 0.5, 0.7, 0.9].map(r => (
          <i key={r} style={{ background: cell(r * max) }} />
        ))}
        <span>高</span>
      </div>
    </div>
  )
}

/** 仪表环：完成率/处置率 */
export function GaugeRing({ value = 0, size = 132, label = '', unit = '%', color = '#13b5a6' }) {
  const r = size / 2 - 10
  const c = 2 * Math.PI * r
  const len = (Math.min(value, 100) / 100) * c
  return (
    <div className="chart-gauge">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgba(120,150,190,.2)" strokeWidth="10" />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="10"
          strokeLinecap="round" strokeDasharray={`${len} ${c}`}
          transform={`rotate(-90 ${size / 2} ${size / 2})`} />
        <text x="50%" y="52%" textAnchor="middle" className="chart-gauge-value">{value}{unit}</text>
        <text x="50%" y="68%" textAnchor="middle" className="chart-gauge-label">{label}</text>
      </svg>
    </div>
  )
}

/** 迷你走势线（KPI 卡内） */
export function Sparkline({ data = [], width = 112, height = 34, color = '#2f7cf6' }) {
  const uid = useId().replace(/[:]/g, '')
  const max = Math.max(...data, 1)
  const min = Math.min(...data, 0)
  const span = max - min || 1
  const pts = data.map((v, i) => {
    const x = (width / Math.max(data.length - 1, 1)) * i
    const y = height - 3 - ((v - min) / span) * (height - 8)
    return `${x},${y}`
  }).join(' ')
  return (
    <svg className="chart-spark" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" role="img">
      <defs>
        <linearGradient id={`sp-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity=".35" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon points={`0,${height} ${pts} ${width},${height}`} fill={`url(#sp-${uid})`} />
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

/** 排行榜 */
export function RankList({ data = [], unit = '%', colorful = true }) {
  const top = Math.max(...data.map(d => Number(d.value ?? d.rate ?? 0)), 1)
  return (
    <ol className="chart-rank">
      {data.map((d, i) => {
        const value = Number(d.value ?? d.rate ?? 0)
        return (
          <li key={d.name}>
            <span className={`chart-rank-no ${i < 3 ? 'top' : ''}`}>{i + 1}</span>
            <span className="chart-rank-name">{d.name}</span>
            <span className="chart-rank-track">
              <span style={{ width: `${(value / top) * 100}%`, background: colorful ? PALETTE[i % PALETTE.length] : '#6c8cb5' }} />
            </span>
            <span className="chart-rank-value">{value}{unit}</span>
            {d.delta !== undefined && (
              <span className={`chart-rank-delta ${d.delta >= 0 ? 'up' : 'down'}`}>
                {d.delta >= 0 ? '▲' : '▼'}{Math.abs(d.delta)}
              </span>
            )}
          </li>
        )
      })}
    </ol>
  )
}

/** 进度条 */
export function ProgressBar({ value = 0, color = '#2f7cf6', label, height = 8, suffix = '%' }) {
  return (
    <div className="chart-progress">
      {label && <span className="chart-progress-label">{label}</span>}
      <span className="chart-progress-track" style={{ height }}>
        <span style={{ width: `${Math.min(value, 100)}%`, background: color }} />
      </span>
      <span className="chart-progress-value">{value}{suffix}</span>
    </div>
  )
}

/** 涨跌标签 */
export function DeltaTag({ value, suffix = 'pp' }) {
  const up = Number(value) >= 0
  return (
    <span className={`chart-delta ${up ? 'up' : 'down'}`}>
      {up ? '▲' : '▼'} {Math.abs(value)}{suffix}
    </span>
  )
}
