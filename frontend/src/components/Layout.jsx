import React, { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { Menu, Dropdown, Avatar, Space } from 'antd'
import {
  AlertOutlined, AppstoreOutlined, BarChartOutlined, BookOutlined, CloudDownloadOutlined,
  ControlOutlined, DashboardOutlined, EditOutlined, FileSearchOutlined, FileTextOutlined,
  FormOutlined, FundOutlined, LogoutOutlined, MenuOutlined, MessageOutlined, PieChartOutlined,
  RobotOutlined, SafetyCertificateOutlined, SafetyOutlined, SettingOutlined, SwapOutlined,
  TableOutlined, UserOutlined,
} from '@ant-design/icons'
import { useAuth, useTabContext } from '../context'
import { apiClient } from '../services/api'
import './Layout.css'

// 渲染图标表（按 key 取）
const KEY_ICONS = {
  '/': <DashboardOutlined />,
  '/filling': <FormOutlined />,
  '/qa': <MessageOutlined />,
  '/forms': <TableOutlined />,
  '/bots': <RobotOutlined />,
  '/agents': <RobotOutlined />,
  '/models': <SettingOutlined />,
  '/users': <UserOutlined />,
  '/roles': <SafetyOutlined />,
  '/users/mine': <UserOutlined />,
  '/users/records': <TableOutlined />,
  '/bigscreen': <FundOutlined />,
  '/supervision': <SafetyCertificateOutlined />,
  '/reports': <BarChartOutlined />,
  '/kb': <BookOutlined />,
  '/fusion': <SwapOutlined />,
  '/ext/intake': <CloudDownloadOutlined />,
  '/ext/anomaly': <AlertOutlined />,
  '/ext/templates': <FileTextOutlined />,
  '/ext/content': <EditOutlined />,
  '/ext/analysis': <PieChartOutlined />,
  '/system/logs': <FileSearchOutlined />,
  '/system/config': <ControlOutlined />,
  '/system/security': <SafetyCertificateOutlined />,
}

const GROUP_ICONS = {
  '运营总览': <FundOutlined />,
  '场景体验': <DashboardOutlined />,
  '监管应用': <SafetyCertificateOutlined />,
  '业务运营': <TableOutlined />,
  '智能体与模型': <RobotOutlined />,
  '扩展演示': <AppstoreOutlined />,
  '系统管理': <ControlOutlined />,
  '用户画像': <UserOutlined />,
}

export default function Layout({ children }) {
  const { user, logout, menus } = useAuth()
  const { openTabs, activeKey, refreshKey, openTab, closeTab, closeAllTabs, closeOtherTabs, refreshTab } = useTabContext()
  const navigate = useNavigate()
  const location = useLocation()
  const [collapsed, setCollapsed] = useState(false)

  // 首次挂载拉取远端菜单树（已按角色授权过滤）
  const [remoteTree, setRemoteTree] = useState(null)
  useEffect(() => {
    let alive = true
    apiClient.getMenuTree()
      .then(res => { if (alive) setRemoteTree(res.data || []) })
      .catch(() => { /* 静默降级：先用本地兜底 */ })
    return () => { alive = false }
  }, [user?.role])

  let visibleMenuItems
  if (Array.isArray(remoteTree) && remoteTree.length > 0) {
    visibleMenuItems = remoteTree
      .map((g) => ({
        key: g.group,
        icon: GROUP_ICONS[g.group] || <MenuOutlined />,
        type: 'group',
        label: g.label,
        children: (g.children || []).map((c) => ({
          key: c.key,
          icon: KEY_ICONS[c.key] || <MenuOutlined />,
          label: c.label,
        })),
      }))
      .filter(g => g.children.length > 0)
  } else {
    // 兜底：admin 全量；user 精简菜单（与 context KEY_ROUTE_SET 一致）
    visibleMenuItems = []
  }

  const [ctxMenu, setCtxMenu] = useState(null)

  const handleMenuClick = ({ key }) => {
    openTab(key)
    navigate(key)
  }

  const handleLogout = () => {
    logout()
    navigate('/system/login')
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
            items={visibleMenuItems}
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
