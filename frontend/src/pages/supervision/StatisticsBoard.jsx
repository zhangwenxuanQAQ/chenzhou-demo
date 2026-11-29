import React from 'react'
import { Table, Tag } from 'antd'
import { BarChart, GaugeRing, ProgressBar } from '../../components/charts'

const GRADE_COLOR = { A: '#13b5a6', B: '#2f7cf6', C: '#f2a33c', D: '#ef5f5f' }
const TASK_COLOR = ['#f2a33c', '#2f7cf6', '#25a6d9', '#13b5a6', '#ef5f5f']

export default function StatisticsBoard({ stats = {} }) {
  const grade = (stats.by_grade || []).map(d => ({
    name: `${d.name} 类`, value: d.c, color: GRADE_COLOR[d.name],
  }))
  const credit = (stats.by_credit || []).map(d => ({
    name: `${d.level} 级`, value: d.c, color: GRADE_COLOR[d.level],
  }))
  const regions = (stats.by_region || []).map(d => ({ name: d.name, value: d.c }))
  const tasks = (stats.by_task || []).map((d, i) => ({ name: d.name, value: d.c, color: TASK_COLOR[i % 5] }))
  const conclusions = (stats.by_conclusion || []).map(d => ({ name: d.name, value: d.c }))
  const officers = stats.officers || []
  const backlog = stats.backlog || []
  const rectification = stats.rectification || []

  return (
    <div className="sp-board">
      <div className="sp-board-kpis">
        <div>
          <span>核查任务</span>
          <strong>{stats.total_tasks || 0}</strong>
          <em>条</em>
        </div>
        <div>
          <span>已完成</span>
          <strong className="ok">{stats.done_tasks || 0}</strong>
          <em>条</em>
        </div>
        <div>
          <span>完成率</span>
          <strong>{stats.done_rate || 0}%</strong>
          <em>闭环</em>
        </div>
        <div>
          <span>待办 / 逾期</span>
          <strong className="warn">{backlog.length}</strong>
          <em>条需处置</em>
        </div>
        <GaugeRing value={stats.done_rate || 0} label="任务完成率" size={104} color="#13b5a6" />
      </div>

      <div className="sp-board-grid">
        <section>
          <h4>监管分级分布（综合得分）</h4>
          <BarChart data={grade} unit="户" showRate />
        </section>
        <section>
          <h4>信用等级分布</h4>
          <BarChart data={credit} unit="户" showRate />
        </section>
        <section>
          <h4>辖区分布与异常率</h4>
          <BarChart data={(stats.by_region || []).map(d => ({ name: d.name, value: d.c }))} unit="户" showRate />
          <p className="sp-board-note">
            异常率最高：{(stats.by_region || []).slice().sort((a, b) => b.anomaly - a.anomaly)[0]?.name || '—'}
          </p>
        </section>
        <section>
          <h4>核查结论分布</h4>
          <BarChart data={conclusions} unit="条" />
        </section>
        <section>
          <h4>核查人员负荷</h4>
          <div className="sp-board-loads">
            {officers.map(o => (
              <ProgressBar key={o.name} label={o.name} value={o.load}
                color={o.load > 80 ? '#f2a33c' : '#2f7cf6'} />
            ))}
            {!officers.length && <span className="sp-empty">暂无任务分配</span>}
          </div>
        </section>
        <section>
          <h4>任务状态（含逾期）</h4>
          <BarChart data={tasks} unit="条" />
        </section>
      </div>

      <section className="sp-board-table">
        <h4>整改台账（核查结论 → 整改任务）</h4>
        <Table
          rowKey="task_id"
          size="small"
          pagination={false}
          dataSource={rectification}
          locale={{ emptyText: '暂无整改任务' }}
          columns={[
            { title: '监管对象', dataIndex: 'subject_name' },
            { title: '核查结论', dataIndex: 'conclusion', render: v => <Tag color={v?.includes('异常') ? 'red' : 'green'}>{v}</Tag> },
            { title: '问题描述', dataIndex: 'description', ellipsis: true },
            { title: '整改要求', render: (_, r) => r.rectification?.requirement || '—' },
            { title: '整改时限', render: (_, r) => r.rectification?.due_date || r.due_date || '—' },
          ]}
        />
      </section>

      <div className="sp-board-tip">
        口径：综合得分 = 信用状况 × 40% + 数据质量 × 35% + 行业风险 × 25%；A≥85 无事不扰，B 70~85 常规，C 55~70 重点，D&lt;55 严管。
      </div>
    </div>
  )
}
