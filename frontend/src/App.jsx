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
import AnnualReportForm from './pages/demo/AnnualReportForm'
import AnnualReportList from './pages/demo/AnnualReportList'

/** 对外演示登录页 /login；管理控制台登录页 /system/login */
const PUBLIC_LOGIN = '/login'
const SYSTEM_LOGIN = '/system/login'

function App() {
  const { user, isAuthenticated } = useAuth()
  const location = useLocation()
  const path = location.pathname

  // ── 对外演示门户：独立政府风格外壳，免管理台 Layout ──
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

  // 用户端（经营主体门户）—— 必须登录
  if (path === '/u/home') {
    return isAuthenticated ? <UserHome /> : <Navigate to={PUBLIC_LOGIN} replace />
  }
  if (path === '/u/notice') {
    return isAuthenticated ? <NoticePage /> : <Navigate to={PUBLIC_LOGIN} replace />
  }
  if (path === '/u/qa') {
    return isAuthenticated ? <QaPortal /> : <Navigate to={PUBLIC_LOGIN} replace />
  }
  if (path === '/u/reports') {
    return isAuthenticated ? <AnnualReportList /> : <Navigate to={PUBLIC_LOGIN} replace />
  }
  if (path === '/u/filling') {
    return isAuthenticated ? <AnnualReportForm /> : <Navigate to={PUBLIC_LOGIN} replace />
  }

  // 演示中心及演示子页：保持免登录独立门户风格页
  if (path === '/demo') return <DemoIndex />
  if (path === '/demo/filling') return <FillingDemo />
  if (path === '/demo/qa') return <QaDemo />

  // ── 未登录跳转 ──
  // 根路径默认进入对外演示登录页；管理控制台路径则进入管理端登录页
  if (!isAuthenticated) {
    const systemPaths = ['/filling', '/qa', '/users', '/roles', '/agents', '/models',
      '/bots', '/forms', '/kb', '/users/mine', '/users/records']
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
