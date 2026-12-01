import React, { useLayoutEffect, useRef, useState } from 'react'
import MDEditor from '@uiw/react-md-editor'
import { Button, Space } from 'antd'
import { EyeOutlined, EditOutlined } from '@ant-design/icons'

/**
 * Markdown 编辑器包装：支持 编辑 / 预览 切换
 * - 受控：value / onChange
 * - 按钮组：编辑（默认） / 预览
 * - fill=true 时填满父容器（父容器需有确定高度），用 ResizeObserver 把可用高度传给 MDEditor；
 *   fill=false 时使用 minHeight 作为固定高度。
 */
export default function MarkdownEditorWrapper({
  value = '', onChange, minHeight = 420, readOnly = false, fill = false,
}) {
  const [view, setView] = useState('edit') // 'edit' | 'preview'
  const bodyRef = useRef(null)
  const [bodyHeight, setBodyHeight] = useState(minHeight)

  useLayoutEffect(() => {
    if (!fill || !bodyRef.current) return undefined
    const el = bodyRef.current
    const measure = () => {
      const next = Math.max(minHeight, Math.floor(el.clientHeight || 0))
      setBodyHeight((prev) => (prev === next ? prev : next))
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [fill, minHeight])

  const editorHeight = fill ? bodyHeight : minHeight
  const bodyStyle = fill ? { flex: 1, minHeight: 0, overflow: 'hidden' } : undefined

  return (
    <div style={fill ? {
      flex: 1, height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column',
    } : undefined}>
      <div style={{
        display: 'flex', justifyContent: 'flex-end', marginBottom: 6, flexShrink: 0,
      }}>
        <Space size={4}>
          <Button
            type={view === 'edit' ? 'primary' : 'default'}
            size="small"
            icon={<EditOutlined />}
            onClick={() => setView('edit')}
            disabled={readOnly}
          >
            编辑
          </Button>
          <Button
            type={view === 'preview' ? 'primary' : 'default'}
            size="small"
            icon={<EyeOutlined />}
            onClick={() => setView('preview')}
          >
            预览
          </Button>
        </Space>
      </div>
      <div ref={bodyRef} style={bodyStyle}>
        {view === 'preview' ? (
          <div data-color-mode="light" style={{
            padding: 12,
            height: fill ? '100%' : editorHeight,
            minHeight: editorHeight,
            overflow: 'auto',
            background: 'rgba(0,0,0,0.025)', borderRadius: 8,
            border: '1px solid rgba(0,0,0,0.08)',
            boxSizing: 'border-box',
          }}>
            <MDEditor.Markdown source={value} style={{ background: 'transparent', fontSize: 14 }} />
          </div>
        ) : (
          <div data-color-mode="light" style={fill ? { height: '100%' } : undefined}>
            <MDEditor
              value={value}
              onChange={(v) => onChange && onChange(typeof v === 'string' ? v : '')}
              preview="live"
              visibleDragbar
              height={editorHeight}
              maxHeight={Math.max(1200, editorHeight)}
              textareaProps={{ placeholder: '支持 Markdown，可使用标题、列表、代码块等' }}
            />
          </div>
        )}
      </div>
    </div>
  )
}
