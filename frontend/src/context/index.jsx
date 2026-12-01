import React, { createContext, useContext, useState, useEffect, useMemo } from 'react'
import apiClient from '../services/api'
import { DEMO_PASSWORD, ENTERPRISE_USERS, findEnterpriseUserByAccount, normalizeManagedUser } from '../data/enterpriseUsers'
import { clearNoticeSession, noticeSessionKey } from '../data/fillingNotice'

// 扫码 / CA 等无需输入主体标识的登录方式，统一落到演示默认主体。
// 关键：每个主体都携带「自己」的 API Key，绝不共享。否则不同账号会调用同一个
// 后端身份，看到同一份年度报告与历史填报数据，用户隔离即被破坏。
const DEFAULT_ENTERPRISE_USER = ENTERPRISE_USERS[0]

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

  // 填报须知：会话级确认状态。每次登录都会重置，确认前不能用任何功能。
  const [noticeConfirmed, setNoticeConfirmed] = useState(() => {
    try {
      const identity = localStorage.getItem('apiKey') || ''
      return sessionStorage.getItem(noticeSessionKey(identity)) === '1'
    } catch { return false }
  })

  const confirmNotice = () => {
    try {
      const identity = localStorage.getItem('apiKey') || ''
      sessionStorage.setItem(noticeSessionKey(identity), '1')
    } catch { /* ignore */ }
    setNoticeConfirmed(true)
  }

  const resetNotice = () => {
    clearNoticeSession()
    setNoticeConfirmed(false)
  }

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
        clearNoticeSession()
        localStorage.setItem('apiKey', u.api_key)
        localStorage.setItem('user', JSON.stringify(u))
        localStorage.setItem('chenzhou-last-identity', JSON.stringify(u))
        setUser(u)
        setIsAuthenticated(true)
        setNoticeConfirmed(false)
        return u
      })
  }

  const register = (data) => {
    return apiClient.register(data)
      .then(res => {
        const u = res.data
        clearNoticeSession()
        localStorage.setItem('apiKey', u.api_key)
        localStorage.setItem('user', JSON.stringify(u))
        setUser(u)
        setIsAuthenticated(true)
        setNoticeConfirmed(false)
        return u
      })
  }

  const logout = () => {
    localStorage.removeItem('apiKey')
    localStorage.removeItem('mockToken')
    localStorage.removeItem('user')
    localStorage.removeItem('chenzhou-last-identity')
    clearNoticeSession()
    setUser(null)
    setIsAuthenticated(false)
    setNoticeConfirmed(false)
  }

  /**
   * 把任意演示登录输入解析为一个「确定的经营主体」。
   * 所有演示登录最终都必须绑定 ENTERPRISE_USERS 中的某个主体及其自身 apiKey，
   * 杜绝过去 fallback 到共享 DEMO_API_KEY 造成的串号（顶部显示 A、数据是 B）。
   */
  const resolveDemoIdentity = (candidate) => {
    const account = candidate?.unifiedCreditCode || candidate?.username || candidate?.regNo || ''
    let base = candidate
    if (!candidate?.apiKey) {
      const hit = findEnterpriseUserByAccount(account)
      base = hit.ok ? hit.user : DEFAULT_ENTERPRISE_USER
    }
    return {
      ...base,
      ...candidate,
      apiKey: candidate?.apiKey || base?.apiKey || DEFAULT_ENTERPRISE_USER.apiKey,
      role: 'user',
    }
  }

  // ── 用户端（C 端门户）演示登录 ──
  // 四种登录方式只负责「选中哪个主体」，身份与 API Key 一律由 resolveDemoIdentity 确定。
  const mockLoginAs = (candidate) => {
    const resolved = resolveDemoIdentity(candidate)
    // 每次登录都重置须知确认态：登录进去后必然弹出填报须知
    clearNoticeSession()
    localStorage.setItem('user', JSON.stringify(resolved))
    localStorage.setItem('mockToken', 'mock-token-' + Date.now())
    localStorage.setItem('apiKey', resolved.apiKey)
    localStorage.setItem('chenzhou-last-identity', JSON.stringify(resolved))
    setUser(resolved)
    setIsAuthenticated(true)
    setNoticeConfirmed(false)
    return resolved
  }

  /**
   * 从管理端存储的用户资料刷新当前登录上下文。
   * 演示登录的四种方式只负责「选中哪个主体」，具体字段一律以 /api/users/me 为准。
   */
  const refreshManagedUser = async (fallbackUser, loginMethod = '') => {
    let managed = null
    const account = fallbackUser?.unifiedCreditCode || fallbackUser?.username || fallbackUser?.regNo || ''
    // 演示登录卡里的 apiKey 只是兜底值，真实 Key 必须以服务端登录结果为准
    if (account) {
      try {
        const res = await apiClient.login({ username: account, password: DEMO_PASSWORD })
        managed = normalizeManagedUser(res?.data || {})
      } catch { /* ignore */ }
    }
    if (!managed?.apiKey) {
      try {
        const res = await apiClient.getMe()
        managed = normalizeManagedUser(res?.data || {})
      } catch { /* ignore */ }
    }
    if (!managed || (!managed.username && !managed.unifiedCreditCode)) return fallbackUser
    const merged = {
      ...fallbackUser,
      ...managed,
      apiKey: managed.apiKey || fallbackUser?.apiKey || '',
      role: 'user',
      menu_keys: fallbackUser?.menu_keys || ['/u/filling', '/u/qa', '/u/notice'],
      login_method: loginMethod || fallbackUser?.login_method || 'enterprise',
    }
    if (merged.apiKey) localStorage.setItem('apiKey', merged.apiKey)
    localStorage.setItem('user', JSON.stringify(merged))
    localStorage.setItem('chenzhou-last-identity', JSON.stringify(merged))
    setUser(merged)
    return merged
  }

  const mockEnterpriseLogin = async (enterpriseUser, loginMethod = 'credit-code') => {
    if (!enterpriseUser) return null
    const resolved = resolveDemoIdentity(enterpriseUser)
    const u = {
      ...resolved,
      role: 'user',
      menu_keys: ['/u/filling', '/u/qa', '/u/notice'],
      login_method: loginMethod,
    }
    mockLoginAs(u)
    // 用管理端入库资料覆盖默认数据，避免顶部信息出现手机号等错误值
    return refreshManagedUser(u, loginMethod)
  }

  const mockPasswordLogin = (account, password) => {
    const hit = findEnterpriseUserByAccount(account)
    return mockEnterpriseLogin(hit.ok ? hit.user : DEFAULT_ENTERPRISE_USER, 'password')
  }

  const mockSmsLogin = async (phone) => {
    const matched = ENTERPRISE_USERS.find(u =>
      [u.phone, u.businessPhone].some(v => String(v || '') === String(phone || '')))
    return mockEnterpriseLogin(matched || DEFAULT_ENTERPRISE_USER, 'sms')
  }

  const mockQrcodeLogin = () => mockEnterpriseLogin(DEFAULT_ENTERPRISE_USER, 'qrcode')

  const mockCaLogin = (certName = '', certSerial = '') =>
    mockEnterpriseLogin(DEFAULT_ENTERPRISE_USER, 'ca')

  return (
    <AuthContext.Provider value={{ user, isAuthenticated, isInitialized, login, register, logout,
      mockLoginAs, mockPasswordLogin, mockSmsLogin, mockQrcodeLogin, mockCaLogin, mockEnterpriseLogin,
      refreshManagedUser, menus: menuSet, noticeConfirmed, confirmNotice, resetNotice }}>
      {children}
    </AuthContext.Provider>
  )
}
export const useAuth = () => useContext(AuthContext)

// Tab context
const TabContext = createContext(null)

export const TAB_ITEMS = [
  { key: '/', label: '工作台', icon: '⊡', title: '工作台' },
  { key: '/bigscreen', label: '决策大屏', icon: '🖥', title: '监管决策大屏' },
  { key: '/filling', label: '智能填报', icon: '✍', title: '智能填报' },
  { key: '/qa', label: '智能问答', icon: '💬', title: '智能问答' },
  { key: '/forms', label: '填报表单', icon: '📋', title: '填报表单' },
  { key: '/agents', label: '智能体', icon: '🤖', title: '智能体' },
  { key: '/models', label: '模型', icon: '⚙', title: '模型库' },
  { key: '/bots', label: '机器人', icon: '🤝', title: '机器人' },
  { key: '/kb', label: '知识库', icon: '📚', title: '知识库' },
  { key: '/fusion', label: '融合填报', icon: '🔗', title: '边问边填' },
  { key: '/supervision', label: '分级监管', icon: '🛡', title: '分级分类监管' },
  { key: '/reports', label: '报告中心', icon: '📊', title: '报告自动生成' },
  { key: '/ext/intake', label: '数据归集', icon: '🧩', title: '数据归集与语义解析' },
  { key: '/ext/anomaly', label: '异常归因', icon: '⚠', title: '异常识别与归因' },
  { key: '/ext/templates', label: '模板治理', icon: '🗂', title: '模板与规则版本治理' },
  { key: '/ext/content', label: '内容生成', icon: '📝', title: '内容生成工作台' },
  { key: '/ext/analysis', label: '监管分析', icon: '📈', title: '监管分析与任务分配' },
  { key: '/ext/bigscreen', label: '大屏适配', icon: '🖥', title: '大屏智能可视化适配' },
  { key: '/users', label: '用户管理', icon: '👤', title: '用户管理' },
  { key: '/roles', label: '角色管理', icon: '🛡', title: '角色管理' },
  { key: '/system/logs', label: '日志管理', icon: '📜', title: '日志管理' },
  { key: '/system/config', label: '参数配置', icon: '⚙', title: '参数配置' },
  { key: '/system/security', label: '数据与安全', icon: '🔐', title: '数据安全与共享' },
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
