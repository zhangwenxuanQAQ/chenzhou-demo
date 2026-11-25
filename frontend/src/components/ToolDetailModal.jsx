import React from 'react'
import { Modal, Tag, Switch, Empty } from 'antd'
import { ToolOutlined, ThunderboltOutlined } from '@ant-design/icons'

/**
 * 工具集详情（参考设计稿）：
 * - 标题「工具详情」+ 关闭按钮
 * - 字段：名称 (name + 启用 Tag) / 标题 (label) / 包含的工具 (sub_tools 列表)
 * - 子工具：name（蓝色 code）+ description（灰色小字，自然换行）
 */
export default function ToolDetailModal({ open, tool, onClose, onToggle }) {
  const subTools = tool?.sub_tools || []
  return (
    <Modal
      title={
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
          <ToolOutlined style={{ color: '#fa8c16' }} />
          <span>工具详情</span>
        </span>
      }
      open={open}
      onCancel={onClose}
      footer={null}
      width={560}
      destroyOnClose
    >
      <div style={{ padding: '8px 4px' }}>
        <div style={{ fontSize: 12, color: '#8f959e', marginBottom: 6 }}>名称</div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 18 }}>
          <code style={{ fontSize: 14, color: '#1f2329' }}>{tool?.name}</code>
          {onToggle ? (
            <Switch
              size="small"
              checked={!!tool?.enabled}
              onChange={(checked) => onToggle?.(tool, checked)}
            />
          ) : (
            <Tag
              color={tool?.enabled ? 'green' : 'default'}
              style={{ borderRadius: 10, margin: 0 }}
            >
              {tool?.enabled ? '启用' : '停用'}
            </Tag>
          )}
        </div>

        <div style={{ fontSize: 12, color: '#8f959e', marginBottom: 6 }}>标题</div>
        <div style={{
          display: 'flex', alignItems: 'center', gap: 8, marginBottom: 18,
          fontSize: 14, color: '#1f2329',
        }}>
          <span>{tool?.label || tool?.label_}</span>
        </div>

        <div style={{ fontSize: 12, color: '#8f959e', marginBottom: 6 }}>
          包含的工具（{subTools.length} 个）
        </div>
        <div style={{
          border: '1px solid rgba(0,0,0,0.05)',
          borderRadius: 8,
          background: 'rgba(0,0,0,0.008)',
          padding: '4px 16px',
          maxHeight: 360,
          overflowY: 'auto',
        }}>
          {subTools.length === 0 ? (
            <div style={{ padding: '16px 0' }}>
              <Empty description="该工具集无子工具或子工具未解析" image={Empty.PRESENTED_IMAGE_SIMPLE} />
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column' }}>
              {subTools.map((sub, idx) => (
                <div
                  key={`${sub.name}-${idx}`}
                  style={{
                    padding: '14px 0',
                    borderBottom: idx < subTools.length - 1 ? '1px dashed rgba(0,0,0,0.04)' : 'none',
                  }}
                >
                  <div style={{
                    fontSize: 12, color: '#5a6fd6', marginBottom: 6,
                    display: 'flex', alignItems: 'center', gap: 6,
                  }}>
                    <code>{sub.name}</code>
                  </div>
                  <div style={{
                    fontSize: 12, color: '#8f959e', lineHeight: 1.7,
                    whiteSpace: 'pre-wrap', wordBreak: 'break-word',
                  }}>
                    {sub.description || '—'}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Modal>
  )
}
