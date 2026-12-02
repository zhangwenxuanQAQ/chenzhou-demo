import React from 'react'
import { useAuth } from '../../context'
import GovShell from './GovShell'
import NoticeModal from './NoticeModal'

/**
 * 用户端全局门禁：登录会话内未确认《填写须知》前，不渲染任何功能页面。
 *
 * - 状态来自 AuthContext 的会话级 noticeConfirmed，登录/登出时必然重置；
 * - 直接访问 /u/reports、/u/filling 等深层链接同样会被拦截；
 * - 未确认时不渲染 children，避免页面在后台拉取报告/历史填报数据；
 * - 管理端角色（admin）不受限制。
 */
export default function NoticeGate({ children }) {
  const { isAuthenticated, user, noticeConfirmed, confirmNotice } = useAuth()
  const isDemoUser = isAuthenticated && String(user?.role || '').toLowerCase() !== 'admin'
  const blocked = isDemoUser && !noticeConfirmed

  if (!blocked) return children

  return (
    <>
      <GovShell
        title="郴州市经营主体AI年报服务平台"
        titleSub=""
        englishTitle="Chenzhou Business Entity AI Annual Report Service Platform"
        user={user}
      >
        <div className="gov-card" style={{ maxWidth: 760, margin: '36px auto', padding: '24px 28px' }}>
          <h2 style={{ margin: '0 0 12px', color: '#7a5a12', fontSize: 20 }}>请先阅读《填写须知》</h2>
          <p style={{ margin: 0, color: '#666', lineHeight: 1.9, fontSize: 13 }}>
            为保障年度报告信息真实、准确、完整，本次登录需完整阅读并确认填报须知后，
            方可使用年度报告填写、智能问答等办事功能。请滚动阅读至文末并勾选确认。
          </p>
        </div>
      </GovShell>

      <NoticeModal
        open
        firstTime
        onConfirm={confirmNotice}
        onCancel={() => {}}
      />
    </>
  )
}
