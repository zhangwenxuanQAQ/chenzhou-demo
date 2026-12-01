import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react'
import {
  Tree, Table, Button, Space, Tag, Modal, Input, message, Tooltip,
  Popconfirm, Empty, Spin, Breadcrumb, Typography
} from 'antd'
import {
  FolderOutlined, FolderOpenOutlined, FolderAddOutlined, FileTextOutlined,
  FilePdfOutlined, FileMarkdownOutlined, FileWordOutlined, FileExcelOutlined,
  FileImageOutlined, FileOutlined, PlusOutlined, EditOutlined, DeleteOutlined,
  UploadOutlined, ReloadOutlined, SyncOutlined, SearchOutlined, BookOutlined,
  CloudUploadOutlined, SaveOutlined, InboxOutlined, DatabaseOutlined,
  RightOutlined, HomeOutlined, DragOutlined, DownloadOutlined
} from '@ant-design/icons'
import apiClient from '../services/api'
import './KbPage.css'

const { Text } = Typography

const TEXT_EXTS = new Set([
  'txt', 'md', 'markdown', 'csv', 'json', 'yaml', 'yml', 'xml', 'html', 'htm',
  'log', 'ini', 'conf', 'py', 'js', 'ts', 'jsx', 'tsx', 'css', 'sql', 'sh',
  'bat', 'properties', 'rst', 'tex', 'toml',
])

const SOURCE_LABEL = {
  upload: { text: '本地上传', color: 'blue' },
  dir_upload: { text: '目录上传', color: 'purple' },
  manual: { text: '手动创建', color: 'green' },
}

function fileIcon(name, ext) {
  const e = (ext || name?.split('.').pop() || '').toLowerCase()
  if (e === 'pdf') return <FilePdfOutlined style={{ color: '#f5222d' }} />
  if (e === 'md' || e === 'markdown') return <FileMarkdownOutlined style={{ color: '#52c41a' }} />
  if (['doc', 'docx'].includes(e)) return <FileWordOutlined style={{ color: '#1677ff' }} />
  if (['xls', 'xlsx', 'csv'].includes(e)) return <FileExcelOutlined style={{ color: '#389e0d' }} />
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp'].includes(e)) return <FileImageOutlined style={{ color: '#fa8c16' }} />
  if (TEXT_EXTS.has(e)) return <FileTextOutlined style={{ color: '#1677ff' }} />
  return <FileOutlined style={{ color: '#8c8c8c' }} />
}

function humanSize(size) {
  const n = Number(size || 0)
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / 1024 / 1024).toFixed(1)} MB`
}

const dirIdOf = (key) => (key === 'root' ? 0 : Number(String(key).replace('dir-', '')))

export default function KbPage() {
  const [treeData, setTreeData] = useState([])
  const [flatDirs, setFlatDirs] = useState([])
  const [stats, setStats] = useState({})
  const [selectedKey, setSelectedKey] = useState('root')
  const [expandedKeys, setExpandedKeys] = useState(['root'])
  const [files, setFiles] = useState([])
  const [treeLoading, setTreeLoading] = useState(false)
  const [filesLoading, setFilesLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [syncing, setSyncing] = useState(false)
  const [keyword, setKeyword] = useState('')

  // 弹窗状态
  const [dirModal, setDirModal] = useState({ open: false, mode: 'create', id: 0, parentId: 0, name: '' })
  const [textModal, setTextModal] = useState({ open: false, name: '', content: '' })
  const [renameModal, setRenameModal] = useState({ open: false, id: 0, name: '' })
  const [viewModal, setViewModal] = useState({ open: false, file: null, content: '', isText: false, loading: false, saving: false })

  const fileInputRef = useRef(null)
  const dirInputRef = useRef(null)

  // webkitdirectory 不是标准 React prop，挂载后直接写到 DOM 上
  useEffect(() => {
    const el = dirInputRef.current
    if (el) {
      el.setAttribute('webkitdirectory', '')
      el.setAttribute('directory', '')
    }
  }, [])

  const selectedDirId = dirIdOf(selectedKey)

  const dirMap = useMemo(() => {
    const m = {}
    flatDirs.forEach(d => { m[d.id] = { parent_id: d.parent_id, name: d.name, file_count: d.file_count, total_file_count: d.total_file_count } })
    return m
  }, [flatDirs])

  const breadcrumb = useMemo(() => {
    const parts = []
    let cur = selectedDirId
    const guard = new Set()
    while (cur && dirMap[cur] && !guard.has(cur)) {
      guard.add(cur)
      parts.unshift(dirMap[cur].name)
      cur = dirMap[cur].parent_id
    }
    return ['知识库根目录', ...parts]
  }, [selectedDirId, dirMap])

  const selectedDirName = selectedDirId === 0 ? '知识库根目录' : (dirMap[selectedDirId]?.name || '知识库根目录')

  const loadTree = useCallback(async () => {
    setTreeLoading(true)
    try {
      const res = await apiClient.kbTree()
      const data = res.data || {}
      setTreeData(data.tree || [])
      setFlatDirs(data.dirs || [])
      setStats(data.stats || {})
      // 选中目录若已被删除，回落到根目录
      const keys = new Set((data.dirs || []).map(d => `dir-${d.id}`))
      keys.add('root')
      setSelectedKey(prev => (keys.has(prev) ? prev : 'root'))
    } catch (e) {
      message.error(e?.response?.data?.detail || '知识库目录加载失败')
    } finally {
      setTreeLoading(false)
    }
  }, [])

  const loadFiles = useCallback(async (dirId) => {
    setFilesLoading(true)
    try {
      const res = await apiClient.kbFiles({ dir_id: dirId })
      setFiles(res.data || [])
    } catch (e) {
      message.error(e?.response?.data?.detail || '文件列表加载失败')
    } finally {
      setFilesLoading(false)
    }
  }, [])

  useEffect(() => { loadTree() }, [loadTree])
  useEffect(() => { loadFiles(selectedDirId) }, [selectedDirId, loadFiles])

  const reload = useCallback(async (dirId = selectedDirId) => {
    await loadTree()
    await loadFiles(dirId)
  }, [loadTree, loadFiles, selectedDirId])

  // ── 目录树渲染 ────────────────────────────────────────────────────────
  const renderTitle = (node) => (
    <div className={`kb-tree-title ${node.is_root ? 'is-root' : ''}`}>
      {node.is_root
        ? <DatabaseOutlined className="kb-tree-folder root" />
        : (expandedKeys.includes(node.key)
          ? <FolderOpenOutlined className="kb-tree-folder" />
          : <FolderOutlined className="kb-tree-folder" />)}
      <span className="kb-tree-name" title={node.name}>{node.name}</span>
      <Tooltip title="该目录及子目录下的文件总数">
        <span className="kb-tree-count">{node.total_file_count}</span>
      </Tooltip>
      {!node.is_root && <DragOutlined className="kb-tree-drag" />}
    </div>
  )

  const toTreeNodes = (nodes) => (nodes || []).map(n => {
    const kids = n.children || []
    return {
      key: n.key,
      title: renderTitle(n),
      draggable: !!n.draggable,
      selectable: true,
      isLeaf: kids.length === 0,
      children: kids.length ? toTreeNodes(kids) : undefined,
      // 保留原始节点，onDrop 时可用
      raw: n,
    }
  })

  const antdTreeData = useMemo(() => toTreeNodes(treeData), [treeData, expandedKeys, selectedKey])

  // 判断 candidate 是否是 ancestor 的后代（含自身）
  const isSelfOrDescendant = (candidateId, ancestorId) => {
    if (!candidateId) return false
    let cur = candidateId
    const guard = new Set()
    while (cur && !guard.has(cur)) {
      if (cur === ancestorId) return true
      guard.add(cur)
      cur = dirMap[cur]?.parent_id || 0
    }
    return false
  }

  const allowDrop = ({ dragNode, dropNode }) => {
    if (dragNode.key === 'root') return false
    const dragId = dirIdOf(dragNode.key)
    const dropId = dirIdOf(dropNode.key)
    return !isSelfOrDescendant(dropId, dragId)
  }

  const handleDrop = async (info) => {
    const dragKey = info.dragNode?.key
    if (!dragKey || dragKey === 'root') return
    const dragId = dirIdOf(dragKey)
    const dropKey = info.node?.key || 'root'
    const dropToGap = info.dropToGap
    let newParent
    if (!dropToGap) {
      newParent = dirIdOf(dropKey)
    } else {
      if (dropKey === 'root') { message.warning('根目录没有同级位置'); return }
      newParent = dirMap[dirIdOf(dropKey)]?.parent_id ?? 0
    }
    if (isSelfOrDescendant(newParent, dragId)) {
      message.warning('不能把目录移动到自身或其子目录下')
      return
    }
    const oldParent = dirMap[dragId]?.parent_id ?? 0
    if (oldParent === newParent) {
      message.info('目录未发生移动')
      return
    }
    try {
      await apiClient.kbMoveDir(dragId, { parent_id: newParent })
      message.success(`已移动到「${newParent === 0 ? '知识库根目录' : dirMap[newParent]?.name || ''}」`)
      if (newParent) setExpandedKeys(prev => Array.from(new Set([...prev, `dir-${newParent}`])))
      await reload()
    } catch (e) {
      message.error(e?.response?.data?.detail || '移动失败')
    }
  }

  // ── 目录操作 ──────────────────────────────────────────────────────────
  const openCreateDir = (parentId = selectedDirId) =>
    setDirModal({ open: true, mode: 'create', id: 0, parentId, name: '' })

  const openRenameDir = () => {
    if (selectedDirId === 0) { message.warning('根目录不可重命名'); return }
    setDirModal({ open: true, mode: 'rename', id: selectedDirId, parentId: dirMap[selectedDirId]?.parent_id || 0, name: selectedDirName })
  }

  const submitDirModal = async () => {
    const name = (dirModal.name || '').trim()
    if (!name) { message.warning('请输入目录名称'); return }
    try {
      if (dirModal.mode === 'create') {
        await apiClient.kbCreateDir({ parent_id: dirModal.parentId, name })
        message.success('目录已创建')
        if (dirModal.parentId) setExpandedKeys(prev => Array.from(new Set([...prev, `dir-${dirModal.parentId}`])))
      } else {
        await apiClient.kbRenameDir(dirModal.id, { name })
        message.success('目录已重命名')
      }
      setDirModal({ ...dirModal, open: false })
      await reload()
    } catch (e) {
      message.error(e?.response?.data?.detail || '操作失败')
    }
  }

  const handleDeleteDir = async () => {
    if (selectedDirId === 0) { message.warning('根目录不可删除'); return }
    try {
      const res = await apiClient.kbDeleteDir(selectedDirId)
      const d = res.data || {}
      message.success(`已删除 ${d.deleted_dirs || 0} 个目录、${d.deleted_files || 0} 个文件`)
      setSelectedKey('root')
      await reload(0)
    } catch (e) {
      message.error(e?.response?.data?.detail || '删除失败')
    }
  }

  // ── 上传 ──────────────────────────────────────────────────────────────
  const handleDirInput = async (e) => {
    const list = Array.from(e.target.files || [])
    e.target.value = ''
    if (!list.length) return
    const fd = new FormData()
    fd.append('parent_id', String(selectedDirId))
    fd.append('paths', JSON.stringify(list.map(f => f.webkitRelativePath || f.relativePath || f.name)))
    list.forEach(f => fd.append('files', f, f.name))
    setUploading(true)
    try {
      const res = await apiClient.kbUploadDir(fd)
      const d = res.data || {}
      message.success(`目录上传完成：新建 ${d.created_dirs || 0} 个目录、${d.created_files || 0} 个文件`)
      await reload()
    } catch (err) {
      message.error(err?.response?.data?.detail || '目录上传失败')
    } finally {
      setUploading(false)
    }
  }

  const handleFileInput = async (e) => {
    const list = Array.from(e.target.files || [])
    e.target.value = ''
    if (!list.length) return
    const fd = new FormData()
    fd.append('dir_id', String(selectedDirId))
    list.forEach(f => fd.append('files', f, f.name))
    setUploading(true)
    try {
      await apiClient.kbUploadFiles(fd)
      message.success(`已上传 ${list.length} 个文件`)
      await reload()
    } catch (err) {
      message.error(err?.response?.data?.detail || '文件上传失败')
    } finally {
      setUploading(false)
    }
  }

  // ── 文件操作 ──────────────────────────────────────────────────────────
  const submitTextModal = async () => {
    const name = (textModal.name || '').trim()
    if (!name) { message.warning('请输入文件名称'); return }
    try {
      await apiClient.kbCreateTextFile({ dir_id: selectedDirId, name, content: textModal.content || '' })
      message.success('文本文件已创建')
      setTextModal({ open: false, name: '', content: '' })
      await reload()
    } catch (e) {
      message.error(e?.response?.data?.detail || '创建失败')
    }
  }

  const openView = async (file) => {
    setViewModal({ open: true, file, content: '', isText: false, loading: true, saving: false })
    try {
      const res = await apiClient.kbFileContent(file.id)
      const d = res.data || {}
      setViewModal(v => ({ ...v, content: d.content || '', isText: !!d.is_text, loading: false }))
    } catch (e) {
      setViewModal(v => ({ ...v, loading: false }))
      message.error(e?.response?.data?.detail || '读取文件失败')
    }
  }

  const downloadFile = async (file) => {
    if (!file?.id) return
    try {
      const blob = await apiClient.kbDownloadFile(file.id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = file.name || `knowledge-${file.id}`
      document.body.appendChild(link)
      link.click()
      link.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      message.success('已开始下载')
    } catch (e) {
      message.error(e?.response?.data?.detail || '下载失败')
    }
  }

  const saveFileContent = async () => {
    if (!viewModal.file) return
    setViewModal(v => ({ ...v, saving: true }))
    try {
      await apiClient.kbUpdateFile(viewModal.file.id, { content: viewModal.content })
      message.success('文件内容已保存并同步到技能')
      setViewModal(v => ({ ...v, saving: false, open: false }))
      await reload()
    } catch (e) {
      setViewModal(v => ({ ...v, saving: false }))
      message.error(e?.response?.data?.detail || '保存失败')
    }
  }

  const submitRename = async () => {
    const name = (renameModal.name || '').trim()
    if (!name) { message.warning('请输入文件名称'); return }
    try {
      await apiClient.kbUpdateFile(renameModal.id, { name })
      message.success('文件已重命名')
      setRenameModal({ open: false, id: 0, name: '' })
      await reload()
    } catch (e) {
      message.error(e?.response?.data?.detail || '重命名失败')
    }
  }

  const handleDeleteFile = async (id) => {
    try {
      await apiClient.kbDeleteFile(id)
      message.success('文件已删除')
      await reload()
    } catch (e) {
      message.error(e?.response?.data?.detail || '删除失败')
    }
  }

  const handleSync = async () => {
    setSyncing(true)
    try {
      const res = await apiClient.kbSync()
      const d = res.data || {}
      message.success(`已同步到 default 智能体技能：${d.dir_count || 0} 个目录 / ${d.file_count || 0} 个文件`)
      await loadTree()
    } catch (e) {
      message.error(e?.response?.data?.detail || '同步失败')
    } finally {
      setSyncing(false)
    }
  }

  // ── 文件列表 ──────────────────────────────────────────────────────────
  const visibleFiles = useMemo(() => {
    const q = keyword.trim().toLowerCase()
    return q ? files.filter(f => f.name.toLowerCase().includes(q)) : files
  }, [files, keyword])

  const columns = [
    {
      title: '文件名称', dataIndex: 'name', key: 'name', ellipsis: true,
      render: (name, r) => (
        <Space size={8}>
          {fileIcon(name, r.ext)}
          <a className="kb-file-name" onClick={() => openView(r)} title={name}>{name}</a>
          {r.content_preview && (
            <Tooltip title={r.content_preview}>
              <Text type="secondary" style={{ fontSize: 12, maxWidth: 180 }} ellipsis>
                {r.content_preview.slice(0, 40)}
              </Text>
            </Tooltip>
          )}
        </Space>
      ),
    },
    {
      title: '类型', dataIndex: 'ext', key: 'ext', width: 90,
      render: (e) => <Tag>{e ? e.toUpperCase() : '—'}</Tag>,
    },
    { title: '大小', dataIndex: 'size', key: 'size', width: 100, render: humanSize },
    {
      title: '来源', dataIndex: 'source', key: 'source', width: 110,
      render: (s) => {
        const meta = SOURCE_LABEL[s] || { text: s || '—', color: 'default' }
        return <Tag color={meta.color}>{meta.text}</Tag>
      },
    },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 160 },
    {
      title: '操作', key: 'actions', width: 210, fixed: 'right',
      render: (_, r) => (
        <Space size={2}>
          <Tooltip title={r.is_text ? '查看 / 编辑内容' : '查看文件'}>
            <Button type="text" size="small" icon={<FileTextOutlined />} onClick={() => openView(r)} />
          </Tooltip>
          <Tooltip title="下载文件">
            <Button type="text" size="small" icon={<DownloadOutlined />} onClick={() => downloadFile(r)} />
          </Tooltip>
          <Tooltip title="重命名">
            <Button type="text" size="small" icon={<EditOutlined />}
              onClick={() => setRenameModal({ open: true, id: r.id, name: r.name })} />
          </Tooltip>
          <Popconfirm title="确定删除该文件？" description="删除后不可恢复" onConfirm={() => handleDeleteFile(r.id)}>
            <Button type="text" size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ]

  const skill = stats.skill || {}

  return (
    <div className="admin-panel kb-page">
      {/* 顶部标题 + 统计 + 全局操作 */}
      <div className="kb-header">
        <div className="kb-header-left">
          <h2 className="kb-title"><BookOutlined /> 知识库</h2>
          <div className="kb-stats">
            <span className="kb-stat"><b>{stats.dir_count || 0}</b> 个目录</span>
            <span className="kb-stat"><b>{stats.file_count || 0}</b> 个文件</span>
            <span className="kb-stat">总大小 <b>{humanSize(stats.total_size)}</b></span>
          </div>
        </div>
        <Space wrap>
          <span className={`kb-sync-badge ${skill.synced ? 'ok' : ''}`}>
            <SyncOutlined spin={syncing} />&nbsp;
            {skill.synced ? `已同步技能 · ${skill.last_sync_at}` : '技能未同步'}
          </span>
          <Tooltip title="把全部目录与文件重新同步到 default 智能体的知识查询技能">
            <Button icon={<SyncOutlined />} loading={syncing} onClick={handleSync}>同步到技能</Button>
          </Tooltip>
          <Button icon={<ReloadOutlined />} onClick={() => reload()}>刷新</Button>
        </Space>
      </div>

      <div className="kb-body">
        {/* 左侧：知识目录树 */}
        <div className="kb-left">
          <div className="kb-pane-head">
            <span className="kb-pane-title"><FolderOpenOutlined /> 知识目录</span>
            <Tooltip title="在选中目录下新建单个目录">
              <Button type="text" size="small" icon={<PlusOutlined />} onClick={() => openCreateDir()} />
            </Tooltip>
          </div>

          <div className="kb-left-toolbar">
            <Button size="small" icon={<FolderAddOutlined />} onClick={() => openCreateDir()}>新建目录</Button>
            <Button size="small" icon={<CloudUploadOutlined />} loading={uploading}
              onClick={() => dirInputRef.current?.click()}>上传目录</Button>
          </div>
          <div className="kb-left-toolbar second">
            <Button size="small" icon={<EditOutlined />} disabled={selectedDirId === 0}
              onClick={openRenameDir}>重命名</Button>
            <Popconfirm
              title="确定删除该目录？"
              description="目录下的所有子目录与文件都会被删除，且不可恢复"
              onConfirm={handleDeleteDir}
              disabled={selectedDirId === 0}
            >
              <Button size="small" danger icon={<DeleteOutlined />} disabled={selectedDirId === 0}>删除</Button>
            </Popconfirm>
          </div>

          <div className="kb-tree-wrap">
            <Spin spinning={treeLoading}>
              {treeData.length ? (
                <Tree
                  className="kb-tree"
                  treeData={antdTreeData}
                  draggable={{ icon: false }}
                  blockNode
                  showIcon={false}
                  selectedKeys={[selectedKey]}
                  expandedKeys={expandedKeys}
                  onExpand={(keys) => setExpandedKeys(keys)}
                  onSelect={(keys, info) => {
                    if (keys[0]) setSelectedKey(keys[0])
                  }}
                  allowDrop={allowDrop}
                  onDrop={handleDrop}
                />
              ) : <Empty description="暂无目录" />}
            </Spin>
          </div>
          <div className="kb-tree-tip"><DragOutlined /> 拖拽目录可移动到其他目录，节点右侧数字为含子目录的文件总数</div>
        </div>

        {/* 右侧：目录下文件列表 */}
        <div className="kb-right">
          <div className="kb-pane-head kb-right-head">
            <div>
              <Breadcrumb
                separator={<RightOutlined style={{ fontSize: 10 }} />}
                items={breadcrumb.map((b, i) => ({
                  title: i === 0 ? <span><HomeOutlined /> {b}</span> : b,
                }))}
              />
              <div className="kb-right-sub">
                当前目录：<b>{selectedDirName}</b>
                <span className="kb-right-count">直属文件 {files.length} 个</span>
              </div>
            </div>
            <Space wrap>
              <Input
                className="kb-search"
                allowClear
                prefix={<SearchOutlined />}
                placeholder="搜索当前目录文件"
                value={keyword}
                onChange={(e) => setKeyword(e.target.value)}
              />
              <Button icon={<UploadOutlined />} loading={uploading}
                onClick={() => fileInputRef.current?.click()}>上传文件</Button>
              <Button icon={<PlusOutlined />} onClick={() => setTextModal({ open: true, name: '', content: '' })}>
                新建文本文件
              </Button>
            </Space>
          </div>

          <div className="kb-table-wrap">
            <Table
              className="kb-table"
              columns={columns}
              dataSource={visibleFiles}
              rowKey="id"
              size="small"
              loading={filesLoading}
              scroll={{ x: 820 }}
              pagination={{ pageSize: 12, showSizeChanger: false, showTotal: (t) => `共 ${t} 个文件`, position: ['bottomCenter'] }}
              locale={{ emptyText: <Empty description="该目录下暂无文件，可上传本地文件或手动创建文本文件" /> }}
            />
          </div>
        </div>
      </div>

      {/* 隐藏的文件选择器 */}
      <input ref={fileInputRef} type="file" multiple style={{ display: 'none' }} onChange={handleFileInput} />
      <input ref={dirInputRef} type="file" multiple style={{ display: 'none' }} onChange={handleDirInput} />

      {/* 新建 / 重命名目录 */}
      <Modal
        title={dirModal.mode === 'create' ? '新建知识目录' : '重命名知识目录'}
        open={dirModal.open}
        onCancel={() => setDirModal({ ...dirModal, open: false })}
        onOk={submitDirModal}
        okText={dirModal.mode === 'create' ? '创建' : '保存'}
        cancelText="取消"
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        <div className="kb-modal-hint">
          {dirModal.mode === 'create'
            ? `将在「${dirModal.parentId === 0 ? '知识库根目录' : dirMap[dirModal.parentId]?.name || '—'}」下创建新目录`
            : `重命名目录「${selectedDirName}」`}
        </div>
        <Input
          autoFocus
          placeholder="请输入目录名称，例如：法规政策"
          value={dirModal.name}
          maxLength={200}
          onChange={(e) => setDirModal({ ...dirModal, name: e.target.value })}
          onPressEnter={submitDirModal}
        />
      </Modal>

      {/* 手动创建文本文件 */}
      <Modal
        title={<span><FileTextOutlined style={{ marginRight: 6 }} />新建文本文件</span>}
        open={textModal.open}
        onCancel={() => setTextModal({ ...textModal, open: false })}
        onOk={submitTextModal}
        okText="创建"
        cancelText="取消"
        width={680}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        <div className="kb-modal-hint">将在「{selectedDirName}」下创建；未填写后缀时自动补 .txt，支持 Markdown 文本。</div>
        <Input
          placeholder="文件名称，例如：年报填报指南.md"
          value={textModal.name}
          maxLength={200}
          style={{ marginBottom: 12 }}
          onChange={(e) => setTextModal({ ...textModal, name: e.target.value })}
        />
        <Input.TextArea
          rows={12}
          placeholder="在此输入文件正文内容…"
          value={textModal.content}
          onChange={(e) => setTextModal({ ...textModal, content: e.target.value })}
        />
      </Modal>

      {/* 重命名文件 */}
      <Modal
        title="重命名文件"
        open={renameModal.open}
        onCancel={() => setRenameModal({ ...renameModal, open: false })}
        onOk={submitRename}
        okText="保存"
        cancelText="取消"
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
      >
        <Input autoFocus value={renameModal.name} maxLength={200}
          onChange={(e) => setRenameModal({ ...renameModal, name: e.target.value })}
          onPressEnter={submitRename} />
      </Modal>

      {/* 查看 / 编辑文件内容 */}
      <Modal
        title={viewModal.file ? `文件详情 · ${viewModal.file.name}` : '文件详情'}
        open={viewModal.open}
        onCancel={() => setViewModal({ ...viewModal, open: false })}
        width={760}
        getContainer={false}
        rootStyle={{ position: 'absolute' }}
        footer={viewModal.isText ? [
          <Button key="cancel" onClick={() => setViewModal({ ...viewModal, open: false })}>关闭</Button>,
          <Button key="download" icon={<DownloadOutlined />}
            onClick={() => downloadFile(viewModal.file)}>下载文件</Button>,
          <Button key="save" type="primary" icon={<SaveOutlined />} loading={viewModal.saving}
            onClick={saveFileContent}>保存并同步</Button>,
        ] : [
          <Button key="close" onClick={() => setViewModal({ ...viewModal, open: false })}>关闭</Button>,
          <Button key="download" type="primary" icon={<DownloadOutlined />}
            onClick={() => downloadFile(viewModal.file)}>下载文件</Button>,
        ]}
      >
        <Spin spinning={viewModal.loading}>
          {viewModal.isText ? (
            <Input.TextArea
              className="kb-file-editor"
              rows={18}
              value={viewModal.content}
              onChange={(e) => setViewModal({ ...viewModal, content: e.target.value })}
            />
          ) : (
            <div className="kb-binary-hint">
              <InboxOutlined style={{ fontSize: 36, color: '#bfbfbf' }} />
              <p>该文件为二进制格式，仅同步到技能目录，不提供在线预览与编辑，可点击「下载文件」获取原文。</p>
              <p>来源：{viewModal.file?.name} · {humanSize(viewModal.file?.size)}</p>
            </div>
          )}
        </Spin>
      </Modal>
    </div>
  )
}
