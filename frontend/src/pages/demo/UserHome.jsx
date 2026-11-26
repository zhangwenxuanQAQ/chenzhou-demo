import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Tag, Button } from 'antd'
import {
  FormOutlined, QuestionCircleOutlined, BookOutlined, ArrowRightOutlined,
} from '@ant-design/icons'
import { useAuth } from '../../context'
import GovShell, { GovSectionTitle } from './GovShell'
import { typeLabelOf } from '../../data/enterpriseUsers'
import { groupsForType, FORM_META } from '../../data/marketSupervisionForm'
import { noticeConfirmedKey } from '../../data/fillingNotice'
import NoticeModal from './NoticeModal'
import './UserHome.css'

const FEATURES = [
  {
    key: 'filling',
    title: '年度报告填写',
    desc: '创建并管理年度报告，按企业类型自动加载需填报的信息项。',
    icon: <FormOutlined />,
    to: '/u/reports',
    tag: '在线填报',
  },
  {
    key: 'qa',
    title: '智能问答',
    desc: '自然语言咨询年报政策、字段口径与填报要求，随问随答。',
    icon: <QuestionCircleOutlined />,
    to: '/u/qa',
    tag: 'AI 助手',
  },
  {
    key: 'notice',
    title: '填报须知',
    desc: '查看年报填报时限、责任声明、智能导办与需提交的附加信息。',
    icon: <BookOutlined />,
    tag: '办事指南',
  },
]

export default function UserHome() {
  const nav = useNavigate()
  const { user, logout } = useAuth()
  const displayName = user?.display_name || user?.username || '经营主体'
  const username = user?.username || 'default'
  const companyType = user?.companyTypeKey || user?.company_type || 'private_company'
  const typeLabel = typeLabelOf(companyType)

  // 首次登录强制阅读填报须知；确认后按用户维度记住状态
  const needRead = !localStorage.getItem(noticeConfirmedKey(username))
  const [noticeOpen, setNoticeOpen] = useState(needRead)
  const [firstTime, setFirstTime] = useState(needRead)

  const handleNoticeConfirm = () => {
    localStorage.setItem(noticeConfirmedKey(username), '1')
    setNoticeOpen(false)
    setFirstTime(false)
  }

  // 按当前登录企业类型计算需填信息项（含可选填项）
  const groups = groupsForType(companyType, { extraIds: [] })
  const fieldCount = groups.reduce((n, g) => n + g.fields.length, 0)

  const handleLogout = () => {
    logout()
    nav('/login')
  }

  const handleFeature = (f) => {
    if (f.key === 'notice') {
      setFirstTime(false)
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

        {/* 顶部功能：年度报告填写 / 智能问答 / 填报须知 */}
        <GovSectionTitle>办事功能</GovSectionTitle>
        <div className="u-feature-grid">
          {FEATURES.map(f => (
            <div key={f.key} className="u-feature-card" onClick={() => handleFeature(f)}>
              <div className="u-feature-card-top">
                <span className="u-feature-icon">{f.icon}</span>
                <Tag className="gov-tag">{f.tag}</Tag>
              </div>
              <h3>{f.title}</h3>
              <p>{f.desc}</p>
              <span className="u-feature-go">立即进入 <ArrowRightOutlined /></span>
            </div>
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

      <NoticeModal
        open={noticeOpen}
        firstTime={firstTime}
        onConfirm={handleNoticeConfirm}
        onCancel={() => setNoticeOpen(false)}
      />
    </GovShell>
  )
}
