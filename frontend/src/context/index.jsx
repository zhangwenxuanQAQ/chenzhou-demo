import React, { createContext, useContext, useState, useEffect, useMemo } from 'react'
import apiClient from '../services/api'
import { ENTERPRISE_USERS, normalizeManagedUser } from '../data/enterpriseUsers'

// 演示账号对应的后端 API Key：扫码/短信/CA 等方式使用首个演示主体的 Key，
// 保证对外演示门户仍可调用后端表单模版与年报列表接口。
const DEMO_API_KEY = ENTERPRISE_USERS[0]?.apiKey || ''

const KEY_ROUTE_SET = {
  user: ['/', '/qa', '/users/mine', '/users/records'],
  ALL: [],
}

// Auth context
const AuthContext = createContext(null)
export const AuthProvider = ({ children }) => {
  // 同步初始化，避免闪烁跳登录页
  const [user, setUser] = useState(() => {
    try {
      const savedUser = localStorage.getItem('user')
      const apiKey = localStorage.getItem('apiKey')
      const mockToken = localStorage.getItem('mockToken')
      if ((apiKey || mockToken) && savedUser) return JSON.parse(savedUser)
    } catch (e) { /* ignore */ }
    return null
  })
  const [isAuthenticated, setIsAuthenticated] = useState(() =>
    !!((localStorage.getItem('apiKey') || localStorage.getItem('mockToken')) && localStorage.getItem('user'))
  )
  const [isInitialized] = useState(true)

  // 已登录用户：以管理端存储资料为准刷新一次（兼容旧 localStorage 缓存）
  useEffect(() => {
    if (isAuthenticated && user && user.role !== 'admin') {
      refreshManagedUser(user, user.login_method)
    }
    // 仅在初始化时执行一次
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // 当前用户可见菜单 key 集合（用作侧边栏过滤）
  const menuSet = useMemo(() => {
    if (user?.role === 'admin') return 'ALL'
    const keys = user?.menu_keys
    if (Array.isArray(keys) && keys.length > 0) {
      return new Set(keys)
    }
    return new Set(KEY_ROUTE_SET.user)
  }, [user?.menu_keys, user?.role])

  const login = (username, password) => {
    return apiClient.login({ username, password })
      .then(res => {
        const u = res.data
        localStorage.setItem('apiKey', u.api_key)
        localStorage.setItem('user', JSON.stringify(u))
        setUser(u)
        setIsAuthenticated(true)
        return u
      })
  }

  const register = (data) => {
    return apiClient.register(data)
      .then(res => {
        const u = res.data
        localStorage.setItem('apiKey', u.api_key)
        localStorage.setItem('user', JSON.stringify(u))
        setUser(u)
        setIsAuthenticated(true)
        return u
      })
  }

  const logout = () => {
    localStorage.removeItem('apiKey')
    localStorage.removeItem('mockToken')
    localStorage.removeItem('user')
    setUser(null)
    setIsAuthenticated(false)
  }

  // ── 用户端（C 端门户）演示登录 ──
  // 四种登录方式保留演示交互，同时写入对应经营主体在后端入库时生成的 API Key，
  // 使表单模版、年度报告列表等接口能以真实用户身份调用。
  const mockLoginAs = (user) => {
    localStorage.setItem('user', JSON.stringify(user))
    localStorage.setItem('mockToken', 'mock-token-' + Date.now())
    const apiKey = user?.apiKey || DEMO_API_KEY
    if (apiKey) localStorage.setItem('apiKey', apiKey)
    setUser(user)
    setIsAuthenticated(true)
    return user
  }

  /**
   * 从管理端存储的用户资料刷新当前登录上下文。
   * 演示登录的四种方式只负责「选中哪个主体」，具体字段一律以 /api/users/me 为准。
   */
  const refreshManagedUser = async (fallbackUser, loginMethod = '') => {
    try {
      const res = await apiClient.getMe()
      const managed = normalizeManagedUser(res?.data || {})
      if (!managed.username && !managed.unifiedCreditCode) return fallbackUser
      const merged = {
        ...fallbackUser,
        ...managed,
        role: 'user',
        menu_keys: fallbackUser?.menu_keys || ['/u/filling', '/u/qa', '/u/notice'],
        login_method: loginMethod || fallbackUser?.login_method || 'enterprise',
      }
      if (merged.apiKey) localStorage.setItem('apiKey', merged.apiKey)
      localStorage.setItem('user', JSON.stringify(merged))
      setUser(merged)
      return merged
    } catch (e) {
      return fallbackUser
    }
  }

  const mockPasswordLogin = (account, password) =>
    mockLoginAs({
      username: account,
      display_name: account,
      role: 'user',
      menu_keys: ['/u/filling', '/u/qa'],
      login_method: 'password',
      password,
    })

  const mockSmsLogin = async (phone) => {
    const matched = ENTERPRISE_USERS.find(u =>
      [u.phone, u.businessPhone].some(v => String(v || '') === String(phone || '')))
    if (matched) return mockEnterpriseLogin(matched, 'sms')
    const base = {
      username: phone,
      display_name: phone,
      role: 'user',
      menu_keys: ['/u/filling', '/u/qa'],
      login_method: 'sms',
    }
    mockLoginAs(base)
    return refreshManagedUser(base, 'sms')
  }

  const mockQrcodeLogin = () => mockEnterpriseLogin(ENTERPRISE_USERS[0], 'qrcode')

  const mockCaLogin = (certName = '', certSerial = '') =>
    mockEnterpriseLogin(ENTERPRISE_USERS[0], 'ca')

  // ── 统一社会信用代码/注册号登录（8 类经营主体模拟账号）──
  const mockEnterpriseLogin = async (enterpriseUser, loginMethod = 'credit-code') => {
    if (!enterpriseUser) return null
    const u = {
      ...enterpriseUser,
      role: 'user',
      menu_keys: ['/u/filling', '/u/qa', '/u/notice'],
      login_method: loginMethod,
    }
    mockLoginAs(u)
    // 用管理端入库资料覆盖演示数据，避免顶部信息出现手机号等错误值
    return refreshManagedUser(u, loginMethod)
  }

  return (
    <AuthContext.Provider value={{ user, isAuthenticated, isInitialized, login, register, logout,
      mockLoginAs, mockPasswordLogin, mockSmsLogin, mockQrcodeLogin, mockCaLogin, mockEnterpriseLogin,
      refreshManagedUser, menus: menuSet }}>
      {children}
    </AuthContext.Provider>
  )
}
export const useAuth = () => useContext(AuthContext)

// Tab context
const TabContext = createContext(null)

export const TAB_ITEMS = [
  { key: '/', label: '工作台', icon: '⊡', title: '工作台' },
  { key: '/filling', label: '智能填报', icon: '✍', title: '智能填报' },
  { key: '/qa', label: '智能问答', icon: '💬', title: '智能问答' },
  { key: '/forms', label: '填报表单', icon: '📋', title: '填报表单' },
  { key: '/agents', label: '智能体', icon: '🤖', title: '智能体' },
  { key: '/models', label: '模型', icon: '⚙', title: '模型库' },
  { key: '/bots', label: '机器人', icon: '🤝', title: '机器人' },
  { key: '/kb', label: '知识库', icon: '📚', title: '知识库' },
  { key: '/users', label: '用户管理', icon: '👤', title: '用户管理' },
  { key: '/roles', label: '角色管理', icon: '🛡', title: '角色管理' },
  { key: '/users/mine', label: '我的信息', icon: '👤', title: '我的信息' },
  { key: '/users/records', label: '历史填报', icon: '📄', title: '历史填报' },
  { key: '/demo', label: '演示中心', icon: '🎬', title: '演示中心' },
  { key: '/demo/filling', label: '智能填报演示', icon: '✍', title: '智能填报演示' },
  { key: '/demo/qa', label: '智能问答演示', icon: '💬', title: '智能问答演示' },
]

const DEFAULT_TABS = [
  { key: '/', path: '/', title: '工作台', icon: '⊡', pinned: true }
]

export const TabProvider = ({ children }) => {
  const [openTabs, setOpenTabs] = useState(DEFAULT_TABS)
  const [activeKey, setActiveKey] = useState('/')
  const [refreshKey, setRefreshKey] = useState({})

  const openTab = (path) => {
    const tabDef = TAB_ITEMS.find(t => t.key === path)
    if (!tabDef) return

    setActiveKey(path)
    setOpenTabs(prev => {
      const existing = prev.find(t => t.path === path)
      if (existing) return prev
      return [...prev, { key: path, path, title: tabDef.title, icon: tabDef.icon }]
    })
  }

  const closeTab = (key) => {
    setOpenTabs(prev => {
      const tab = prev.find(t => t.key === key)
      if (tab?.pinned) return prev // Can't close pinned tabs
      const next = prev.filter(t => t.key !== key)
      if (key === activeKey && next.length > 0) {
        const newActive = next[next.length - 1]
        setActiveKey(newActive.path)
      }
      return next
    })
  }

  const closeAllTabs = () => {
    const pinned = openTabs.filter(t => t.pinned)
    setOpenTabs(pinned.length > 0 ? pinned : DEFAULT_TABS)
    setActiveKey(pinned.length > 0 ? pinned[0].path : '/')
  }

  const closeOtherTabs = () => {
    setOpenTabs(prev => prev.filter(t => t.pinned || t.key === activeKey))
  }

  const refreshTab = (key) => {
    setRefreshKey(prev => ({ ...prev, [key]: Date.now() }))
  }

  return (
    <TabContext.Provider value={{
      openTabs, activeKey, refreshKey,
      openTab, closeTab, closeAllTabs, closeOtherTabs, refreshTab
    }}>
      {children}
    </TabContext.Provider>
  )
}
export const useTabContext = () => useContext(TabContext)
