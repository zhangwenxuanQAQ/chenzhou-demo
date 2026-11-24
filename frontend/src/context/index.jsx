import React, { createContext, useContext, useState, useEffect } from 'react'
import apiClient from '../services/api'

// Auth context
const AuthContext = createContext(null)
export const AuthProvider = ({ children }) => {
  // 同步初始化，避免闪烁跳登录页
  const [user, setUser] = useState(() => {
    try {
      const savedUser = localStorage.getItem('user')
      const apiKey = localStorage.getItem('apiKey')
      if (apiKey && savedUser) return JSON.parse(savedUser)
    } catch (e) { /* ignore */ }
    return null
  })
  const [isAuthenticated, setIsAuthenticated] = useState(() => !!(localStorage.getItem('apiKey') && localStorage.getItem('user')))
  const [isInitialized] = useState(true)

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
    localStorage.removeItem('user')
    setUser(null)
    setIsAuthenticated(false)
  }

  return (
    <AuthContext.Provider value={{ user, isAuthenticated, isInitialized, login, register, logout }}>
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
  { key: '/supervision', label: '分级分类监管', icon: '📊', title: '分级分类监管' },
  { key: '/report', label: '报告自动生成', icon: '📄', title: '报告自动生成' },
  { key: '/forms', label: '填报表单', icon: '📋', title: '填报表单' },
  { key: '/agents', label: '智能体', icon: '🤖', title: '智能体' },
  { key: '/models', label: '模型', icon: '⚙', title: '模型库' },
  { key: '/bots', label: '机器人', icon: '🤝', title: '机器人' },
  { key: '/kb', label: '知识库', icon: '📚', title: '知识库' },
  { key: '/users', label: '用户', icon: '👤', title: '用户' },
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
