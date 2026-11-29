import React from 'react'
import { useNavigate } from 'react-router-dom'
import { message } from 'antd'
import {
  FormOutlined, FileAddOutlined, SafetyCertificateOutlined,
  FileProtectOutlined, FileDoneOutlined, TeamOutlined, AuditOutlined,
  CheckCircleOutlined, SwapOutlined, MinusCircleOutlined,
  QuestionCircleOutlined, RocketOutlined, ArrowRightOutlined,
  SettingOutlined,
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
  { label: '集团成员信息填报',   icon: <TeamOutlined />,              key: 'other' },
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

const SCENES = [
  {
    title: '场景一 · 智能填报演示',
    desc: '营业执照 OCR 识别 + 工商在线数据联动 + 财务数据自动带入 + 信用核查，体验 158 项长表单一键填报。',
    tag: 'AI 填报',
    action: '进入智能填报演示',
    to: '/demo/filling',
    icon: <RocketOutlined />,
  },
  {
    title: '场景二 · 智能问答演示',
    desc: '接入机器人「小郴」，基于知识库 + 工商在线 + 信用库三类数据源，用自然语言咨询年报填报问题。',
    tag: 'AI 问答',
    action: '进入智能问答演示',
    to: '/demo/qa',
    icon: <QuestionCircleOutlined />,
  },
  {
    title: '融合场景 · 边问边填',
    desc: '向导、问答、税务社保取数同屏联动；接口超时可降级，答复可回填并留痕。',
    tag: '不计分项',
    action: '进入融合演示',
    to: '/demo/fusion',
    icon: <SwapOutlined />,
  },
  {
    title: '场景三 · 分级分类监管',
    desc: '按信用等级、异常率与行业风险查询，生成核查任务并录入结果形成闭环。',
    tag: '监管演示',
    action: '进入监管演示',
    to: '/demo/supervision',
    icon: <SafetyCertificateOutlined />,
  },
  {
    title: '场景四 · 报告自动生成',
    desc: '四类模板按层级与期间生成报告，支持段落重生成与 Word/PDF 导出。',
    tag: '报告演示',
    action: '进入报告演示',
    to: '/demo/report',
    icon: <FileDoneOutlined />,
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
    else message.info('演示环境仅开放「年度报告填写」与「填表须知」入口，敬请期待')
  }

  return (
    <GovShell
      subtitle="经营主体年报填报 · 智能填报与智能问答演示"
      extraRight={
        <button className="gov-logout" type="button" onClick={() => nav('/')}>
          <SettingOutlined /> 管理控制台
        </button>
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

        {/* 演示场景入口 */}
        <GovSectionTitle>演示场景入口（本平台演示专用）</GovSectionTitle>
        <div className="gov-scene-grid">
          {SCENES.map((s) => (
            <div key={s.title} className="gov-scene-card" onClick={() => nav(s.to)}>
              <div className="gov-scene-head">
                <span className="gov-tag gold">{s.tag}</span>
                <span className="gov-scene-icon">{s.icon}</span>
              </div>
              <h3>{s.title}</h3>
              <p>{s.desc}</p>
              <span className="gov-scene-go">{s.action} <ArrowRightOutlined /></span>
            </div>
          ))}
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
