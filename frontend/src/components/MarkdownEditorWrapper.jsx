import React, { useLayoutEffect, useRef, useState } from 'react'
import MDEditor from '@uiw/react-md-editor'
import { Button, Space } from 'antd'
import { EyeOutlined, EditOutlined } from '@ant-design/icons'

/**
 * Markdown 编辑器包装：高度自适应，支持 编辑 / 预览 切换
 * - 受控：value / onChange
 * - 按钮组：编辑（默认） / 预览
 * - 高度：minHeight 向下计算，保证小屏不裁
 */
export default function MarkdownEditorWrapper({ value = '', onChange, minHeight = 420, readOnly = false }) {
  const [view, setView] = useState('edit') // 'edit' | 'preview'
  const containerRef = useRef(null)

  return (
    <div ref={containerRef}>
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 6 }}>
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
      {view === 'preview' ? (
        <div data-color-mode="light" style={{ padding: 12, minHeight, overflow: 'auto',
          background: 'rgba(0,0,0,0.025)', borderRadius: 8, border: '1px solid rgba(0,0,0,0.08)' }}>
          <MDEditor.Markdown source={value} style={{ background: 'transparent', fontSize: 14 }} />
        </div>
      ) : (
        <div data-color-mode="light">
          <MDEditor
            value={value}
            onChange={(v) => onChange && onChange(typeof v === 'string' ? v : '')}
            preview="live"
            visibleDragbar
            textareaProps={{ placeholder: '支持 Markdown，可使用标题、列表、代码块等' }}
          />
        </div>
      )}
    </div>
  )
}
