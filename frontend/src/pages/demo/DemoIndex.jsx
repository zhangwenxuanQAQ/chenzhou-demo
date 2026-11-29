import React from 'react'
import { useNavigate } from 'react-router-dom'
import { message } from 'antd'
import {
  FormOutlined, FileAddOutlined, SafetyCertificateOutlined,
  FileProtectOutlined, FileDoneOutlined, TeamOutlined, AuditOutlined,
  CheckCircleOutlined, SwapOutlined, MinusCircleOutlined,
  QuestionCircleOutlined, RocketOutlined, ArrowRightOutlined,
  SettingOutlined, ApartmentOutlined, MobileOutlined,
} from '@ant-design/icons'
import GovShell, { GovIconGrid, GovSectionTitle } from './GovShell'
import './demo.css'

/* 与示意图一致的业务功能图标区（金色线性图标 + 灰色小字） */
const FUNC_ICONS = [
  { label: '年度报告填写',       icon: <FormOutlined />,              key: 'filling' },
  { label: '其他自行公示信息填报', icon: <FileAddOutlined />,          key: 'other' },
  { label: '信用信息修复',       icon: <SafetyCertificateOutlined />, key: 'qa' },
  { label: '营业执照作废声明填报', icon: <FileProtectOutlined />,      key: 'other' },
  { label: '注销公告填报',       icon: <FileDoneOutlined />,          key: 'other' },
  { label: '集团成员信息填报',   icon: <TeamOutlined />,              key: 'group' },
  { label: '执行标准自我声明填报', icon: <AuditOutlined />,            key: 'other' },
  { label: '信用承诺',           icon: <CheckCircleOutlined />,       key: 'other' },
  { label: '公司合并、分立',     icon: <SwapOutlined />,              key: 'other' },
  { label: '减少注册资本填报',   icon: <MinusCircleOutlined />,       key: 'other' },
  { label: '填表须知',           icon: <QuestionCircleOutlined />,    key: 'qa' },
]

const REPORTS = [
  { no: 1, year: '2025年年度报告', modified: '2026年05月07日', date: '2026年05月07日' },
  { no: 2, year: '2024年年度报告', modified: '2025年04月23日', date: '2025年04月23日' },
  { no: 3, year: '2023年年度报告', modified: '2024年04月25日', date: '2024年04月25日' },
  { no: 4, year: '2022年年度报告', modified: '2023年03月28日', date: '2023年03月28日' },
]

/** 企业端：经营主体自助（场景一、二） */
const SCENES_ENTERPRISE = [
  {
    title: '场景一 · 智能填报',
    desc: '特定条件身份核验 → 自动归集工商、税务、社保等相关部门数据 → 与系统字段智能匹配 → 已有数据自动带出，完成填报结果生成。',
    tag: '企业端',
    action: '进入智能填报',
    to: '/demo/filling',
    icon: <RocketOutlined />,
    points: ['身份核验', '部门数据自动归集', '字段智能匹配', '生成填报结果'],
  },
  {
    title: '场景二 · 智能问答',
    desc: '展示知识库的建设与维护，支持文字、图片、文件等多模态提问，结合主体画像与相关政策生成个性化答复。',
    tag: '企业端',
    action: '进入智能问答',
    to: '/demo/qa',
    icon: <QuestionCircleOutlined />,
    points: ['知识库建设与维护', '文字/图片/文件提问', '个性化答复'],
  },
]

/** 监管端：市场监管部门（独立系统，场景三、四） */
const SCENES_GOV = [
  {
    title: '场景三 · 分级分类监管',
    desc: '依据信用等级、风险等级、行业、辖区等特定条件，对经营主体分级分类并查询监管结果，可派生核查任务形成闭环。',
    tag: '监管端',
    action: '进入监管端 · 分级分类监管',
    to: '/gov/supervision',
    icon: <SafetyCertificateOutlined />,
    points: ['特定条件分级分类', '结果查询与溯源', '核查任务派生'],
  },
  {
    title: '场景四 · 报告自动生成',
    desc: '按各类信用等级、区域层级与统计期间，自动生成区域分析报告，支持段落重生成与导出。',
    tag: '监管端',
    action: '进入监管端 · 报告自动生成',
    to: '/gov/reports',
    icon: <FileDoneOutlined />,
    points: ['按等级/层级生成', '多类分析报告', '在线预览与导出'],
  },
]

const EXT_SCENES = [
  ['intake', '数据归集与语义解析台'],
  ['anomaly', '异常识别与归因'],
  ['templates', '模板与规则版本治理'],
  ['content', '内容生成工作台'],
  ['analysis', '监管分析与任务分配'],
  ['bigscreen', '大屏智能可视化适配'],
]

export default function DemoIndex() {
  const nav = useNavigate()

  const open = (key) => {
    if (key === 'filling') nav('/demo/filling')
    else if (key === 'qa') nav('/demo/qa')
    else if (key === 'group') nav('/demo/group')
    else message.info('演示环境已开放「年度报告填写」「集团成员信息填报」「填表须知」入口')
  }

  return (
    <GovShell
      subtitle="经营主体年报填报 · 智能填报与智能问答演示"
      extraRight={
        <>
          <button className="gov-logout" type="button" onClick={() => nav('/gov')}>
            <SafetyCertificateOutlined /> 监管端系统
          </button>
          <button className="gov-logout" type="button" onClick={() => nav('/')}>
            <SettingOutlined /> 管理控制台
          </button>
        </>
      }
    >
      <div className="gov-card">
        {/* 业务功能图标区 */}
        <GovIconGrid
          columns={7}
          items={FUNC_ICONS.map((it) => ({
            ...it,
            onClick: () => open(it.key),
            title: it.key === 'other' ? '演示环境暂未开放' : '点击进入演示',
          }))}
        />

        {/* 年度报告管理表格 */}
        <GovSectionTitle
          extra="状态为「已公示」即代表完成该年度年报，公示日期后 2~3 日会自动在公示系统公示。咨询热线：0735-12345"
        >
          年度报告管理
        </GovSectionTitle>
        <div className="gov-table-wrap">
          <table className="gov-table">
            <thead>
              <tr>
                <th style={{ width: '7%' }}>序号</th>
                <th style={{ width: '23%' }}>报告年份</th>
                <th style={{ width: '20%' }}>最后修改日期</th>
                <th style={{ width: '12%' }}>状态</th>
                <th style={{ width: '20%' }}>公示日期</th>
                <th style={{ width: '18%' }}>操作</th>
              </tr>
            </thead>
            <tbody>
              {REPORTS.map((r) => (
                <tr key={r.no}>
                  <td className="gov-center">{r.no}</td>
                  <td>{r.year}</td>
                  <td>{r.modified}</td>
                  <td>已公示</td>
                  <td>{r.date}</td>
                  <td><a onClick={() => nav('/demo/filling')}>查看或打印</a></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* 演示场景入口：严格对照评分项四场景，企业端 / 监管端分开 */}
        <GovSectionTitle extra="对应评分项：系统功能模块演示（20 分）">演示场景 · 企业端（经营主体自助）</GovSectionTitle>
        <div className="demo-notice">
          演示内容按评分项组织：场景一 智能填报、场景二 智能问答属企业端；场景三 分级分类监管、场景四 报告自动生成为面向市场监管人员的独立系统（监管端）。
        </div>
        <div className="gov-scene-grid">
          {SCENES_ENTERPRISE.map((s) => (
            <div key={s.title} className="gov-scene-card" onClick={() => nav(s.to)}>
              <div className="gov-scene-head">
                <span className="gov-tag gold">{s.tag}</span>
                <span className="gov-scene-icon">{s.icon}</span>
              </div>
              <h3>{s.title}</h3>
              <p>{s.desc}</p>
              <div className="demo-points">
                {s.points.map(p => <span key={p}>{p}</span>)}
              </div>
              <span className="gov-scene-go">{s.action} <ArrowRightOutlined /></span>
            </div>
          ))}
        </div>

        <GovSectionTitle extra="监管端为独立系统，菜单与企业端完全隔离">演示场景 · 监管端（市场监管部门）</GovSectionTitle>
        <div className="gov-scene-grid">
          {SCENES_GOV.map((s) => (
            <div key={s.title} className="gov-scene-card" onClick={() => nav(s.to)}>
              <div className="gov-scene-head">
                <span className="gov-tag gold">{s.tag}</span>
                <span className="gov-scene-icon">{s.icon}</span>
              </div>
              <h3>{s.title}</h3>
              <p>{s.desc}</p>
              <div className="demo-points">
                {s.points.map(p => <span key={p}>{p}</span>)}
              </div>
              <span className="gov-scene-go">{s.action} <ArrowRightOutlined /></span>
            </div>
          ))}
        </div>

        <GovSectionTitle extra="不计入场景分项，视频穿插镜头">融合与扩展演示</GovSectionTitle>
        <div className="gov-scene-grid">
          <div className="gov-scene-card" onClick={() => nav('/demo/fusion')}>
            <div className="gov-scene-head">
              <span className="gov-tag">融合</span>
              <span className="gov-scene-icon"><SwapOutlined /></span>
            </div>
            <h3>边问边填（融合场景）</h3>
            <p>向导、问答、税务社保取数同屏联动；接口超时可降级，答复可回填表单并留痕。</p>
            <span className="gov-scene-go">进入融合演示 <ArrowRightOutlined /></span>
          </div>
          <div className="gov-scene-card" onClick={() => nav('/demo/group')}>
            <div className="gov-scene-head">
              <span className="gov-tag">集团</span>
              <span className="gov-scene-icon"><ApartmentOutlined /></span>
            </div>
            <h3>集团化申报</h3>
            <p>总部统一管理 + 成员独立填报；批量申报、共性字段复用、合并指标与异常联动。</p>
            <span className="gov-scene-go">进入集团化申报 <ArrowRightOutlined /></span>
          </div>
          <div className="gov-scene-card" onClick={() => nav('/demo/mobile')}>
            <div className="gov-scene-head">
              <span className="gov-tag">移动端</span>
              <span className="gov-scene-icon"><MobileOutlined /></span>
            </div>
            <h3>精准化提醒推送</h3>
            <p>微信服务号 / 短信 / APP 多渠道提醒；节点化推送、未报催办、异常预警一体。</p>
            <span className="gov-scene-go">查看移动端提醒 <ArrowRightOutlined /></span>
          </div>
        </div>

        <GovSectionTitle>扩展演示入口（视频穿插镜头，不计入场景分项）</GovSectionTitle>
        <div className="gov-scene-grid">
          {EXT_SCENES.map(([key, name]) => (
            <div key={key} className="gov-scene-card" onClick={() => nav(`/demo/ext/${key}`)}>
              <div className="gov-scene-head"><span className="gov-tag">扩展</span></div>
              <h3>{name}</h3>
              <p>承载标书既有二级功能，使用同一套演示数据口径。</p>
              <span className="gov-scene-go">进入扩展演示 <ArrowRightOutlined /></span>
            </div>
          ))}
        </div>
      </div>
    </GovShell>
  )
}
