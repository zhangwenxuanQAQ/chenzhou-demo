import React, { useState, useEffect, useCallback, useMemo } from 'react'
import { useParams, useLocation, useNavigate } from 'react-router-dom'
import {
  Button, Empty, Input, message, Spin, Tabs, Tag, Tooltip, Form,
  Popconfirm, Switch, Space, Upload, Drawer, Timeline, Modal, Select,
} from 'antd'
import {
  SaveOutlined, HeartOutlined, BookOutlined, DatabaseOutlined,
  UserOutlined, SettingOutlined, RobotOutlined, AppstoreAddOutlined,
  ThunderboltOutlined, ClockCircleOutlined, FolderOpenOutlined,
  ToolOutlined, SearchOutlined, DeleteOutlined, CodeOutlined,
  CaretRightOutlined, DownOutlined, LeftOutlined, StopOutlined,
  HistoryOutlined, RollbackOutlined, PlusOutlined, ApiOutlined,
} from '@ant-design/icons'
import { apiClient } from '../services/api'
import MarkdownEditorWrapper from '../components/MarkdownEditorWrapper'
import ModelLibraryModal from '../components/ModelLibraryModal'
import SkillFormModal from '../components/SkillFormModal'
import ToolDetailModal from '../components/ToolDetailModal'
import SkillDetailModal from '../components/SkillDetailModal'

/** 文件类型标签页配置 */
const FILE_TABS = [
  { key: 'soul', label: '灵魂', icon: <HeartOutlined />, file_type: 'soul', desc: '智能体的身份与人设（SOUL.md，作为 system prompt 的稳定部分）' },
  { key: 'memory', label: '记忆', icon: <DatabaseOutlined />, file_type: 'memory', desc: '智能体自己的持久笔记（MEMORY.md，跨会话记忆）' },
  { key: 'user', label: '用户信息与偏好', icon: <UserOutlined />, file_type: 'user', desc: '用户画像（USER.md，智能体对用户的认知与偏好）' },
]

export default function AgentDetailPage() {
  const { name: routeName } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  // App.jsx 通过 location.pathname 正则匹配进入此页面，路由未声明 :name 参数
  // 所以从 pathname 手动解析 agent 名称
  const pathMatch = location.pathname.match(/^\/agents\/([^/]+)\/?$/)
  const agentName = pathMatch ? decodeURIComponent(pathMatch[1]) : ''

  const [loading, setLoading] = useState(false)
  const [agent, setAgent] = useState(null)
  const [skills, setSkills] = useState([])
  const [tools, setTools] = useState([])
  const [activeTab, setActiveTab] = useState('soul')
  const [fileContents, setFileContents] = useState({})
  const [fileDirty, setFileDirty] = useState({})
  const [saving, setSaving] = useState(false)
  const [avatarPreview, setAvatarPreview] = useState('')

  // 技能/工具搜索与状态过滤
  const [skillSearch, setSkillSearch] = useState('')
  const [skillStatusFilter, setSkillStatusFilter] = useState('all')
  const [toolSearch, setToolSearch] = useState('')
  const [toolStatusFilter, setToolStatusFilter] = useState('all')
  const [togglingKey, setTogglingKey] = useState(null)
  const [collapsedGroups, setCollapsedGroups] = useState(new Set())

  // 技能/工具弹层状态
  const [skillFormOpen, setSkillFormOpen] = useState(false)
  const [skillDetail, setSkillDetail] = useState(null) // skill 对象或 null
  const [toolDetail, setToolDetail] = useState(null)   // tool 对象或 null
  const [modelLibOpen, setModelLibOpen] = useState(false)

  const loadAgent = useCallback(async () => {
    if (!agentName) return
    setLoading(true)
    try {
      const res = await apiClient.getAgent(agentName)
      const d = res.data
      setAgent(d)
      setAvatarPreview(d.avatar ? apiClient.getAgentAvatarUrl(agentName) : '')
      setFileContents({
        soul: d.soul || '',
        memory: d.memory || '',
        user: d.user_profile || '',
      })
    } catch (e) {
      // request 工具已统一提示错误
    } finally {
      setLoading(false)
    }
  }, [agentName])

  const loadCapabilities = useCallback(async () => {
    if (!agentName) return
    try {
      const [skillRes, toolRes] = await Promise.all([
        apiClient.getAgentSkills(agentName),
        apiClient.getAgentTools(agentName),
      ])
      setSkills(skillRes.data || [])
      setTools(toolRes.data || [])
    } catch (e) {
      // 忽略能力加载失败，不阻塞页面
    }
  }, [agentName])

  useEffect(() => {
    loadAgent()
    loadCapabilities()
  }, [loadAgent, loadCapabilities])

  // ── 文件编辑 ──────────────────────────────────────────────
  const handleContentChange = (fileType, content) => {
    setFileContents((prev) => ({ ...prev, [fileType]: content }))
    setFileDirty((prev) => ({ ...prev, [fileType]: true }))
  }

  const handleSave = async (fileType) => {
    if (!agentName) return
    setSaving(true)
    try {
      await apiClient.putAgentFile(agentName, fileType, fileContents[fileType] || '')
      message.success('保存成功')
      setFileDirty((prev) => ({ ...prev, [fileType]: false }))
    } catch (e) {
      message.error(e?.message || '保存失败')
    } finally {
      setSaving(false)
    }
  }

  // ── 头像上传 ──────────────────────────────────────────────
  const avatarUploadProps = {
    name: 'file',
    showUploadList: false,
    accept: 'image/png,image/jpeg,image/webp,image/gif',
    customRequest: async ({ file, onSuccess, onError }) => {
      if (!agentName) return
      try {
        await apiClient.uploadAgentAvatar(agentName, file)
        setAvatarPreview(apiClient.getAgentAvatarUrl(agentName) + `?t=${Date.now()}`)
        message.success('头像上传成功')
        onSuccess?.({}, file)
      } catch (e) {
        message.error(e?.message || '头像上传失败')
        onError?.(e)
      }
    },
  }

  // ── 技能/工具搜索过滤 ─────────────────────────────────────
  const matchesKeyword = (keyword, n, d) => {
    const kw = (keyword || '').trim().toLowerCase()
    if (!kw) return true
    return (n || '').toLowerCase().includes(kw) || (d || '').toLowerCase().includes(kw)
  }

  const filteredSkills = useMemo(() => skills.filter((s) => {
    if (!matchesKeyword(skillSearch, s.name, s.description)) return false
    if (skillStatusFilter !== 'all' && (s.status === 'disabled') !== (skillStatusFilter === 'disabled')) return false
    return true
  }), [skills, skillSearch, skillStatusFilter])

  const filteredTools = useMemo(() => tools.filter((t) => {
    if (!matchesKeyword(toolSearch, t.name, t.description)) return false
    if (toolStatusFilter !== 'all' && t.enabled !== (toolStatusFilter === 'enabled')) return false
    return true
  }), [tools, toolSearch, toolStatusFilter])

  const skillGroups = useMemo(() => {
    const groups = []
    const indexMap = new Map()
    filteredSkills.forEach((s) => {
      const category = s.category || '未分类'
      let idx = indexMap.get(category)
      if (idx === undefined) {
        idx = groups.length
        indexMap.set(category, idx)
        groups.push({ category, skills: [] })
      }
      groups[idx].skills.push(s)
    })
    return groups
  }, [filteredSkills])

  // ── 技能操作 ──────────────────────────────────────────────
  const handleToggleSkill = async (skill, enabled, e) => {
    e?.stopPropagation()
    if (!agentName || !skill.category || !skill.dir_name) return
    const key = `skill:${skill.category}/${skill.dir_name}`
    setTogglingKey(key)
    try {
      await apiClient.toggleAgentSkill(agentName, skill.category, skill.dir_name, enabled)
      message.success(`技能「${skill.name}」已${enabled ? '启用' : '停用'}`)
      setSkills((prev) => prev.map((s) => (
        s.category === skill.category && s.dir_name === skill.dir_name
          ? { ...s, status: enabled ? 'enabled' : 'disabled' }
          : s
      )))
    } catch (err) {
      message.error(err?.message || '技能状态更新失败')
    } finally {
      setTogglingKey(null)
    }
  }

  const handleDeleteSkill = (skill, e) => {
    e?.stopPropagation()
    if (!agentName || !skill.category || !skill.dir_name) return
    apiClient.deleteAgentSkill(agentName, skill.category, skill.dir_name)
      .then(() => {
        message.success(`技能「${skill.name}」已删除`)
        setSkills((prev) => prev.filter((s) => !(s.category === skill.category && s.dir_name === skill.dir_name)))
      })
      .catch((err) => message.error(err?.message || '技能删除失败'))
  }

  // ── 工具操作 ──────────────────────────────────────────────
  const handleToggleTool = async (tool, enabled, e) => {
    e?.stopPropagation()
    if (!agentName) return
    const key = `tool:${tool.name}`
    setTogglingKey(key)
    try {
      await apiClient.toggleAgentTool(agentName, tool.name, enabled)
      message.success(`工具「${tool.name}」已${enabled ? '启用' : '停用'}`)
      setTools((prev) => prev.map((t) => (t.name === tool.name ? { ...t, enabled } : t)))
    } catch (err) {
      message.error(err?.message || '工具状态更新失败')
    } finally {
      setTogglingKey(null)
    }
  }

  // ── 渲染：统计块 ─────────────────────────────────────────
  const renderStat = (icon, value, label, gradient) => (
    <div style={{
      padding: '14px 16px', borderRadius: 12,
      background: 'rgba(0, 0, 0, 0.02)',
      border: '1px solid rgba(0, 0, 0, 0.04)',
      display: 'flex', alignItems: 'center', gap: 12, minWidth: 0,
    }}>
      <div style={{
        width: 40, height: 40, borderRadius: 10, flexShrink: 0,
        background: gradient, color: '#fff', fontSize: 18,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
      }}>
        {icon}
      </div>
      <div style={{ minWidth: 0 }}>
        <Tooltip title={value}>
          <div style={{
            fontSize: 15, fontWeight: 600, lineHeight: 1.3, color: '#1f2329',
            overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
          }}>{value}</div>
        </Tooltip>
        <div style={{ fontSize: 12, color: '#8f959e', marginTop: 2 }}>{label}</div>
      </div>
    </div>
  )

  // ── 渲染：文件编辑标签页（markdown 编辑器，含 编辑/预览 切换）─
  const renderFileTab = (tab) => {
    const content = fileContents[tab.file_type] ?? ''
    const dirty = !!fileDirty[tab.file_type]
    return (
      <div style={{
        height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column',
      }}>
        <div style={{
          display: 'flex', justifyContent: 'space-between', alignItems: 'center',
          marginBottom: 12, gap: 12, flexWrap: 'wrap', flexShrink: 0,
        }}>
          <span style={{ color: '#8f959e', fontSize: 13 }}>{tab.desc}</span>
          <Button
            type="primary"
            icon={<SaveOutlined />}
            loading={saving}
            disabled={!dirty}
            onClick={() => handleSave(tab.file_type)}
          >
            保存{dirty ? ' *' : ''}
          </Button>
        </div>
        <MarkdownEditorWrapper
          value={content}
          onChange={(v) => handleContentChange(tab.file_type, v)}
          minHeight={240}
          fill
        />
      </div>
    )
  }

  // ── 渲染：搜索过滤工具栏 ─────────────────────────────────
  const renderFilterBar = (search, onSearch, statusFilter, onStatusFilter) => (
    <>
      <Input
        allowClear
        prefix={<SearchOutlined style={{ color: '#8f959e' }} />}
        placeholder="搜索名称或描述"
        value={search}
        onChange={(e) => onSearch(e.target.value)}
        style={{ width: 220 }}
      />
      <select
        value={statusFilter}
        onChange={(e) => onStatusFilter(e.target.value)}
        style={{
          padding: '4px 8px', borderRadius: 6, border: '1px solid #d9d9d9',
          fontSize: 13, background: '#fff',
        }}
      >
        <option value="all">全部</option>
        <option value="enabled">已启用</option>
        <option value="disabled">已停用</option>
      </select>
    </>
  )

  // ── 渲染：技能分组列表 ───────────────────────────────────
  const renderSkillGroups = () => {
    if (!skills.length) {
      return <Empty description="暂无技能" style={{ marginTop: 40 }} />
    }
    return (
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {renderFilterBar(skillSearch, setSkillSearch, skillStatusFilter, setSkillStatusFilter)}
            <span style={{ color: '#8f959e', fontSize: 13 }}>共 {skills.length} 个技能</span>
          </div>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => setSkillFormOpen(true)}
          >
            新增技能
          </Button>
        </div>
        <SkillFormModal
          open={skillFormOpen}
          agentName={agentName}
          onClose={() => setSkillFormOpen(false)}
          onCreated={() => loadCapabilities()}
        />
        {skillGroups.map((group) => {
          const collapsed = collapsedGroups.has(group.category)
          return (
            <div key={group.category} style={{ marginBottom: 16 }}>
              <div
                style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', padding: '8px 4px', userSelect: 'none', color: '#1f2329' }}
                onClick={() => setCollapsedGroups((prev) => {
                  const next = new Set(prev)
                  if (next.has(group.category)) next.delete(group.category)
                  else next.add(group.category)
                  return next
                })}
              >
                {collapsed
                  ? <CaretRightOutlined style={{ fontSize: 12, color: '#8f959e' }} />
                  : <DownOutlined style={{ fontSize: 12, color: '#8f959e' }} />}
                <span style={{ fontWeight: 600, fontSize: 14 }}>{group.category}</span>
                <Tag style={{ borderRadius: 10, marginBottom: 0 }}>{group.skills.length}</Tag>
              </div>
              {!collapsed && (
                <div style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))',
                  gap: 12, marginTop: 4,
                }}>
                  {group.skills.map((skill) => {
                    const skillEnabled = skill.status !== 'disabled'
                    const toggleKey = `skill:${group.category}/${skill.dir_name}`
                    return (
                      <Tooltip key={`${group.category}/${skill.dir_name || skill.name}`} title="点击查看目录 / 文件" placement="top">
                        <div
                          style={{
                            height: '100%',
                            padding: '14px 16px', borderRadius: 12,
                            background: skillEnabled ? 'rgba(0, 0, 0, 0.02)' : 'rgba(0, 0, 0, 0.008)',
                            border: skillEnabled ? '1px solid rgba(0, 0, 0, 0.04)' : '1px dashed rgba(0, 0, 0, 0.18)',
                            opacity: skillEnabled ? 1 : 0.62,
                            cursor: 'pointer',
                            transition: 'box-shadow .2s',
                          }}
                          onClick={() => setSkillDetail(skill)}
                        >
                        <div style={{
                          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                          gap: 8, marginBottom: 6,
                        }}>
                          <div style={{
                            fontSize: 14, fontWeight: 600, color: '#1f2329',
                            overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                            display: 'flex', alignItems: 'center', gap: 6, minWidth: 0,
                          }}>
                            <BookOutlined style={{ color: skillEnabled ? '#5a6fd6' : '#8f959e', flexShrink: 0 }} />
                            <span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{skill.name}</span>
                          </div>
                          {!skillEnabled && (
                            <Tag icon={<StopOutlined />} style={{ borderRadius: 10, marginBottom: 0, flexShrink: 0 }}>已停用</Tag>
                          )}
                        </div>
                        <Tooltip title={skill.description || '暂无描述'}>
                          <div style={{
                            fontSize: 12, color: '#8f959e', lineHeight: 1.6, minHeight: 38,
                            display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden',
                          }}>
                            {skill.description || '暂无描述'}
                          </div>
                        </Tooltip>
                        <div
                          style={{
                            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                            marginTop: 10, paddingTop: 8,
                            borderTop: '1px solid rgba(0, 0, 0, 0.06)',
                          }}
                          onClick={(e) => e.stopPropagation()}
                        >
                          <Space size={4}>
                            <Switch
                              size="small"
                              checked={skillEnabled}
                              loading={togglingKey === toggleKey}
                              onChange={(checked, e) => handleToggleSkill(skill, checked, e)}
                            />
                            <span style={{ fontSize: 12, color: '#8f959e' }}>{skillEnabled ? '启用' : '停用'}</span>
                          </Space>
                          <Popconfirm
                            title="确定删除该技能吗？"
                            description="删除后技能目录将被移除，不可恢复"
                            onConfirm={() => handleDeleteSkill(skill)}
                            okText="删除" cancelText="取消"
                          >
                            <Button
                              type="text" size="small" danger
                              icon={<DeleteOutlined />}
                              onClick={(e) => e.stopPropagation()}
                            />
                          </Popconfirm>
                        </div>
                        </div>
                      </Tooltip>
                    )
                  })}
                </div>
              )}
            </div>
          )
        })}
      </div>
    )
  }

  // ── 渲染：工具标签页 ─────────────────────────────────────
  const renderToolsTab = () => {
    if (!tools.length) {
      return <Empty description="暂无工具" style={{ marginTop: 60 }} />
    }
    return (
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {renderFilterBar(toolSearch, setToolSearch, toolStatusFilter, setToolStatusFilter)}
            <span style={{ color: '#8f959e', fontSize: 13 }}>共 {tools.length} 个工具</span>
          </div>
        </div>
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))',
          gap: 12,
        }}>
          {filteredTools.map((tool) => {
            const toggleKey = `tool:${tool.name}`
            return (
              <Tooltip key={tool.name} title="点击查看子工具列表" placement="top">
                <div
                  style={{
                    height: '100%',
                    padding: '14px 16px', borderRadius: 12,
                    background: tool.enabled ? 'rgba(0, 0, 0, 0.02)' : 'rgba(0, 0, 0, 0.008)',
                    border: tool.enabled ? '1px solid rgba(0, 0, 0, 0.04)' : '1px dashed rgba(0, 0, 0, 0.18)',
                    opacity: tool.enabled ? 1 : 0.62,
                    cursor: 'pointer',
                  }}
                  onClick={() => setToolDetail(tool)}
                >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginBottom: 6 }}>
                  <div style={{
                    fontSize: 14, fontWeight: 600, color: '#1f2329',
                    overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                    display: 'flex', alignItems: 'center', gap: 6, minWidth: 0,
                  }}>
                    <ToolOutlined style={{ color: tool.enabled ? '#fa8c16' : '#8f959e', flexShrink: 0 }} />
                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{tool.name}</span>
                  </div>
                  {!tool.enabled && (
                    <Tag icon={<StopOutlined />} style={{ borderRadius: 10, marginBottom: 0, flexShrink: 0 }}>已停用</Tag>
                  )}
                </div>
                {tool.sub_tools && tool.sub_tools.length ? (
                  <div style={{
                    display: 'flex', flexWrap: 'wrap', gap: 6,
                    marginTop: 10, maxHeight: 56, overflow: 'hidden',
                  }}>
                    {tool.sub_tools.slice(0, 6).map((sub) => (
                      <Tag key={sub.name} style={{ borderRadius: 6, margin: 0 }} title={sub.description || sub.name}>
                        <code style={{ fontSize: 11 }}>{sub.name}</code>
                      </Tag>
                    ))}
                    {tool.sub_tools.length > 6 && (
                      <Tag style={{ borderRadius: 6, margin: 0 }}>+{tool.sub_tools.length - 6}</Tag>
                    )}
                  </div>
                ) : (
                  <div style={{
                    fontSize: 12, color: '#bfbfbf', marginTop: 10,
                    display: 'flex', alignItems: 'center', gap: 6,
                  }}>
                    <ThunderboltOutlined style={{ fontSize: 12 }} />
                    <span style={{
                      overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                    }}>{tool.description || '该工具集未解析到子工具'}</span>
                  </div>
                )}
                <div
                  style={{
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                    marginTop: 10, paddingTop: 8,
                    borderTop: '1px solid rgba(0, 0, 0, 0.06)',
                  }}
                  onClick={(e) => e.stopPropagation()}
                >
                  <Space size={4}>
                    <Switch
                      size="small"
                      checked={tool.enabled}
                      loading={togglingKey === toggleKey}
                      onChange={(checked, e) => handleToggleTool(tool, checked, e)}
                    />
                    <span style={{ fontSize: 12, color: '#8f959e' }}>{tool.enabled ? '启用' : '停用'}</span>
                  </Space>
                </div>
                </div>
              </Tooltip>
            )
          })}
        </div>
      </div>
    )
  }

  // ── 渲染：config.yaml 编辑抽屉 ─────────────────────────
  const [configOpen, setConfigOpen] = useState(false)
  const [configContent, setConfigContent] = useState('')
  const [configLabel, setConfigLabel] = useState('')
  const [configNote, setConfigNote] = useState('')
  const [configDirty, setConfigDirty] = useState(false)
  const [savingConfig, setSavingConfig] = useState(false)
  const [configHistory, setConfigHistory] = useState([])
  const [versionPreview, setVersionPreview] = useState(null)

  const loadConfig = useCallback(async () => {
    if (!agentName) return
    try {
      const res = await apiClient.getConfigYaml(agentName)
      setConfigContent(res.data ? JSON.stringify(res.data, null, 2) : '')
      setConfigDirty(false)
      const hRes = await apiClient.getConfigHistory(agentName)
      setConfigHistory(hRes.data || [])
    } catch (e) {
      message.error('加载 config.yaml 失败')
    }
  }, [agentName])

  const [modelForm] = Form.useForm()
  const [savingModel, setSavingModel] = useState(false)

  useEffect(() => {
    if (agentName) {
      apiClient.getAgentModel(agentName).then((res) => {
        const cfg = res.data || {}
        modelForm.setFieldsValue({
          model: cfg.model || '',
          api_key: cfg.api_key || '',
          url: cfg.url || '',
          provider: cfg.provider || 'openai',
        })
      }).catch(() => {})
    }
  }, [agentName, modelForm])

  const handleSaveModel = async () => {
    if (!agentName) return
    try {
      const values = await modelForm.validateFields()
      setSavingModel(true)
      await apiClient.putAgentModel(agentName, values)
      message.success('模型配置已保存')
      loadAgent()
    } catch (e) {
      if (e?.errorFields) return
      message.error(e?.message || '保存失败')
    } finally {
      setSavingModel(false)
    }
  }

  const renderModelTab = () => (
    <div style={{ maxWidth: 640 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16, flexWrap: 'wrap', gap: 12 }}>
        <span style={{ color: '#8f959e', fontSize: 13 }}>
          智能体调用的大模型配置（写入 config.yaml），可直接填写或从模型库引用
        </span>
        <Space size={8}>
          <Button icon={<ApiOutlined />} onClick={() => setModelLibOpen(true)}>
            从模型库引用
          </Button>
          <Button type="primary" icon={<SaveOutlined />} loading={savingModel} onClick={handleSaveModel}>保存</Button>
        </Space>
      </div>
      <Form form={modelForm} layout="vertical">
        <Form.Item
          name="model"
          label="模型名称"
          rules={[{ required: true, message: '请输入模型名称' }]}
          style={{ marginBottom: 12 }}
        >
          <Input placeholder="如 Qwen3.8-27B" maxLength={128} />
        </Form.Item>
        <Form.Item
          name="api_key"
          label="API Key"
          style={{ marginBottom: 12 }}
        >
          <Input.Password placeholder="sk-..." maxLength={512} autoComplete="new-password" />
        </Form.Item>
        <Form.Item
          name="url"
          label="URL"
          style={{ marginBottom: 12 }}
        >
          <Input placeholder="http://localhost:8000/v1" maxLength={512} />
        </Form.Item>
        <Form.Item
          name="provider"
          label="提供商"
          initialValue="openai"
          style={{ marginBottom: 0 }}
        >
          <Input placeholder="openai" maxLength={64} />
        </Form.Item>
      </Form>
      <ModelLibraryModal
        open={modelLibOpen}
        onClose={() => setModelLibOpen(false)}
        onPick={(m) => {
          // 回填 model / url / provider；api_key 模型库不存储，保持原值
          modelForm.setFieldsValue({
            model: m.name || '',
            url: m.base_url || m.url || '',
            provider: m.provider || 'openai',
          })
          message.success(`已应用模型库：${m.display_name || m.name}`)
        }}
      />
    </div>
  )

  // ── config.yaml 操作 ───────────────────────────────────
  const handleOpenConfig = () => {
    loadConfig()
    setConfigOpen(true)
  }

  const handleSaveConfig = async () => {
    if (!agentName || !configDirty) return
    setSavingConfig(true)
    try {
      await apiClient.saveConfigYaml(agentName, configContent, configLabel, configNote)
      message.success('config.yaml 已保存')
      setConfigDirty(false)
      setConfigLabel('')
      setConfigNote('')
      loadAgent()
    } catch (e) {
      message.error(e?.response?.data?.detail || e?.message || '保存失败')
    } finally {
      setSavingConfig(false)
    }
  }

  const handleRollback = async (versionId) => {
    Modal.confirm({
      title: '回退配置',
      content: `确定回退到版本 ${versionId} 的配置吗？当前内容也会被保存为新版本。`,
      okText: '回退', okType: 'danger',
      onOk: async () => {
        try {
          await apiClient.rollbackConfig(agentName, versionId)
          message.success('已回退')
          loadConfig()
          loadAgent()
        } catch (e) {
          message.error(e?.response?.data?.detail || e?.message || '回退失败')
        }
      },
    })
  }

  const handlePreviewVersion = async (versionId) => {
    try {
      const res = await apiClient.getConfigVersion(agentName, versionId)
      setVersionPreview({ versionId, content: res.data.content })
    } catch (e) {
      message.error('加载版本失败')
    }
  }

  // ── 渲染：config.yaml 抽屉 ─────────────────────────────
  const renderConfigDrawer = () => (
    <Drawer
      title="config.yaml"
      open={configOpen}
      onClose={() => setConfigOpen(false)}
      getContainer={false}
      rootStyle={{ position: 'absolute' }}
      width="60%"
      extra={
        <Space>
          <Button icon={<HistoryOutlined />} onClick={loadConfig}>刷新历史</Button>
          <Button
            type="primary"
            icon={<SaveOutlined />}
            loading={savingConfig}
            disabled={!configDirty}
            onClick={handleSaveConfig}
          >
            保存{configDirty ? ' *' : ''}
          </Button>
        </Space>
      }
    >
      <div style={{ display: 'flex', gap: 16, height: '100%' }}>
        <div style={{ width: '70%', display: 'flex', flexDirection: 'column' }}>
          <Form layout="inline" style={{ marginBottom: 8 }}>
            <Form.Item style={{ flex: 1 }}>
              <Input
                placeholder="版本标签（如：v1-初始配置、模型切换）"
                value={configLabel}
                onChange={(e) => setConfigLabel(e.target.value)}
                style={{ width: '100%' }}
              />
            </Form.Item>
            <Form.Item style={{ flex: 1.5 }}>
              <Input
                placeholder="备注说明（可选）"
                value={configNote}
                onChange={(e) => setConfigNote(e.target.value)}
                style={{ width: '100%' }}
              />
            </Form.Item>
          </Form>
          <Input.TextArea
            value={configContent}
            onChange={(e) => { setConfigContent(e.target.value); setConfigDirty(true) }}
            autoSize={{ minRows: 20, maxRows: 40 }}
            style={{
              borderRadius: 8, flex: 1, resize: 'none',
              fontSize: 13, lineHeight: 1.7,
              fontFamily: "'SF Mono', Monaco, 'Cascadia Code', 'Consolas', monospace",
              background: '#fafafa',
            }}
          />
        </div>
        <div style={{ width: '30%', borderLeft: '1px solid #e8eaed', paddingLeft: 16, overflowY: 'auto' }}>
          <h4 style={{ margin: '0 0 12px', fontSize: 14 }}>版本历史</h4>
          {configHistory.length === 0 ? (
            <Empty description="暂无历史版本" image={Empty.PRESENTED_IMAGE_SIMPLE} />
          ) : (
            <Timeline
              items={configHistory.map((v) => ({
                color: v.is_current ? 'green' : 'gray',
                children: (
                  <div style={{ fontSize: 13 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                      <span>
                        <strong>{v.label}</strong>
                        {v.is_current && <Tag color="green" style={{ margin: '0 4px' }}>当前</Tag>}
                      </span>
                      <span style={{ color: '#8f959e', fontSize: 11 }}>{v.created_at}</span>
                    </div>
                    {v.note && <div style={{ color: '#8f959e', fontSize: 12, marginBottom: 4 }}>{v.note}</div>}
                    <Space size={4}>
                      <Button type="link" size="small" style={{ padding: 0 }} onClick={() => handlePreviewVersion(v.version_id)}>预览</Button>
                      {!v.is_current && (
                        <Button type="link" size="small" danger style={{ padding: 0 }} onClick={() => handleRollback(v.version_id)}>
                          <RollbackOutlined /> 回退
                        </Button>
                      )}
                    </Space>
                  </div>
                ),
              }))}
            />
          )}
        </div>
      </div>
    </Drawer>
  )

  // ── 渲染：config.yaml 版本预览弹窗 ──────────────────────
  const renderVersionPreview = () => (
    <Modal
      title={`版本 ${versionPreview?.versionId} 内容`}
      open={!!versionPreview}
      onCancel={() => setVersionPreview(null)}
      footer={[<Button key="close" onClick={() => setVersionPreview(null)}>关闭</Button>]}
      width={800}
      getContainer={false}
      rootStyle={{ position: 'absolute' }}
    >
      <Input.TextArea
        value={versionPreview?.content || ''}
        readOnly
        autoSize={{ minRows: 10, maxRows: 30 }}
        style={{
          fontSize: 13, lineHeight: 1.7,
          fontFamily: "'SF Mono', Monaco, 'Cascadia Code', 'Consolas', monospace",
        }}
      />
    </Modal>
  )

  if (loading && !agent) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '60vh' }}>
        <Spin size="large" tip="加载中..." />
      </div>
    )
  }

  if (!agent) {
    return (
      <div style={{ padding: 24 }}>
        <Empty description="智能体不存在或加载失败">
          <Button type="primary" onClick={() => navigate('/agents')}>返回列表</Button>
        </Empty>
      </div>
    )
  }

  return (
    <div className="admin-panel" style={{ minHeight: '100%', display: 'flex', flexDirection: 'column', gap: 16, overflow: 'auto' }}>
      {/* 基本信息区 */}
      <div style={{ flexShrink: 0, padding: '4px 8px' }}>
        <div style={{ display: 'flex', gap: 16, alignItems: 'center', marginBottom: 20, flexWrap: 'wrap' }}>
          <Tooltip title="点击上传头像">
            <Upload {...avatarUploadProps} maxCount={1}>
              <div style={{ position: 'relative', width: 48, height: 48, borderRadius: 12, cursor: 'pointer' }}>
                <img
                  src={avatarPreview || undefined}
                  alt={agent.name}
                  style={{ width: 48, height: 48, borderRadius: 12, objectFit: 'cover', display: avatarPreview ? 'block' : 'none' }}
                />
                {!avatarPreview && (
                  <div style={{
                    width: 48, height: 48, borderRadius: 12,
                    background: 'linear-gradient(135deg, #7c6fe0 0%, #5a6fd6 100%)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    color: '#fff',
                  }}>
                    <RobotOutlined style={{ fontSize: 22 }} />
                  </div>
                )}
              </div>
            </Upload>
          </Tooltip>
          <div style={{ flex: 1, minWidth: 200 }}>
            <Space size={10} align="center" wrap>
              <Button
                type="text" size="small" icon={<LeftOutlined />}
                onClick={() => navigate('/agents')}
                style={{ padding: '0 4px', marginRight: 4, color: '#8f959e' }}
              />
              <span style={{ fontSize: 17, fontWeight: 700, color: '#1f2329' }}>{agent.name}</span>
              {agent.is_default && <Tag icon={<span>🔒</span>} color="blue" style={{ borderRadius: 6, marginBottom: 0 }}>默认</Tag>}
            </Space>
            <div style={{ fontSize: 12, color: '#8f959e', marginTop: 4 }}>
              {agent.description || '暂无描述'}
            </div>
          </div>
        </div>

        {/* 统计块：模型 / 技能数 / 工具数 / 创建时间 / 更新时间 */}
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
          gap: 12, marginBottom: 16,
        }}>
          {renderStat(<RobotOutlined />, agent.model || '未配置', '模型', 'linear-gradient(135deg, #7c6fe0 0%, #5a6fd6 100%)')}
          {renderStat(<AppstoreAddOutlined />, String(agent.skill_count ?? skills.length), '技能数', 'linear-gradient(135deg, #36cfc9 0%, #1890ff 100%)')}
          {renderStat(<ThunderboltOutlined />, String(agent.tool_count ?? tools.length), '工具数', 'linear-gradient(135deg, #ffa940 0%, #fa8c16 100%)')}
          {renderStat(<ClockCircleOutlined />, agent.created_at || '—', '创建时间', 'linear-gradient(135deg, #95de64 0%, #52c41a 100%)')}
          {renderStat(<ClockCircleOutlined />, agent.updated_at || '—', '更新时间', 'linear-gradient(135deg, #ff85c0 0%, #f759ab 100%)')}
        </div>

        {/* 路径 */}
        <Tooltip title={agent.path}>
          <div style={{ fontSize: 12, color: 'rgba(0, 0, 0, 0.4)', display: 'flex', alignItems: 'center', gap: 6 }}>
            <FolderOpenOutlined />
            <code style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{agent.path}</code>
          </div>
        </Tooltip>
      </div>

      {/* 分割线 */}
      <div style={{ height: 1, flexShrink: 0, background: '#e8eaed' }} />

      {/* 内容标签页 */}
      <div style={{
        flex: 1,
        minHeight: 0,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        padding: '0 8px',
      }}>
        <Tabs
          activeKey={activeTab}
          onChange={setActiveTab}
          className="agent-detail-tabs"
          style={{ height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column' }}
          items={[
            ...FILE_TABS.map((tab) => ({
              key: tab.key,
              label: <span><span style={{ marginRight: 6 }}>{tab.icon}</span>{tab.label}</span>,
              style: { height: '100%', minHeight: 0 },
              children: renderFileTab(tab),
            })),
            {
              key: 'skills',
              label: <span><BookOutlined style={{ marginRight: 6 }} />技能</span>,
              children: renderSkillGroups(),
            },
            {
              key: 'tools',
              label: <span><ToolOutlined style={{ marginRight: 6 }} />工具</span>,
              children: renderToolsTab(),
            },
            {
              key: 'model',
              label: <span><SettingOutlined style={{ marginRight: 6 }} />模型配置</span>,
              children: renderModelTab(),
            },
            {
              key: 'config',
              label: <span><CodeOutlined style={{ marginRight: 6 }} />config.yaml</span>,
              children: (
                <div style={{ padding: 16 }}>
                  <p style={{ color: '#8f959e', fontSize: 13, marginBottom: 12 }}>
                    点击右侧「编辑完整配置」按钮在抽屉中编辑智能体的 config.yaml 全文，支持格式校验和功能版本管理。
                  </p>
                  <Button type="primary" icon={<CodeOutlined />} onClick={handleOpenConfig}>
                    编辑完整配置
                  </Button>
                </div>
              ),
            },
          ]}
        />
      </div>

      {renderConfigDrawer()}
      {renderVersionPreview()}

      {/* 技能/工具详情弹层 */}
      <SkillDetailModal
        open={!!skillDetail}
        agentName={agentName}
        skill={skillDetail}
        onClose={() => setSkillDetail(null)}
        onFileChanged={() => loadCapabilities()}
      />
      <ToolDetailModal
        open={!!toolDetail}
        tool={toolDetail}
        onClose={() => setToolDetail(null)}
        onToggle={(tool, checked) => handleToggleTool(tool, checked)}
      />
    </div>
  )
}
