import React, { useEffect, useMemo, useState } from 'react'
import { Modal, Tree, Button, Tooltip, Tag, Space, Popconfirm, Empty, message } from 'antd'
import { FileTextOutlined, FolderOutlined, FolderOpenOutlined, SaveOutlined, DeleteOutlined, InboxOutlined } from '@ant-design/icons'
import { apiClient } from '../services/api'
import MarkdownEditorWrapper from './MarkdownEditorWrapper'

const TEXT_EXTS = new Set([
  'md', 'markdown', 'txt', 'py', 'js', 'jsx', 'ts', 'tsx', 'json', 'yaml', 'yml',
  'toml', 'sh', 'bash', 'bat', 'ps1', 'css', 'html', 'xml', 'sql', 'csv',
])

const isTextPath = (path) => {
  const ext = (path.split('.').pop() || '').toLowerCase()
  return TEXT_EXTS.has(ext)
}

/**
 * 技能详情弹窗：左目录树 + 右文件编辑器
 * - 树节点：path + type ('file' | 'dir')
 * - 文本文件：Markdown 编辑器（含预览）
 * - 二进制文件：base64 提示
 * - 支持文件保存 / 单文件删除
 */
export default function SkillDetailModal({
  open, agentName, skill, onClose, onFileChanged,
}) {
  const [tree, setTree] = useState([])
  const [loadingTree, setLoadingTree] = useState(false)
  const [selected, setSelected] = useState(null) // { path, type }
  const [fileContent, setFileContent] = useState('')
  const [fileEncoding, setFileEncoding] = useState('utf-8')
  const [loadingFile, setLoadingFile] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [saving, setSaving] = useState(false)

  const category = skill?.category
  const dirName = skill?.dir_name

  // 打开时加载目录树
  useEffect(() => {
    if (!open || !agentName || !category || !dirName) return
    setSelected(null)
    setFileContent('')
    setDirty(false)
    let cancelled = false
    setLoadingTree(true)
    apiClient.getAgentSkillTree(agentName, category, dirName)
      .then(async (res) => {
        if (cancelled) return
        const items = res.data || []
        setTree(items)
        // 技能详情默认展示 SKILL.md（技能元数据与使用说明）
        if (items.some((n) => n.type === 'file' && n.path === 'SKILL.md')) {
          setLoadingFile(true)
          try {
            const fileRes = await apiClient.getAgentSkillFile(agentName, category, dirName, 'SKILL.md')
            if (cancelled) return
            setSelected({ path: 'SKILL.md', type: 'file' })
            setFileContent(fileRes.data?.content || '')
            setFileEncoding(fileRes.data?.encoding || 'utf-8')
            setDirty(false)
          } catch (e) {
            if (!cancelled) message.error(e?.message || '读取 SKILL.md 失败')
          } finally {
            if (!cancelled) setLoadingFile(false)
          }
        }
      })
      .catch(() => { if (!cancelled) setTree([]) })
      .finally(() => !cancelled && setLoadingTree(false))
    return () => { cancelled = true }
  }, [open, agentName, category, dirName])

  // 切换文件时加载内容
  const loadFile = async (path) => {
    if (!agentName || !category || !dirName || !path) return
    if (selected?.path === path) return
    let cancelled = false
    setLoadingFile(true)
    try {
      const res = await apiClient.getAgentSkillFile(agentName, category, dirName, path)
      if (cancelled) return
      setSelected({ path, type: 'file' })
      setFileContent(res.data?.content || '')
      setFileEncoding(res.data?.encoding || 'utf-8')
      setDirty(false)
    } catch (e) {
      message.error(e?.message || '读取文件失败')
    } finally {
      if (!cancelled) setLoadingFile(false)
    }
  }

  const onTreeClick = (keys, { node }) => {
    if (node.type !== 'file') return
    loadFile(node.path)
  }

  const handleSave = async () => {
    if (!agentName || !selected?.path) return
    setSaving(true)
    try {
      await apiClient.putAgentSkillFile(agentName, category, dirName, selected.path, fileContent)
      message.success('已保存')
      setDirty(false)
      onFileChanged?.()
    } catch (e) {
      message.error(e?.message || '保存失败')
    } finally {
      setSaving(false)
    }
  }

  const handleDeleteFile = async () => {
    if (!agentName || !selected?.path) return
    try {
      await apiClient.deleteAgentSkillFile(agentName, category, dirName, selected.path)
      message.success('已删除')
      setSelected(null)
      setFileContent('')
      setDirty(false)
      // 刷新树
      const res = await apiClient.getAgentSkillTree(agentName, category, dirName)
      setTree(res.data || [])
      onFileChanged?.()
    } catch (e) {
      message.error(e?.message || '删除失败')
    }
  }

  // 扁平 tree → antd tree data
  const treeData = useMemo(() => {
    const dirs = new Map()
    const nodes = tree.filter((n) => !!n.path).map((n) => ({ ...n, key: n.path }))
    // 构建层级
    const byParent = new Map()
    nodes.forEach((n) => {
      const parentDir = n.path.includes('/') ? n.path.slice(0, n.path.lastIndexOf('/')) : ''
      if (!byParent.has(parentDir)) byParent.set(parentDir, [])
      byParent.get(parentDir).push(n)
    })
    const build = (parentKey) => (byParent.get(parentKey) || []).map((n) => ({
      key: n.key,
      title: (
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          {n.type === 'dir'
            ? <FolderOutlined style={{ color: '#5a6fd6' }} />
            : <FileTextOutlined />}
          <span>{n.name}</span>
        </span>
      ),
      isLeaf: n.type === 'file',
      children: build(n.key),
    }))
    return build('')
  }, [tree])

  const isBinary = fileEncoding === 'base64'
  const isSkillMd = selected?.path === 'SKILL.md'

  return (
    <Modal
      title={
        <Space>
          <FolderOpenOutlined style={{ color: '#5a6fd6' }} />
          <span>技能：{skill?.name || `${category}/${dirName}`}</span>
          {skill?.category && <Tag>{skill.category}</Tag>}
        </Space>
      }
      open={open}
      onCancel={onClose}
      footer={
        selected && selected.type === 'file' && !isBinary ? (
          <Space>
            <Popconfirm
              title="删除该文件？"
              description={isSkillMd ? '删除 SKILL.md 将导致技能无法被识别' : undefined}
              onConfirm={handleDeleteFile}
              okText="删除" okType="danger" cancelText="取消"
            >
              <Button danger icon={<DeleteOutlined />} disabled={isSkillMd}>删除文件</Button>
            </Popconfirm>
            <Button
              type="primary" icon={<SaveOutlined />}
              loading={saving} disabled={!dirty}
              onClick={handleSave}
            >
              保存文件{dirty ? ' *' : ''}
            </Button>
          </Space>
        ) : (
          <Button onClick={onClose}>关闭</Button>
        )
      }
      width={1100}
      className="skill-detail-modal"
      destroyOnClose
      styles={{ body: { overflow: 'hidden' } }}
    >
      <div style={{
        display: 'grid', gridTemplateColumns: '280px 1fr', gap: 16,
        height: '65vh', minHeight: 0, overflow: 'hidden',
      }}>
        {/* 左：目录树 */}
        <div style={{
          borderRight: '1px solid #e8eaed', paddingRight: 12, display: 'flex',
          flexDirection: 'column', minWidth: 0, minHeight: 0, overflow: 'hidden',
        }}>
          <div style={{ fontSize: 12, color: '#8f959e', marginBottom: 8 }}>文件目录</div>
          <div style={{ flex: 1, overflowY: 'auto', minHeight: 0 }}>
            {loadingTree ? (
              <div style={{ padding: 20, textAlign: 'center', color: '#bfbfbf', fontSize: 13 }}>加载中…</div>
            ) : treeData.length === 0 ? (
              <Empty description="无文件" image={Empty.PRESENTED_IMAGE_SIMPLE} />
            ) : (
              <Tree
                treeData={treeData}
                showLine
                defaultExpandAll
                selectedKeys={selected ? [selected.path] : []}
                onSelect={onTreeClick}
              />
            )}
          </div>
        </div>
        {/* 右：文件编辑器 */}
        <div style={{ display: 'flex', flexDirection: 'column', minWidth: 0, height: '100%', overflow: 'hidden' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8, minHeight: 26 }}>
            <Space size={6}>
              {selected ? (
                <>
                  <FileTextOutlined style={{ color: '#5a6fd6' }} />
                  <code style={{ fontSize: 12, color: '#1f2329' }}>{selected.path}</code>
                </>
              ) : (
                <span style={{ color: '#bfbfbf', fontSize: 13 }}>
                  <InboxOutlined style={{ marginRight: 6 }} />
                  选择左侧文件进行查看或编辑
                </span>
              )}
            </Space>
            {selected && isSkillMd && (
              <Tag color="blue" style={{ borderRadius: 6 }}>SKILL.md（技能元数据）</Tag>
            )}
          </div>
          <div style={{ flex: 1, minHeight: 0, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
            {!selected ? (
              <div style={{
                flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center',
                background: 'rgba(0,0,0,0.02)', borderRadius: 8,
              }}>
                <Empty description="未选择文件" image={Empty.PRESENTED_IMAGE_SIMPLE} />
              </div>
            ) : loadingFile ? (
              <div style={{ padding: 30, textAlign: 'center', color: '#bfbfbf', fontSize: 13 }}>读取中…</div>
            ) : isBinary ? (
              <div style={{
                flex: 1, padding: 20, background: 'rgba(0,0,0,0.02)', borderRadius: 8,
                fontFamily: 'monospace', fontSize: 12, overflow: 'auto',
                WebkitOverflowScrolling: 'touch',
              }}>
                <Tag color="orange" style={{ marginBottom: 8 }}>二进制文件（base64）</Tag>
                <div style={{ wordBreak: 'break-all', color: '#8f959e', maxHeight: '70vh', overflow: 'auto' }}>
                  {fileContent}
                </div>
              </div>
            ) : (
              <div style={{ flex: 1, minHeight: 0, overflow: 'auto' }}>
                <MarkdownEditorWrapper
                  value={fileContent}
                  onChange={(v) => { setFileContent(v); setDirty(true) }}
                  minHeight={240}
                  fill
                />
              </div>
            )}
          </div>
        </div>
      </div>
    </Modal>
  )
}
