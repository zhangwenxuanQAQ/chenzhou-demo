import axios from 'axios'

const API_BASE = '/api'


/**
 * 通用 SSE 对话（fetch + ReadableStream）
 * 与后端 hermes_agent.service.chat_stream 的 openai 风格帧兼容。
 */
async function streamChat(base, path, body, {
  onDelta, onReason, onEvent, onToolStart, onToolEnd, onCorrect, onDone, onError,
}) {
  const apiKey = localStorage.getItem('apiKey') || ''
  const resp = await fetch(base + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-API-Key': apiKey },
    body: JSON.stringify(body),
  })
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`
    try {
      const j = await resp.json(); detail = j?.detail || detail
    } catch { /* ignore */ }
    throw new Error(detail)
  }
  const reader = resp.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  let firstFrame = true
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const lines = buf.split('\n')
    buf = lines.pop() ?? ''
    for (const rawLine of lines) {
      const line = rawLine.replace(/^\uFEFF/, '').trimStart()
      if (!line.startsWith('data:')) continue
      const data = line.slice(5).trim()
      if (!data) continue
      if (data === '[DONE]') continue
      let payload
      try { payload = JSON.parse(data) } catch { continue }
      if (firstFrame && (payload.session_id || payload.type === 'session')) {
        firstFrame = false
        onEvent?.({ type: 'session', session_id: payload.session_id })
      }
      if (payload.type && onEvent) { onEvent(payload); continue }
      // openai 风格帧：delta.content / delta.reasoning_content / finish_reason
      const delta = payload.choices?.[0]?.delta || {}
      if (delta.content)   onDelta?.(delta.content, path)
      if (delta.reasoning_content) onReason?.(delta.reasoning_content, path)
      if (payload.tool_start)  onToolStart?.(payload.tool_start, path)
      if (payload.tool_result) onToolEnd?.(payload.tool_result, path)
      if (payload.tool_call_id && payload.type === 'tool_result') onToolEnd?.(payload, path)
      if (payload.finish_reason && payload.finish_reason !== 'stop') {
        const msg = payload.finish_reason || 'Aborted'
        onCorrect?.({ final_answer: payload.final_answer || '', error: msg, path })
        onError?.(new Error(msg), path)
        break
      }
      // done frame：合并到顶层 { done: true, content, reasoning_content, usage }
      if (payload.done && payload.content !== undefined) {
        onDone?.(payload, path)
        break
      }
    }
  }
}

// 通用 multipart SSE 流：上传文件 + 字段 + 流式响应
async function streamMultipartChat(base, path, fd, {
  onDelta, onReason, onItems, onEvent, onDone, onError,
}) {
  const apiKey = localStorage.getItem('apiKey') || ''
  const resp = await fetch(base + path, {
    method: 'POST',
    headers: { 'X-API-Key': apiKey },
    body: fd,
  })
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`
    try {
      const j = await resp.json(); detail = j?.detail || detail
    } catch { /* ignore */ }
    throw new Error(detail)
  }
  const reader = resp.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const lines = buf.split('\n')
    buf = lines.pop() ?? ''
    for (const rawLine of lines) {
      const line = rawLine.replace(/^\uFEFF/, '').trimStart()
      if (!line.startsWith('data:')) continue
      const data = line.slice(5).trim()
      if (!data) continue
      if (data === '[DONE]') { onDone?.(); return }
      let payload
      try { payload = JSON.parse(data) } catch { continue }
      if (payload.error) { onError?.(new Error(payload.error)); return }
      if (payload.items !== undefined) { onItems?.(payload.items, payload); continue }
      // 单字段增量
      if (payload.content)   onDelta?.(payload.content)
      if (payload.reasoning) onReason?.(payload.reasoning)
      if (payload.message)   onEvent?.(payload)
    }
  }
  onDone?.()
}

// 通用 JSON 请求体的 SSE 流（用于表单布局智能编辑）
async function streamJsonChat(base, path, body, {
  onDelta, onReason, onEvent, onDone, onError,
}) {
  const apiKey = localStorage.getItem('apiKey') || ''
  const resp = await fetch(base + path, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-API-Key': apiKey,
    },
    body: JSON.stringify(body),
  })
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`
    try {
      const j = await resp.json(); detail = j?.detail || detail
    } catch { /* ignore */ }
    throw new Error(detail)
  }
  const reader = resp.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const lines = buf.split('\n')
    buf = lines.pop() ?? ''
    for (const rawLine of lines) {
      const line = rawLine.replace(/^\uFEFF/, '').trimStart()
      if (!line.startsWith('data:')) continue
      const data = line.slice(5).trim()
      if (!data) continue
      if (data === '[DONE]') { onDone?.(); return }
      let payload
      try { payload = JSON.parse(data) } catch { continue }
      if (payload.error) { onError?.(new Error(payload.error)); return }
      if (payload.content) onDelta?.(payload.content)
      if (payload.reasoning) onReason?.(payload.reasoning)
      if (payload.edits !== undefined || payload.message !== undefined) onEvent?.(payload)
    }
  }
  onDone?.()
}

const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000
})

// Request interceptor - add API key
api.interceptors.request.use((config) => {
  const apiKey = localStorage.getItem('apiKey')
  if (apiKey) {
    config.headers['X-API-Key'] = apiKey
  }
  return config
})

// Response interceptor
api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('apiKey')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

export const apiClient = {
  // Auth
  login: (data) => api.post('/auth/login', data),
  register: (data) => api.post('/auth/register', data),
  getMe: () => api.get('/users/me'),

  // Users
  getUsers: () => api.get('/users'),
  getUser: (id) => api.get(`/users/${id}`),
  updateUser: (id, data) => api.put(`/users/${id}`, data),
  updateUserPassword: (id, data) => api.put(`/users/${id}/password`, data),
  toggleUserStatus: (id) => api.post(`/users/${id}/toggle-status`),
  regenerateApiKey: (id) => api.post(`/users/${id}/regenerate-api-key`),

  // LLM Models
  getModels: () => api.get('/models'),
  getModel: (id) => api.get(`/models/${id}`),
  createModel: (data) => api.post('/models', data),
  updateModel: (id, data) => api.put(`/models/${id}`, data),
  deleteModel: (id) => api.delete(`/models/${id}`),
  testModelById: (id) => api.post(`/models/${id}/test`, {}, { timeout: 120000 }),
  testModelConfig: (data) => api.post('/models/test', data, { timeout: 120000 }),
  autoGenerateModel: (data) => api.post('/models/auto-generate', data, { timeout: 30000 }),
  setDefaultModel: (id) => api.post(`/models/${id}/set-default`),

  // Agents (智能体 - hermes 实现)
  getAgents: () => api.get('/agents'),
  getAgent: (name) => api.get(`/agents/${name}`),
  createAgent: (data) => api.post('/agents', data),
  updateAgent: (name, data) => api.put(`/agents/${name}`, data),
  renameAgent: (name, data) => api.post(`/agents/${name}/rename`, data),
  deleteAgent: (name) => api.delete(`/agents/${name}`),
  getAgentFile: (name, type) => api.get(`/agents/${name}/file/${type}`),
  putAgentFile: (name, type, content) => api.put(`/agents/${name}/file/${type}`, { content }),
  getAgentModel: (name) => api.get(`/agents/${name}/model`),
  putAgentModel: (name, data) => api.put(`/agents/${name}/model`, data),
  getAgentAvatarUrl: (name) => API_BASE + `/agents/${name}/avatar`,
  uploadAgentAvatar: (name, file) => {
    const fd = new FormData()
    fd.append('file', file)
    const apiKey = localStorage.getItem('apiKey') || ''
    return api.post(`/agents/${name}/avatar`, fd, {
      headers: { 'Content-Type': 'multipart/form-data', 'X-API-Key': apiKey },
    })
  },
  deleteAgentAvatar: (name) => api.delete(`/agents/${name}/avatar`),
  getAgentSkills: (name) => api.get(`/agents/${name}/skills`),
  createAgentSkill: (name, data) => api.post(`/agents/${name}/skills`, data),
  deleteAgentSkill: (name, category, dir) => api.delete(`/agents/${name}/skills/${category}/${encodeURIComponent(dir)}`),
  toggleAgentSkill: (name, category, dir, enabled) => api.post(`/agents/${name}/skills/${category}/${encodeURIComponent(dir)}/toggle`, { enabled }),
  // 技能文件（目录树 / 文件读写）
  getAgentSkillTree: (name, category, dir) =>
    api.get(`/agents/${name}/skills/${category}/${encodeURIComponent(dir)}/tree`),
  getAgentSkillFile: (name, category, dir, path) =>
    api.get(`/agents/${name}/skills/${category}/${encodeURIComponent(dir)}/file`, { params: { path } }),
  putAgentSkillFile: (name, category, dir, path, content) =>
    api.put(`/agents/${name}/skills/${category}/${encodeURIComponent(dir)}/file`, { path, content }),
  deleteAgentSkillFile: (name, category, dir, path) =>
    api.delete(`/agents/${name}/skills/${category}/${encodeURIComponent(dir)}/file`, { data: { path } }),
  getAgentTools: (name) => api.get(`/agents/${name}/tools`),
  toggleAgentTool: (name, tool, enabled) => api.post(`/agents/${name}/tools/${encodeURIComponent(tool)}/toggle`, { enabled }),
  // 会话 / 对话
  createAgentConversation: (name, data) => api.post(`/agents/${name}/conversations`, data),
  listAgentConversations: (name, params = {}) => api.get(`/agents/${name}/conversations`, { params }),
  getAgentConversationMessages: (name, sessionId) =>
    api.get(`/agents/${name}/conversations/${encodeURIComponent(sessionId)}/messages`),
  postAgentChatMessage: (name, sessionId, data) =>
    api.post(`/agents/${name}/conversations/${encodeURIComponent(sessionId)}/messages`, data),
  deleteAgentConversation: (name, sessionId) =>
    api.delete(`/agents/${name}/conversations/${encodeURIComponent(sessionId)}`),
  getAgentBots: (name) => api.get(`/agents/${name}/bots`),
  // SSE 自由对话（chat / chat/stream 合并为单端点，openai 风格帧 + 业务 done）
  chatWithAgent: (name, { sessionId, hero, file_id }, handlers) =>
    streamChat(API_BASE, `/agents/${name}/chat`,
      { session_id: sessionId, hero, file_id }, handlers),

  // Bots (智能体可选而)
  getBots: (agent_id = null, agent_name = null) => {
    const params = {}
    if (agent_id) params.agent_id = agent_id
    if (agent_name) params.agent_name = agent_name
    return api.get('/bots', { params })
  },
  getBotsPublished: () => api.get('/bots/published'),
  getBot: (id) => api.get(`/bots/${id}`),
  createBot: (data) => api.post('/bots', data),
  updateBot: (id, data) => api.put(`/bots/${id}`, data),
  deleteBot: (id) => api.delete(`/bots/${id}`),
  publishBot: (id) => api.post(`/bots/${id}/publish`),
  unpublishBot: (id) => api.post(`/bots/${id}/unpublish`),

  // Form Items
  getFormItems: (category) => api.get('/forms/items', { params: { category } }),
  getFormItem: (id) => api.get(`/forms/items/${id}`),
  createFormItem: (data) => api.post('/forms/items', data),
  createFormItemsBatch: (items) => api.post('/forms/items/batch', { items }),
  updateFormItem: (id, data) => api.put(`/forms/items/${id}`, data),
  deleteFormItem: (id) => api.delete(`/forms/items/${id}`),

  // Form Templates
  getTemplates: (entityType) => api.get('/forms/templates', { params: { entity_type: entityType } }),
  getTemplate: (id) => api.get(`/forms/templates/${id}`),
  createTemplate: (data) => api.post('/forms/templates', data),
  updateTemplate: (id, data) => api.put(`/forms/templates/${id}`, data),
  deleteTemplate: (id) => api.delete(`/forms/templates/${id}`),

  // Form Versions
  getVersion: (templateId) => api.get(`/forms/templates/${templateId}/versions`),
  publishTemplate: (templateId, version) => api.post(`/forms/templates/${templateId}/publish`, { version }),
  createTemplateVersion: (templateId, data) => api.post(`/forms/templates/${templateId}/versions`, data),

  // Form AI
  aiRecognizeItems: (data) => api.post('/forms/ai/recognize-items', data),
  aiGenerateLayout: (data) => api.post('/forms/ai/generate-layout', data),
  generateLayoutFromItems: (items, opts = {}) =>
    api.post('/forms/ai/generate-layout', {
      items,
      title: opts.title || '企业年度数据填报',
      linkage: opts.linkage || [],
      layout_pref: 'default-from-items',
    }),
  refreshLayoutRules: (html, linkage) =>
    api.post('/forms/ai/refresh-rules', { html, linkage: linkage || [] }),
  aiRecognizeItemsStream: (data, handlers) =>
    streamMultipartChat(API_BASE, '/forms/ai/recognize-items/stream', data, handlers),
  aiEditLayoutStream: (body, handlers) =>
    streamJsonChat(API_BASE, '/forms/ai/edit-layout/stream', body, handlers),
  getAgents: () => api.get('/agents'),

  // Filling
  selectForm: (templateId) => api.post(`/filling/select-form/${templateId}`),
  getRecord: (id) => api.get(`/filling/record/${id}`),
  saveRecord: (id, data) => api.put(`/filling/record/${id}`, data),
  getRecordFields: (recordId) => api.get(`/filling/record/${recordId}/fields`),
  getFillingModels: () => api.get('/filling/models'),
  /**
   * 智能填报流式对话（SSE，支持选择模型 + 表单联动）
   * body: {record_id, question, model_id, session_id?, file_id?}
   * handlers: {onSession, onDelta, onDone, onError}
   */
  fillingChatStream: (body, handlers) => streamChat(API_BASE, '/filling/chat/stream', body, handlers),
  uploadFile: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/filling/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
  },

  // QA
  getSessions: (botId) => api.get('/qa/sessions', { params: { bot_id: botId } }),
  getSession: (id) => api.get(`/qa/sessions/${id}`),
  createQaSession: (data) => api.post('/qa/sessions', data),
  deleteQaSession: (id) => api.delete(`/qa/sessions/${id}`),
  getMessages: (sessionId) => api.get(`/qa/sessions/${sessionId}/messages`),
  qaChat: (data) => api.post('/qa/chat', data),

  // Supervision
  getSupervisionTasks: (filters = {}) => api.get('/supervision/tasks', { params: filters }),
  getSupervisionStats: () => api.get('/supervision/stats'),
  createTask: (data) => api.post('/supervision/tasks', data),
  updateTask: (id, data) => api.put(`/supervision/tasks/${id}`, data),
  deleteTask: (id) => api.delete(`/supervision/tasks/${id}`),
  assignTask: (id, assignee) => api.post(`/supervision/tasks/${id}/assign`, { assignee }),
  updateTaskStatus: (id, status) => api.put(`/supervision/tasks/${id}/status`, { status }),
  getClassification: () => api.get('/supervision/classification'),

  // Reports
  getReports: () => api.get('/reports'),
  getReport: (id) => api.get(`/reports/${id}`),
  generateReport: (data) => api.post('/reports/generate', data),
  deleteReport: (id) => api.delete(`/reports/${id}`),

  // Knowledge Base
  getKbDocuments: (category) => api.get('/kb', { params: { category } }),
  searchKb: (q) => api.get('/kb/search', { params: { q } }),
  addKbDoc: (data) => api.post('/kb', data),
  uploadKbFile: (formData) => api.post('/kb/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } }),
  deleteKbDoc: (id) => api.delete(`/kb/${id}`),
  // ── 智能体 config.yaml ─────────────────────────────
  getConfigYaml: (name) => api.get(`/agents/${name}/config`),
  saveConfigYaml: (name, content, label = '', note = '') =>
    api.put(`/agents/${name}/config`, { content, label, note }),
  getConfigHistory: (name) => api.get(`/agents/${name}/config/history`),
  getConfigVersion: (name, versionId) => api.get(`/agents/${name}/config/history/${versionId}`),
  rollbackConfig: (name, versionId) => api.post(`/agents/${name}/config/history/${versionId}/rollback`),
}

export default apiClient
