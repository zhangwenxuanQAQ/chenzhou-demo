import React from 'react'
import { useNavigate } from 'react-router-dom'
import { Tag } from 'antd'
import { LeftOutlined, FileTextOutlined } from '@ant-design/icons'
import { useAuth } from '../../context'
import GovShell, { GovSectionTitle } from './GovShell'
import { ENTERPRISE_TYPES, typeLabelOf } from '../../data/enterpriseUsers'
import { FORM_META, TYPE_GROUP_RULES, EXTRA_RULES, GROUPS } from '../../data/marketSupervisionForm'
import './NoticePage.css'

const ADVICE_FLOWS = [
  {
    title: '流程一 · 根据登录企业类型判断填报表单',
    desc: '根据经营主体所属类型，自动加载对应类型的子表单（共 8 类）。',
  },
  {
    title: '流程二 · 大型企业附加填报',
    desc: '大型企业还需填报逾期尚未支付中小企业款项相关信息。',
  },
  {
    title: '流程三 · 许可证信息自动关联',
    desc: '年报预检自动关联疫苗生产许可证、特种设备生产许可证、充装单位许可证信息，企业确认后公示。',
  },
  {
    title: '流程四 · 工业产品生产许可证自查',
    desc: '工业产品生产许可证获证企业需填报年度自查报告。',
  },
]

export default function NoticePage() {
  const nav = useNavigate()
  const { user } = useAuth()
  const companyType = user?.companyTypeKey || user?.company_type || 'private_company'
  const typeLabel = typeLabelOf(companyType)
  const myRules = TYPE_GROUP_RULES[companyType] || TYPE_GROUP_RULES.private_company
  const groupMap = Object.fromEntries(GROUPS.map(g => [g.id, g]))

  return (
    <GovShell
      title="郴州市经营主体AI年报服务平台"
      titleSub=""
      englishTitle="Chenzhou Business Entity AI Annual Report Service Platform"
      user={user}
    >
      <div className="gov-card notice-page">
        <div className="notice-page-head">
          <h2><FileTextOutlined /> 企业数据填报"一件事"用户须知及智能导办</h2>
          <button className="gov-btn gov-btn-plain" onClick={() => nav('/u/home')}>
            <LeftOutlined /> 返回主页
          </button>
        </div>

        <GovSectionTitle>用户须知</GovSectionTitle>
        <div className="notice-list">
          {FORM_META.notice.map((text, i) => (
            <div className="notice-item" key={i}>
              <b>{i + 1}、</b><span>{text}</span>
            </div>
          ))}
        </div>

        <GovSectionTitle>用户协议</GovSectionTitle>
        <div className="notice-agreement">
          为了您方便填写，办理业务过程中会读取您的相关信息，请务必确认信息的准确性！请授权我们在业务办理过程中可以使用您的信息！
        </div>

        <GovSectionTitle>智能导办流程</GovSectionTitle>
        <div className="advice-flow-grid">
          {ADVICE_FLOWS.map(f => (
            <div className="advice-flow-card" key={f.title}>
              <h4>{f.title}</h4>
              <p>{f.desc}</p>
            </div>
          ))}
        </div>

        <GovSectionTitle extra={`当前登录主体类型：${typeLabel}`}>
          8 类经营主体 → 应填子表单对照
        </GovSectionTitle>
        <div className="gov-table-wrap">
          <table className="gov-table">
            <thead>
              <tr>
                <th style={{ width: '6%' }}>序号</th>
                <th style={{ width: '18%' }}>企业类型</th>
                <th>应填子表单</th>
              </tr>
            </thead>
            <tbody>
              {ENTERPRISE_TYPES.map(t => {
                const rules = TYPE_GROUP_RULES[t.key] || []
                return (
                  <tr key={t.key} className={t.key === companyType ? 'notice-my-row' : ''}>
                    <td className="gov-center">{t.code}</td>
                    <td>
                      {t.label}
                      {t.key === companyType && <Tag className="gov-tag gold" style={{ marginLeft: 6 }}>当前</Tag>}
                    </td>
                    <td>{rules.map(r => groupMap[r.id]?.name || r.id).join('、')}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>

        <GovSectionTitle>附加触发规则</GovSectionTitle>
        <div className="gov-table-wrap">
          <table className="gov-table">
            <thead>
              <tr>
                <th style={{ width: '26%' }}>触发条件</th>
                <th>需补充填报的内容</th>
              </tr>
            </thead>
            <tbody>
              {EXTRA_RULES.map(r => (
                <tr key={r.id}>
                  <td>{r.label}</td>
                  <td>{r.desc}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <GovSectionTitle extra="按当前企业类型展开">
          本单位需填分组明细
        </GovSectionTitle>
        <div className="gov-table-wrap">
          <table className="gov-table">
            <thead>
              <tr>
                <th style={{ width: '8%' }}>序号</th>
                <th style={{ width: '40%' }}>分组名称</th>
                <th style={{ width: '14%' }}>填报要求</th>
                <th>信息项数</th>
              </tr>
            </thead>
            <tbody>
              {myRules.map((r, i) => (
                <tr key={r.id}>
                  <td className="gov-center">{i + 1}</td>
                  <td>{groupMap[r.id]?.name || r.id}</td>
                  <td>{r.mode === 'optional' ? '可选填' : '必填'}</td>
                  <td className="gov-center">{groupMap[r.id]?.fields.length || 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </GovShell>
  )
}
