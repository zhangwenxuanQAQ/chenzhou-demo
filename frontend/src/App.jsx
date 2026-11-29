import React from 'react'
import { Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { message } from 'antd'
import Layout from './components/Layout'
import { useTabContext, useAuth } from './context'
import LoginPage from './pages/Login'
import Dashboard from './pages/Dashboard'
import UserPage from './pages/UserPage'
import RolePage from './pages/RolePage'
import AgentPage from './pages/AgentPage'
import AgentDetailPage from './pages/AgentDetailPage'
import ModelPage from './pages/ModelPage'
import BotPage from './pages/BotPage'
import FormManage from './pages/FormManage'
import FillingPage from './pages/FillingPage'
import QaPage from './pages/QaPage'
import KbPage from './pages/KbPage'
import DemoIndex from './pages/demo/DemoIndex'
import FillingDemo from './pages/demo/FillingDemo'
import QaDemo from './pages/demo/QaDemo'
import QaPortal from './pages/demo/QaPortal'
import MyProfilePage from './pages/MyProfilePage'
import HistoryRecordsPage from './pages/HistoryRecordsPage'
import UserLogin from './pages/demo/UserLogin'
import UserHome from './pages/demo/UserHome'
import NoticePage from './pages/demo/NoticePage'
import NoticeGate from './pages/demo/NoticeGate'
import AnnualReportForm from './pages/demo/AnnualReportForm'
import AnnualReportList from './pages/demo/AnnualReportList'
import SupervisionPage from './pages/supervision/SupervisionPage'
import ReportCenterPage from './pages/reports/ReportCenterPage'
import GovHome from './pages/gov/GovHome'
import BigscreenPage from './pages/gov/BigscreenPage'
import SystemLogsPage from './pages/system/SystemLogsPage'
import SystemConfigPage from './pages/system/SystemConfigPage'
import SystemSecurityPage from './pages/system/SystemSecurityPage'
import GroupPage from './pages/group/GroupPage'
import MobileNoticePage from './pages/mobile/MobileNoticePage'
import FusionPage from './pages/fusion/FusionPage'
import ExtensionPage from './pages/extensions/ExtensionPage'

/** 全屏大屏返回：HashRouter 下直接改 hash 即可 */
const backTo = (path) => { window.location.hash = `#${path}` }

const EXT_PAGES = ['intake', 'anomaly', 'templates', 'content', 'analysis', 'bigscreen']
const USER_EXT_ROUTES = Object.fromEntries(EXT_PAGES.map(p => [`/u/ext/${p}`, <ExtensionPage key={`u-${p}`} page={p} standalone />]))
const DEMO_EXT_ROUTES = Object.fromEntries(EXT_PAGES.map(p => [`/demo/ext/${p}`, <ExtensionPage key={`d-${p}`} page={p} standalone />]))
const ADMIN_EXT_ROUTES = Object.fromEntries(EXT_PAGES.map(p => [`/ext/${p}`, <ExtensionPage key={`a-${p}`} page={p} />]))

/** 对外演示登录页 /login；管理控制台登录页 /system/login */
const PUBLIC_LOGIN = '/login'
const SYSTEM_LOGIN = '/system/login'

/** 用户端门户页面：全部需要登录，且统一经过「登录后强制填报须知」门禁 */
const USER_PORTAL_ROUTES = {
  '/u/home': <UserHome />,
  '/u/notice': <NoticePage />,
  '/u/qa': <QaPortal />,
  '/u/reports': <AnnualReportList />,
  '/u/filling': <AnnualReportForm />,
  '/u/fusion': <FusionPage standalone />,
  '/u/group': <GroupPage standalone />,
  ...USER_EXT_ROUTES,
}

/** 监管端（市场监管部门独立系统）：与企业端菜单隔离，只挂分级分类监管 + 报告自动生成 */
const GOV_ROUTES = {
  '/gov': <GovHome />,
  '/gov/supervision': <SupervisionPage standalone rail="gov" />,
  '/gov/reports': <ReportCenterPage standalone rail="gov" />,
  '/gov/bigscreen': <BigscreenPage onBack={() => backTo('/gov')} />,
}

function App() {
  const { user, isAuthenticated } = useAuth()
  const location = useLocation()
  const path = location.pathname

  // ── 对外演示登录页 /login；管理控制台登录页 /system/login ──
  if (path === PUBLIC_LOGIN) {
    // 已登录（管理端或用户端）则直接进入对应首页
    if (isAuthenticated && user?.role === 'admin') return <Navigate to="/" replace />
    if (isAuthenticated) return <Navigate to="/u/home" replace />
    return <UserLogin />
  }
  if (path === '/u/login') {
    return <Navigate to={PUBLIC_LOGIN} replace />
  }

  // ── 管理控制台登录页 ──
  if (path === SYSTEM_LOGIN) {
    return isAuthenticated ? <Navigate to="/" replace /> : <LoginPage />
  }

  // ── 用户端（经营主体门户）：必须登录 + 强制填报须知 ──
  if (USER_PORTAL_ROUTES[path]) {
    return isAuthenticated
      ? <NoticeGate>{USER_PORTAL_ROUTES[path]}</NoticeGate>
      : <Navigate to={PUBLIC_LOGIN} replace />
  }

  // ── 监管端（另一个系统）：需登录，但不受「填报须知」门禁约束 ──
  if (GOV_ROUTES[path]) {
    return isAuthenticated ? GOV_ROUTES[path] : <Navigate to={PUBLIC_LOGIN} replace />
  }
  // 老链接兼容：企业端已不再提供这两项，统一转到监管端
  if (path === '/u/supervision') return <Navigate to="/gov/supervision" replace />
  if (path === '/u/report-center') return <Navigate to="/gov/reports" replace />

  // 演示中心及演示子页：保持免登录独立门户风格页
  if (path === '/demo') return <DemoIndex />
  if (path === '/demo/filling') return <FillingDemo />
  if (path === '/demo/qa') return <QaDemo />
  if (path === '/demo/fusion') return <FusionPage standalone />
  if (path === '/demo/supervision') return <SupervisionPage standalone rail="gov" />
  if (path === '/demo/report') return <ReportCenterPage standalone rail="gov" />
  if (path === '/demo/bigscreen') return <BigscreenPage onBack={() => backTo('/demo')} />
  if (path === '/demo/group') return <GroupPage standalone />
  if (path === '/demo/mobile') return <MobileNoticePage />
  if (DEMO_EXT_ROUTES[path]) return DEMO_EXT_ROUTES[path]

  // 决策大屏：全屏独立页，不进后台 Layout
  if (path === '/bigscreen') {
    return isAuthenticated
      ? <BigscreenPage onBack={() => backTo('/')} />
      : <Navigate to={SYSTEM_LOGIN} replace />
  }

  // ── 未登录跳转 ──
  // 根路径默认进入对外演示登录页；管理控制台路径则进入管理端登录页
  if (!isAuthenticated) {
    const systemPaths = ['/filling', '/qa', '/users', '/roles', '/agents', '/models',
      '/bots', '/forms', '/kb', '/users/mine', '/users/records',
      '/supervision', '/reports', '/fusion', '/bigscreen', ...Object.keys(ADMIN_EXT_ROUTES)]
    const isSystemPath = systemPaths.includes(path) || path.startsWith('/agents/') || path.startsWith('/system')
    return <Navigate to={isSystemPath ? SYSTEM_LOGIN : PUBLIC_LOGIN} replace />
  }

  const routeMap = {
    '/': <Dashboard />,
    '/filling': <FillingPage />,
    '/qa': <QaPage />,
    '/users': <UserPage />,
    '/roles': <RolePage />,
    '/users/mine': <MyProfilePage />,
    '/users/records': <HistoryRecordsPage />,
    '/agents': <AgentPage />,
    '/models': <ModelPage />,
    '/bots': <BotPage />,
    '/forms': <FormManage />,
    '/kb': <KbPage />,
    '/supervision': <SupervisionPage />,
    '/reports': <ReportCenterPage />,
    '/fusion': <FusionPage />,
    '/system/logs': <SystemLogsPage />,
    '/system/config': <SystemConfigPage />,
    '/system/security': <SystemSecurityPage />,
    ...ADMIN_EXT_ROUTES,
  }

  // 智能体详情页（/agents/:name）
  const agentDetailMatch = path.match(/^\/agents\/([^\/]+)\/?$/)
  const page = agentDetailMatch
    ? <AgentDetailPage />
    : (routeMap[path] || <Navigate to="/" replace />)

  return (
    <Layout>
      {page}
    </Layout>
  )
}

export default App
