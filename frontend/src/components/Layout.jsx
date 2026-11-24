import React, { useState, useRef } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { Menu, Dropdown, Avatar, Space, Badge } from 'antd'
import {
  DashboardOutlined, FormOutlined, MessageOutlined,
  BarChartOutlined, FileTextOutlined, TableOutlined,
  RobotOutlined, SettingOutlined, UserOutlined,
  BookOutlined, LogoutOutlined, MenuOutlined
} from '@ant-design/icons'
import { useAuth, useTabContext, TAB_ITEMS } from '../context'
import './Layout.css'

const menuItems = [
  {
    key: '场景体验',
    icon: <DashboardOutlined />,
    type: 'group',
    label: '场景体验',
    children: [
      { key: '/', icon: <DashboardOutlined />, label: '工作台' },
      { key: '/filling', icon: <FormOutlined />, label: '智能填报' },
      { key: '/qa', icon: <MessageOutlined />, label: '智能问答' },
      { key: '/supervision', icon: <BarChartOutlined />, label: '分级分类监管' },
      { key: '/report', icon: <FileTextOutlined />, label: '报告自动生成' },
    ]
  },
  {
    key: '管理配置',
    icon: <MenuOutlined />,
    type: 'group',
    label: '管理配置',
    children: [
      { key: '/forms', icon: <TableOutlined />, label: '填报表单' },
      { key: '/bots', icon: <RobotOutlined />, label: '机器人' },
      { key: '/agents', icon: <RobotOutlined />, label: '智能体' },
      { key: '/models', icon: <SettingOutlined />, label: '模型库' },
      { key: '/users', icon: <UserOutlined />, label: '用户' },
    ]
  }
]

export default function Layout({ children }) {
  const { user, logout } = useAuth()
  const { openTabs, activeKey, refreshKey, openTab, closeTab, closeAllTabs, closeOtherTabs, refreshTab } = useTabContext()
  const navigate = useNavigate()
  const location = useLocation()
  const [collapsed, setCollapsed] = useState(false)
  const [ctxMenu, setCtxMenu] = useState(null)

  const handleMenuClick = ({ key }) => {
    openTab(key)
    navigate(key)
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  // Context menu for tabs
  const ctxMenuItems = [
    {
      key: '1',
      label: '刷新本页',
      onClick: () => { ctxMenu && refreshTab(ctxMenu.key); setCtxMenu(null) }
    },
    {
      key: '2',
      type: 'divider'
    },
    {
      key: '3',
      label: '关闭本页',
      onClick: () => { ctxMenu && closeTab(ctxMenu.key); setCtxMenu(null) }
    },
    {
      key: '4',
      label: '关闭其他页',
      onClick: () => { ctxMenu && closeOtherTabs(); setCtxMenu(null) }
    },
    {
      key: '5',
      label: '关闭全部',
      onClick: () => { closeAllTabs(); setCtxMenu(null) }
    }
  ]

  return (
    <div className="layout">
      {/* Sidebar */}
      <div className={`sidebar ${collapsed ? 'collapsed' : ''}`}>
        <div className="sidebar-logo">
          <div className="logo-icon">
            <svg width="28" height="28" viewBox="0 0 28 28">
              <rect width="28" height="28" rx="6" fill="#1677ff" />
              <text x="14" y="19" textAnchor="middle" fill="white" fontSize="14" fontWeight="bold">郴</text>
            </svg>
          </div>
          {!collapsed && <span className="logo-text">AI年报服务平台</span>}
        </div>
        <div className="sidebar-menu">
          <Menu
            theme="dark"
            mode="inline"
            selectedKeys={[location.pathname]}
            items={menuItems}
            onClick={handleMenuClick}
            style={{ background: 'transparent', borderRight: 0 }}
          />
        </div>
        <div className="sidebar-footer">
          <Avatar size="small" icon={<UserOutlined />} />
          {!collapsed && <span className="user-name">{user?.display_name || user?.username || '用户'}</span>}
        </div>
      </div>

      {/* Main Content */}
      <div className="main-area">
        {/* Top Bar */}
        <div className="top-bar">
          <div className="top-bar-left">
            <span className="app-title">郴州市经营主体AI年报服务平台</span>
          </div>
          <div className="top-bar-right">
            <Space>
              <span className="user-name">{user?.display_name || user?.username || '用户'}</span>
              <Dropdown
                menu={{
                  items: [
                    { key: 'logout', icon: <LogoutOutlined />, label: '退出登录', onClick: handleLogout }
                  ]
                }}
              >
                <Avatar icon={<UserOutlined />} size="small" style={{ cursor: 'pointer' }} />
              </Dropdown>
            </Space>
          </div>
        </div>

        {/* Tab Bar */}
        <div className="tab-bar">
          {openTabs.map(tab => (
            <Dropdown
              key={tab.key}
              menu={{ items: ctxMenuItems }}
              trigger={['contextMenu']}
              onOpenChange={(open) => { if (open) setCtxMenu(tab) }}
            >
              <div
                className={`tab-item ${activeKey === tab.key ? 'active' : ''}`}
                onClick={() => { openTab(tab.path); navigate(tab.path) }}
                onDoubleClick={() => refreshTab(tab.key)}
              >
                <span className="tab-title">{tab.title}</span>
                {!tab.pinned && (
                  <span
                    className="tab-close"
                    onClick={(e) => { e.stopPropagation(); closeTab(tab.key) }}
                  >
                    ×
                  </span>
                )}
              </div>
            </Dropdown>
          ))}
        </div>

        {/* Content */}
        <div className="content" key={refreshKey[activeKey]}>
          {children}
        </div>
      </div>
    </div>
  )
}
