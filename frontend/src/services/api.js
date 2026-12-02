import axios from 'axios'

const API_BASE = '/api'


/**
 * 通用 SSE 对话（fetch + ReadableStream）
 * 与后端 hermes_agent.service.chat_stream 的 openai 风格帧兼容。
 */
async function streamChat(base, path, body, {
  onDelta, onReason, onEvent, onToolStart, onToolEnd, onCorrect, onDone, onError, signal,
}) {
  const apiKey = localStorage.getItem('apiKey') || ''
  const resp = await fetch(base + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-API-Key': apiKey },
    body: JSON.stringify(body),
    signal,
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
  let finished = false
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
      if (payload.type) {
        // 业务帧：delta / done / error / reasoning / session / items（区分 type，避免被 openai 帧同义抢走）
        switch (payload.type) {
          case 'delta': onDelta?.(payload.content || '', path); continue
          case 'reasoning': onReason?.(payload.content || '', path); continue
          case 'done': finished = true; onDone?.(payload, path); break
          case 'error': finished = true; onError?.(new Error(payload.error || 'unknown error'), path); break
          default: onEvent?.(payload)
        }
        continue
      }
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
        finished = true
        onDone?.(payload, path)
        break
      }
    }
  }
  // 连接异常结束且后端未发 done/error 时，避免前端一直停在「正在思考」
  if (!finished) onDone?.({ answer: '' }, path)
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
      const hash = window.location.hash || ''
      const target = hash.startsWith('#/u/') || hash === '#/demo' || hash.startsWith('#/demo/')
        ? '#/login'
        : '#/system/login'
      if (hash !== target) window.location.hash = target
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
  // 联络员/经营者登录：填写统一社会信用代码/注册号后查询账户资料
  lookupAccountByCreditCode: (code) => api.get('/auth/account-lookup', { params: { credit_code: code } }),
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
  // 支持 { category, template_id, keyword }；兼容旧调用 getFormItems(category, templateId)
  getFormItems: (categoryOrParams, templateId) => api.get('/forms/items', {
    params: (categoryOrParams && typeof categoryOrParams === 'object')
      ? categoryOrParams
      : { category: categoryOrParams, template_id: templateId },
  }),
  getFormItem: (id) => api.get(`/forms/items/${id}`),
  createFormItem: (data) => api.post('/forms/items', data),
  createFormItemsBatch: (items, templateId) => api.post('/forms/items/batch', { items, template_id: templateId }),
  updateFormItem: (id, data) => api.put(`/forms/items/${id}`, data),
  deleteFormItem: (id) => api.delete(`/forms/items/${id}`),

  // Form Templates
  // 支持 { entity_type, keyword }；兼容旧调用 getTemplates(entityTypeString)
  getTemplates: (params = {}) => api.get('/forms/templates', {
    params: typeof params === 'string' ? { entity_type: params } : (params || {}),
  }),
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

  // 年度报告（对外演示门户）
  listAnnualReports: () => api.get('/annual-reports/'),
  createAnnualReport: (data) => api.post('/annual-reports/', data),
  updateAnnualReport: (id, data) => api.put(`/annual-reports/${id}`, data),
  deleteAnnualReport: (id) => api.delete(`/annual-reports/${id}`),
  getAnnualReportHistoryMatches: (id) => api.get(`/annual-reports/${id}/history-matches`),
  getAnnualReportDetail: (id) => api.get(`/annual-reports/${id}/detail`),
  downloadAnnualReportPdf: (id) => api.get(`/annual-reports/${id}/pdf`, { responseType: 'blob' }),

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

  // 填报流程 (Filling Flow)
  listFillingFlows: (params = {}) => api.get('/filling/flows', { params }),
  createFillingFlow: (data) => api.post('/filling/flows', data),
  deleteFillingFlows: (ids) => api.delete('/filling/flows', { data: { ids } }),
  getFillingFlow: (id) => api.get(`/filling/flows/${id}`),
  saveFillingFlow: (id, data) => api.put(`/filling/flows/${id}/save`, data),
  getFillingFlowMessages: (id) => api.get(`/filling/flows/${id}/messages`),
  // 模板版本列表（供流程新建时选择版本）
  listTemplateVersions: (templateId) => api.get(`/forms/templates/${templateId}/versions`),

  // 平台数据双向同步
  getContextSnapshot: (params = {}) => api.get('/context/snapshot', { params }),
  syncContext: (data) => api.post('/context/sync', data),

  // 分级分类监管
  listSupervisionSubjects: (params = {}) => api.get('/supervision/subjects', { params }),
  listSupervisionRules: () => api.get('/supervision/rules'),
  listSupervisionTasks: () => api.get('/supervision/tasks'),
  generateSupervisionTasks: (data) => api.post('/supervision/tasks/generate', data),
  updateSupervisionTask: (id, data) => api.put(`/supervision/tasks/${id}`, data),
  saveSupervisionFinding: (id, data) => api.post(`/supervision/tasks/${id}/finding`, data),
  supervisionStats: () => api.get('/supervision/stats'),
  supervisionModel: () => api.get('/supervision/model'),
  supervisionSubject: (id) => api.get(`/supervision/subjects/${id}`),
  supervisionStatistics: () => api.get('/supervision/statistics'),
  supervisionCreditRisk: () => api.get('/supervision/credit-risk/overview'),
  supervisionSubmissions: () => api.get('/supervision/credit-risk/submissions'),
  batchSupervisionTasks: (data) => api.post('/supervision/tasks/batch', data),

  // 集团化申报
  groupOverview: () => api.get('/group/overview'),
  groupBatchSubmit: (ids) => api.post('/group/batch-submit', { ids }),
  groupBatchWithdraw: (ids) => api.post('/group/batch-withdraw', { ids }),
  groupBatchUpdate: (data) => api.post('/group/batch-update', data),

  // 决策大屏
  dashboardOverview: (params = {}) => api.get('/dashboard/overview', { params }),
  dashboardBrief: () => api.get('/dashboard/brief'),

  // 系统管理：日志 / 参数 / 数据安全
  systemLogs: (params = {}) => api.get('/system/logs', { params }),
  systemParams: () => api.get('/system/params'),
  updateSystemParam: (key, value) => api.put(`/system/params/${key}`, { value }),
  dataSecurity: () => api.get('/system/data-security'),

  // 报告中心
  listReportTemplates: () => api.get('/reports/templates'),
  generateReport: (data) => api.post('/reports/generate', data),
  listReports: () => api.get('/reports/'),
  getReport: (id) => api.get(`/reports/${id}`),
  regenerateReportSection: (id, data) => api.put(`/reports/${id}/section`, data),
  updateReportSectionContent: (id, data) => api.put(`/reports/${id}/section/content`, data),
  exportReport: (id, format = 'docx') => api.get(`/reports/${id}/export`, {
    params: { format }, responseType: 'blob',
  }),
  deleteReport: (id) => api.delete(`/reports/${id}`),

  // 部门接口取数
  listIntegrationSources: () => api.get('/integration/sources'),
  fetchIntegrationSources: (data) => api.post('/integration/fetch', data),
  listIntegrationCalls: (params = {}) => api.get('/integration/calls', { params }),
  integrationSuggestions: (params = {}) => api.get('/integration/suggestions', { params }),

  // 六个扩展页
  listExtensionPages: () => api.get('/extensions/pages'),
  getExtensionPage: (page) => api.get(`/extensions/${page}`),
  generateExtensionContent: (data) => api.post('/extensions/generate', data),

  // QA
  getSessions: (botId) => api.get('/qa/sessions', { params: { bot_id: botId } }),
  getSession: (id) => api.get(`/qa/sessions/${id}`),
  createQaSession: (data) => api.post('/qa/sessions', data),
  deleteQaSession: (id) => api.delete(`/qa/sessions/${id}`),
  getMessages: (sessionId) => api.get(`/qa/sessions/${sessionId}/messages`),
  qaChat: (data) => api.post('/qa/chat', data),
  /** 人工模式：转接/结束事件落库，返回客服信息 */
  humanEvent: (data) => api.post('/qa/human/event', data),
  /** 人工模式：用户问题与人工回复落库（可传 replace_from_message_id 覆盖重答） */
  humanChat: (data) => api.post('/qa/human/chat', data),
  /**
   * 智能问答流式对话（Hermes）：thinking / tool_start / tool_result / delta / done
   */
  qaChatStream: (data, handlers) => streamChat(API_BASE, '/qa/chat/stream', data, handlers),
  uploadQaFile: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/qa/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  /** 下载聊天消息中保存的上传附件（blob + 登录态，避免 URL 直接暴露 API Key） */
  downloadQaFile: async (fileId, filename) => {
    const blob = await api.get('/qa/file', {
      params: { file_id: fileId }, responseType: 'blob',
    })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename || '附件'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  },

  // QA 流程会话（每个流程存储自己的会话列表）
  listQaFlowSessions: (formRecordId) => api.get('/qa/flow/sessions', { params: { form_record_id: formRecordId } }),
  createQaFlowSession: (data) => api.post('/qa/flow/sessions', data),
  getQaFlowSessionMessages: (id) => api.get(`/qa/flow/sessions/${id}/messages`),
  deleteQaFlowSession: (id) => api.delete(`/qa/flow/sessions/${id}`),

  // Knowledge Base（旧版扁平文档接口，保留兼容）
  getKbDocuments: (category) => api.get('/kb', { params: { category } }),
  searchKb: (q) => api.get('/kb/search', { params: { q } }),
  addKbDoc: (data) => api.post('/kb', data),
  uploadKbFile: (formData) => api.post('/kb/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } }),
  deleteKbDoc: (id) => api.delete(`/kb/${id}`),

  // ── 知识库（目录树 + 文件 + 技能同步） ─────────────────────────────
  kbTree: () => api.get('/knowledge/tree'),
  kbFiles: (params = {}) => api.get('/knowledge/files', { params }),
  kbFileContent: (id) => api.get(`/knowledge/files/${id}/content`),
  kbDownloadFile: (id) => api.get(`/knowledge/files/${id}/download`, { responseType: 'blob' }),
  kbCreateDir: (data) => api.post('/knowledge/dirs', data),
  kbRenameDir: (id, data) => api.put(`/knowledge/dirs/${id}/rename`, data),
  kbMoveDir: (id, data) => api.put(`/knowledge/dirs/${id}/move`, data),
  kbDeleteDir: (id) => api.delete(`/knowledge/dirs/${id}`),
  kbUploadDir: (formData) => api.post('/knowledge/dirs/upload', formData, { timeout: 120000 }),
  kbUploadFiles: (formData) => api.post('/knowledge/files/upload', formData, { timeout: 120000 }),
  kbCreateTextFile: (data) => api.post('/knowledge/files/text', data),
  kbUpdateFile: (id, data) => api.put(`/knowledge/files/${id}`, data),
  kbDeleteFile: (id) => api.delete(`/knowledge/files/${id}`),
  kbSkillStatus: () => api.get('/knowledge/skill'),
  kbSync: () => api.post('/knowledge/sync'),
  // ── 智能体 config.yaml ─────────────────────────────
  getConfigYaml: (name) => api.get(`/agents/${name}/config`),
  saveConfigYaml: (name, content, label = '', note = '') =>
    api.put(`/agents/${name}/config`, { content, label, note }),
  getConfigHistory: (name) => api.get(`/agents/${name}/config/history`),
  getConfigVersion: (name, versionId) => api.get(`/agents/${name}/config/history/${versionId}`),
  rollbackConfig: (name, versionId) => api.post(`/agents/${name}/config/history/${versionId}/rollback`),

  // 菜单树（受角色授权过滤后返回；Layout 用）
  getMenuTree: () => api.get('/menu-tree'),

  // ── 用户中心（我的信息 / 修改密码 / 历史填报） ───────────────────
  getMe: () => api.get('/users/me'),
  updateMe: (data) => api.patch('/users/me', data),
  changeMyPassword: (data) => api.post('/users/me/password', data),
  getMyRecords: () => api.get('/users/me/records'),
  deleteMyRecord: (id) => api.delete(`/users/me/records/${encodeURIComponent(id)}`),
  batchDeleteMyRecords: (ids) => api.delete('/users/me/records', { data: { ids } }),

  // ── 角色管理 ─────────────────────────────
  getRoles: () => api.get('/roles'),
  createRole: (data) => api.post('/roles', data),
  updateRole: (name, data) => api.put(`/roles/${encodeURIComponent(name)}`, data),
  deleteRole: (name) => api.delete(`/roles/${encodeURIComponent(name)}`),
  getRoleMenusTree: () => api.get('/roles/menus'),
}

export default apiClient
