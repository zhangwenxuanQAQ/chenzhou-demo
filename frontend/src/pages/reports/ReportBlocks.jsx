import React from 'react'
import { Table } from 'antd'
import { BarChart, DonutChart, LineChart, RadarChart } from '../../components/charts'

function DataTable({ block }) {
  const headers = block.headers || []
  const dataSource = (block.rows || []).map((row, i) => {
    const record = { key: i }
    headers.forEach((_, idx) => { record[`c${idx}`] = row[idx] ?? '—' })
    return record
  })
  const columns = headers.map((title, idx) => ({
    title,
    dataIndex: `c${idx}`,
    key: `c${idx}`,
    ellipsis: true,
    width: idx === 0 ? '28%' : undefined,
  }))
  return <Table size="small" pagination={false} bordered columns={columns} dataSource={dataSource}
    scroll={{ x: 'max-content' }} />
}

function ReportChart({ block }) {
  const data = block.data || []
  switch (block.chart) {
    case 'donut':
      return <DonutChart data={data} centerValue={block.centerValue} centerLabel={block.centerLabel}
        unit={block.unit || ''} />
    case 'line':
      return <LineChart labels={block.labels || []} series={block.series || []}
        unit={block.unit || ''} />
    case 'radar':
      return <RadarChart data={data} max={block.max || 100} />
    case 'bar':
    default:
      return <BarChart data={data} unit={block.unit || ''} />
  }
}

export default function ReportBlocks({ blocks = [] }) {
  if (!blocks.length) return null
  return (
    <div className="report-blocks">
      {blocks.map((block, idx) => (
        <div className="report-block" key={`${block.type}-${idx}`}>
          {block.caption && <div className="report-block-caption">{block.caption}</div>}
          {block.type === 'table' && <DataTable block={block} />}
          {block.type === 'chart' && <ReportChart block={block} />}
          {block.type === 'bullets' && (
            <ul className="report-bullet-list">
              {(block.items || []).map((item, i) => <li key={i}>{item}</li>)}
            </ul>
          )}
        </div>
      ))}
    </div>
  )
}
