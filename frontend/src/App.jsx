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
import FusionPage from './pages/fusion/FusionPage'
import ExtensionPage from './pages/extensions/ExtensionPage'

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
  '/u/supervision': <SupervisionPage standalone />,
  '/u/report-center': <ReportCenterPage standalone />,
  ...USER_EXT_ROUTES,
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

  // 演示中心及演示子页：保持免登录独立门户风格页
  if (path === '/demo') return <DemoIndex />
  if (path === '/demo/filling') return <FillingDemo />
  if (path === '/demo/qa') return <QaDemo />
  if (path === '/demo/fusion') return <FusionPage standalone />
  if (path === '/demo/supervision') return <SupervisionPage standalone />
  if (path === '/demo/report') return <ReportCenterPage standalone />
  if (DEMO_EXT_ROUTES[path]) return DEMO_EXT_ROUTES[path]

  // ── 未登录跳转 ──
  // 根路径默认进入对外演示登录页；管理控制台路径则进入管理端登录页
  if (!isAuthenticated) {
    const systemPaths = ['/filling', '/qa', '/users', '/roles', '/agents', '/models',
      '/bots', '/forms', '/kb', '/users/mine', '/users/records',
      '/supervision', '/reports', '/fusion', ...Object.keys(ADMIN_EXT_ROUTES)]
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
