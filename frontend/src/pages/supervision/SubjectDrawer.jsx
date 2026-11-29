import React, { useEffect, useState } from 'react'
import { Descriptions, Drawer, Empty, Progress, Skeleton, Tag, Timeline } from 'antd'
import { AlertOutlined, CheckCircleOutlined, ClockCircleOutlined, FileSearchOutlined } from '@ant-design/icons'
import { apiClient } from '../../services/api'
import { RadarChart } from '../../components/charts'

const GRADE_COLOR = { A: 'green', B: 'blue', C: 'gold', D: 'red' }
const RISK_TEXT = { high: '高风险', medium: '中风险', low: '低风险' }
const RISK_COLOR = { high: 'red', medium: 'orange', low: 'green' }
const CONCLUSION_COLOR = (text = '') => (text.includes('异常') ? 'red' : text.includes('整改') ? 'orange' : 'green')

export default function SubjectDrawer({ subject, open, onClose }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!open || !subject?.id) return
    setLoading(true)
    apiClient.supervisionSubject(subject.id)
      .then(res => setData(res.data || null))
      .catch(() => setData(null))
      .finally(() => setLoading(false))
  }, [open, subject?.id])

  const detail = data || {}
  const s = detail.subject || subject || {}
  const bd = detail.breakdown
  const suggestion = detail.suggestion

  return (
    <Drawer title="监管对象画像与风险溯源" open={open} onClose={onClose} width={660}
      className="subject-drawer">
      {loading ? <Skeleton active paragraph={{ rows: 10 }} /> : (
        <div className="sd">
          <header className="sd-head">
            <div>
              <h3>{s.name}</h3>
              <p>{s.credit_code} · {s.region} · {s.industry}</p>
            </div>
            <div className="sd-tags">
              <Tag color={GRADE_COLOR[s.credit_level]}>{s.credit_level} 级信用</Tag>
              <Tag color={RISK_COLOR[s.risk_level]}>{RISK_TEXT[s.risk_level]}</Tag>
              {bd && <Tag color={GRADE_COLOR[bd.grade]}>{bd.grade} 类 · 综合 {bd.total}</Tag>}
            </div>
          </header>

          <div className="sd-metrics">
            <div><span>综合监管得分</span><strong>{bd ? bd.total : s.total_score || '-'}</strong><em>/ 100</em></div>
            <div><span>命中规则</span><strong>{detail.rules?.length || s.rule_hits || 0}</strong><em>条</em></div>
            <div><span>历史核查</span><strong>{s.check_count || 0}</strong><em>次</em></div>
            <div><span>上次核查</span><strong className="date">{s.last_check_at || '未开展'}</strong></div>
          </div>

          {bd && (
            <section className="sd-block">
              <h4><FileSearchOutlined /> 得分拆解（三维加权）</h4>
              <div className="sd-score">
                <RadarChart size={214} max={100}
                  data={[
                    { name: '信用状况', value: bd.credit },
                    { name: '数据质量', value: bd.data },
                    { name: '行业风险', value: bd.industry },
                  ]} />
                <div className="sd-weights">
                  <Progress percent={bd.credit} size="small" strokeColor="#2f7cf6"
                    format={() => `${bd.credit} 分`} />
                  <span>信用状况 · 权重 {bd.credit_weight}%</span>
                  <Progress percent={bd.data} size="small" strokeColor="#13b5a6"
                    format={() => `${bd.data} 分`} />
                  <span>数据质量 · 权重 {bd.data_weight}%</span>
                  <Progress percent={bd.industry} size="small" strokeColor="#f2a33c"
                    format={() => `${bd.industry} 分`} />
                  <span>行业风险 · 权重 {bd.industry_weight}%</span>
                </div>
              </div>
            </section>
          )}

          <section className="sd-block">
            <h4><AlertOutlined /> 命中规则明细</h4>
            {(detail.rules || []).length ? (
              <ul className="sd-rules">
                {detail.rules.map(r => (
                  <li key={r.id}>
                    <div>
                      <strong>{r.name}</strong>
                      <Tag color="blue">{r.category}</Tag>
                      <span className="sd-rule-weight">权重 {r.weight}</span>
                      <span className="sd-rule-version">{r.version}</span>
                    </div>
                    <code>{r.condition?.field} {r.condition?.op} {String(r.condition?.value)}</code>
                  </li>
                ))}
              </ul>
            ) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="未命中风险规则" />}
          </section>

          <section className="sd-block">
            <h4><ClockCircleOutlined /> 历史核查与整改</h4>
            {(detail.tasks || []).length ? (
              <Timeline
                items={detail.tasks.map(t => ({
                  color: t.status === '逾期未完成' ? 'red' : t.status === '已完成' ? 'green' : 'blue',
                  children: (
                    <div className="sd-task">
                      <strong>{t.task_type}</strong>
                      <Tag>{t.status}</Tag>
                      <span>{t.assignee || '未指派'} · 截止 {t.due_date}</span>
                      {t.result?.conclusion && (
                        <Tag color={CONCLUSION_COLOR(t.result.conclusion)}>{t.result.conclusion}</Tag>
                      )}
                    </div>
                  ),
                }))}
              />
            ) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无核查记录" />}
            {(detail.findings || []).length > 0 && (
              <div className="sd-findings">
                {detail.findings.slice(0, 3).map(f => (
                  <div key={f.id}>
                    <CheckCircleOutlined />
                    <span>{f.conclusion}</span>
                    <em>{f.description || '—'}</em>
                  </div>
                ))}
              </div>
            )}
          </section>

          {suggestion && (
            <section className="sd-block">
              <h4><CheckCircleOutlined /> 监管建议</h4>
              <Descriptions size="small" column={2} bordered>
                <Descriptions.Item label="监管类别">{suggestion.category}</Descriptions.Item>
                <Descriptions.Item label="检查频次">{suggestion.plan}</Descriptions.Item>
                <Descriptions.Item label="关注重点" span={2}>
                  {(suggestion.focus || []).map(f => <Tag key={f} color="orange">{f}</Tag>)}
                </Descriptions.Item>
                <Descriptions.Item label="上次核查">{suggestion.nextCheck}</Descriptions.Item>
                <Descriptions.Item label="联络人">
                  {s.owner_name || '—'}（{s.phone || '—'}）
                </Descriptions.Item>
                <Descriptions.Item label="经营地址" span={2}>{s.address || '—'}</Descriptions.Item>
                <Descriptions.Item label="年报状态">{s.annual_status || '未申报'}</Descriptions.Item>
                <Descriptions.Item label="参保人数 / 注册资本">
                  {s.employee_cnt || 0} 人 / {s.reg_capital || 0} 万元
                </Descriptions.Item>
              </Descriptions>
            </section>
          )}

          {(detail.related || []).length > 0 && (
            <section className="sd-block">
              <h4>关联主体（同辖区 / 同行业）</h4>
              <ul className="sd-related">
                {detail.related.map(r => (
                  <li key={r.id}>
                    <span>{r.name}</span>
                    <Tag color={GRADE_COLOR[r.credit_level]}>{r.credit_level}</Tag>
                    <em>{r.region} · 异常率 {r.anomaly_rate}%</em>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}
    </Drawer>
  )
}
