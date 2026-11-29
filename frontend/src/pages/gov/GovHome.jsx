import React from 'react'
import { useNavigate } from 'react-router-dom'
import { SafetyCertificateOutlined, BarChartOutlined, ArrowRightOutlined, DatabaseOutlined, AuditOutlined, DeploymentUnitOutlined } from '@ant-design/icons'
import GovShell from '../demo/GovShell'
import '../demo/gov.css'
import './govHome.css'

/**
 * 监管端首页（面向市场监管部门，与企业年报端是两个系统）
 * 只挂 分级分类监管 / 报告自动生成 两项能力，数据与企业报送端同源。
 */
const FUNCS = [
  {
    key: 'supervision',
    title: '分级分类监管',
    icon: <SafetyCertificateOutlined />,
    tag: '场景三',
    path: '/gov/supervision',
    desc: '依据信用等级、风险等级、行业、辖区、异常率等特定条件，对辖区经营主体分级分类并查询监管结果，命中规则可一键生成核查任务、录入核查结论。',
    points: ['多维条件组合查询', '分级规则命中溯源', '核查任务派生与闭环'],
  },
  {
    key: 'reports',
    title: '报告自动生成',
    icon: <BarChartOutlined />,
    tag: '场景四',
    path: '/gov/reports',
    desc: '按信用等级、风险层级、辖区层级与统计周期，自动汇聚年报与监管数据，生成区域分析报告，支持在线查看、导出与留档。',
    points: ['按等级/层级生成', '区域态势与问题归因', '报告在线预览导出'],
  },
]

const FLOW = [
  { icon: <DatabaseOutlined />, title: '数据同源', text: '企业报送端填报、修正、公示的数据，经归集治理后进入监管端，两端同一套主体与年报数据。' },
  { icon: <AuditOutlined />, title: '规则可溯', text: '分级分类结果均可回溯命中的规则、权重与版本，避免“黑箱评级”。' },
  { icon: <DeploymentUnitOutlined />, title: '监管闭环', text: '查询结果可直接派生核查任务，核查结论回流主体档案，形成监管闭环。' },
]

export default function GovHome({ user, onLogout }) {
  const navigate = useNavigate()

  return (
    <GovShell
      user={user}
      onLogout={onLogout}
      rail="gov"
      subtitle="监管端 · 市场监管部门"
      title="郴州市经营主体年报监管平台"
      titleSub=""
      englishTitle="Chenzhou Annual Report Supervision Platform"
    >
      <div className="govhome-hero">
        <div>
          <h2>监管端独立入口</h2>
          <p>面向市场监管人员：分级分类监管、分析报告自动生成。企业端仅保留智能填报与智能问答，两端账号与菜单相互隔离。</p>
        </div>
        <div className="govhome-hero-tags">
          <span>分级分类监管</span>
          <span>报告自动生成</span>
        </div>
      </div>

      <div className="gov-section-title">
        <span>监管功能</span>
        <span className="gov-section-extra">按等级 / 层级 / 条件查询与出报</span>
      </div>

      <div className="gov-scene-grid govhome-scene-grid">
        {FUNCS.map(fn => (
          <div key={fn.key} className="gov-scene-card" onClick={() => navigate(fn.path)}>
            <div className="gov-scene-head">
              <span className="gov-scene-icon">{fn.icon}</span>
              <span className="gov-tag gold">{fn.tag}</span>
            </div>
            <h3>{fn.title}</h3>
            <p>{fn.desc}</p>
            <ul className="govhome-points">
              {fn.points.map(p => <li key={p}>{p}</li>)}
            </ul>
            <div className="gov-scene-go">进入{fn.title}<ArrowRightOutlined /></div>
          </div>
        ))}
      </div>

      <div className="gov-section-title" style={{ marginTop: 22 }}>
        <span>与企业端的边界</span>
      </div>
      <div className="govhome-flow">
        {FLOW.map(item => (
          <div key={item.title} className="govhome-flow-item">
            <span className="govhome-flow-icon">{item.icon}</span>
            <div>
              <b>{item.title}</b>
              <p>{item.text}</p>
            </div>
          </div>
        ))}
      </div>
    </GovShell>
  )
}
