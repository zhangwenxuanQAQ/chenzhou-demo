import React from 'react'
import { Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { message } from 'antd'
import Layout from './components/Layout'
import { useTabContext, useAuth } from './context'
import LoginPage from './pages/Login'
import Dashboard from './pages/Dashboard'
import UserPage from './pages/UserPage'
import AgentPage from './pages/AgentPage'
import AgentDetailPage from './pages/AgentDetailPage'
import ModelPage from './pages/ModelPage'
import BotPage from './pages/BotPage'
import FormManage from './pages/FormManage'
import FillingPage from './pages/FillingPage'
import QaPage from './pages/QaPage'
import SupervisionPage from './pages/SupervisionPage'
import ReportPage from './pages/ReportPage'
import KbPage from './pages/KbPage'

function App() {
  const { user, isAuthenticated } = useAuth()
  const location = useLocation()

  // Auth guard
  if (location.pathname !== '/login' && !isAuthenticated) {
    return <LoginPage />
  }
  if (location.pathname === '/login') {
    return <LoginPage />
  }

  const routeMap = {
    '/': <Dashboard />,
    '/filling': <FillingPage />,
    '/qa': <QaPage />,
    '/supervision': <SupervisionPage />,
    '/report': <ReportPage />,
    '/users': <UserPage />,
    '/agents': <AgentPage />,
    '/models': <ModelPage />,
    '/bots': <BotPage />,
    '/forms': <FormManage />,
    '/kb': <KbPage />,
  }

  // 智能体详情页（/agents/:name）
  const agentDetailMatch = location.pathname.match(/^\/agents\/([^\/]+)\/?$/)
  const page = agentDetailMatch
    ? <AgentDetailPage />
    : (routeMap[location.pathname] || <Navigate to="/" replace />)

  return (
    <Layout>
      {page}
    </Layout>
  )
}

export default App
