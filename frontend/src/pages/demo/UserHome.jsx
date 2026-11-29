import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Tag, Button } from 'antd'
import {
  FormOutlined, QuestionCircleOutlined, BookOutlined, ArrowRightOutlined,
  SwapOutlined, AppstoreOutlined,
} from '@ant-design/icons'
import { useAuth } from '../../context'
import GovShell, { GovSectionTitle } from './GovShell'
import { typeLabelOf } from '../../data/enterpriseUsers'
import { groupsForType, FORM_META } from '../../data/marketSupervisionForm'
import NoticeModal from './NoticeModal'
import QaFloatBall from './QaFloatBall'
import './UserHome.css'

/**
 * 企业端只面向经营主体：智能填报 + 智能问答为主。
 * 分级分类监管、报告自动生成属监管端系统（/gov），不在此菜单出现。
 */
const PRIMARY_FEATURES = [
  {
    key: 'filling',
    title: '智能填报',
    desc: '核验主体身份后自动归集部门数据，与年报字段智能匹配，已有数据自动带出，一键生成填报结果。',
    icon: <FormOutlined />,
    to: '/u/reports',
    tag: '场景一',
    points: ['身份核验', '数据自动归集', '字段智能匹配'],
  },
  {
    key: 'qa',
    title: '智能问答',
    desc: '基于年报知识库，支持文字、图片、文件提问，结合主体画像给出个性化答复并附政策依据。',
    icon: <QuestionCircleOutlined />,
    to: '/u/qa',
    tag: '场景二',
    points: ['知识库问答', '多模态提问', '个性化答复'],
  },
]

const AUX_FEATURES = [
  { key: 'notice', title: '填报须知', icon: <BookOutlined /> },
  { key: 'fusion', title: '边问边填', icon: <SwapOutlined />, to: '/u/fusion' },
  { key: 'extensions', title: '扩展演示', icon: <AppstoreOutlined />, to: '/u/ext/intake' },
]

export default function UserHome() {
  const nav = useNavigate()
  const { user, logout } = useAuth()
  const displayName = user?.display_name || user?.username || '经营主体'
  const companyType = user?.companyTypeKey || user?.company_type || 'private_company'
  const typeLabel = typeLabelOf(companyType)

  // 登录后的「强制须知」已由 App.jsx 的 NoticeGate 在会话级统一处理，
  // 这里只保留功能卡入口的「随时查看」弹窗（可自由关闭）。
  const [noticeOpen, setNoticeOpen] = useState(false)

  // 按当前登录企业类型计算需填信息项（含可选填项）
  const groups = groupsForType(companyType, { extraIds: [] })
  const fieldCount = groups.reduce((n, g) => n + g.fields.length, 0)

  const handleLogout = () => {
    logout()
    nav('/login')
  }

  const handleFeature = (f) => {
    if (f.key === 'notice') {
      setNoticeOpen(true)
      return
    }
    nav(f.to)
  }

  return (
    <GovShell
      title="郴州AI年报平台"
      titleSub=""
      englishTitle="Chenzhou AI Annual Report Platform"
      user={{ ...user, display_name: displayName }}
      onLogout={handleLogout}
    >
      <div className="gov-card u-home-gov">
        {/* 主体信息卡 */}
        <div className="u-enterprise-info">
          <div className="u-enterprise-info-head">
            <h2>{displayName}</h2>
            <span className="gov-tag gold">普通用户</span>
            <span className="gov-tag">{typeLabel}</span>
          </div>
          <div className="u-enterprise-grid">
            <div><i>统一社会信用代码</i><b>{user?.unifiedCreditCode || user?.username || '—'}</b></div>
            <div><i>注册号</i><b>{user?.regNo || '—'}</b></div>
            <div><i>法定代表人/经营者</i><b>{user?.legalPerson || '—'}</b></div>
            <div><i>企业类型</i><b>{user?.companyTypeDetail || typeLabel}</b></div>
            <div><i>注册资本/资金数额</i><b>{user?.registeredCapital || '—'}</b></div>
            <div><i>成立日期</i><b>{user?.establishedDate || '—'}</b></div>
            <div><i>联系电话</i><b>{user?.businessPhone || user?.phone || '—'}</b></div>
            <div><i>通讯地址</i><b>{user?.businessAddress || '—'}</b></div>
          </div>
        </div>

        {/* 主功能：智能填报 / 智能问答 */}
        <GovSectionTitle extra="面向经营主体，两项主功能">核心服务</GovSectionTitle>
        <div className="u-feature-grid u-feature-grid-main">
          {PRIMARY_FEATURES.map(f => (
            <div key={f.key} className="u-feature-card" onClick={() => handleFeature(f)}>
              <div className="u-feature-card-top">
                <span className="u-feature-icon">{f.icon}</span>
                <Tag className="gov-tag">{f.tag}</Tag>
              </div>
              <h3>{f.title}</h3>
              <p>{f.desc}</p>
              <div className="u-feature-points">
                {f.points.map(p => <span key={p}>{p}</span>)}
              </div>
              <span className="u-feature-go">立即进入 <ArrowRightOutlined /></span>
            </div>
          ))}
        </div>

        {/* 辅助入口：填报须知 / 边问边填 / 扩展演示 */}
        <div className="u-aux-links">
          {AUX_FEATURES.map(f => (
            <button key={f.key} type="button" className="u-aux-link" onClick={() => handleFeature(f)}>
              <span className="u-aux-icon">{f.icon}</span>
              <span>{f.title}</span>
              <ArrowRightOutlined className="u-aux-arrow" />
            </button>
          ))}
        </div>

        {/* 本单位应填信息项概览（按企业类型适配） */}
        <GovSectionTitle
          extra={`当前主体类型：${typeLabel} · 需填 ${groups.length} 个分组 / ${fieldCount} 项信息`}
        >
          本单位年报信息项（按企业类型自动适配）
        </GovSectionTitle>
        <div className="gov-table-wrap">
          <table className="gov-table">
            <thead>
              <tr>
                <th style={{ width: '8%' }}>序号</th>
                <th style={{ width: '30%' }}>信息项分组</th>
                <th style={{ width: '14%' }}>填报要求</th>
                <th style={{ width: '14%' }}>信息项数</th>
                <th>触发条件</th>
              </tr>
            </thead>
            <tbody>
              {groups.map((g, i) => (
                <tr key={g.id}>
                  <td className="gov-center">{i + 1}</td>
                  <td>{g.name}</td>
                  <td>{g.mode === 'optional' ? '可选填' : '必填'}</td>
                  <td className="gov-center">{g.fields.length}</td>
                  <td>{g.triggerLabel || g.trigger?.label || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* 年度报告管理入口 */}
        <GovSectionTitle extra={FORM_META.reportPeriod}>年度报告管理</GovSectionTitle>
        <div className="u-report-entry">
          <span>已创建的年度报告、填报进度与公示状态，请进入年度报告主页查看。</span>
          <Button type="primary" className="gov-btn" onClick={() => nav('/u/reports')}>
            进入年度报告主页 <ArrowRightOutlined />
          </Button>
        </div>
      </div>

      {/* 随时查看填报须知（非强制） */}
      <NoticeModal
        open={noticeOpen}
        firstTime={false}
        onConfirm={() => setNoticeOpen(false)}
        onCancel={() => setNoticeOpen(false)}
      />

      {/* 右下角可拖拽智能问答悬浮球 */}
      <QaFloatBall />
    </GovShell>
  )
}
