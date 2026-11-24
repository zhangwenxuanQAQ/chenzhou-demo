import React from 'react'
import { Space, Input, Button } from 'antd'
import { SearchOutlined, ReloadOutlined } from '@ant-design/icons'

/**
 * 通用表格搜索栏 — 回车/失焦 或 点击"搜索"按钮触发过滤
 * 支持"按名称 + 按描述"等多字段，可附加扩展字段（如模型类型下拉等）
 *
 * props:
 * - fields          [ {key, tip, width?} ]
 * - onSearch        ({...}) => void，参数为各字段值对象（空字段不传）
 * - extra           Select/Tag 等扩展字段，渲染在输入框和按钮中间
 * - onCancel        传入则"重置"按钮显示，点击后调用 onCancel()
 * - loading         透传到搜索按钮
 * - size            'default' | 'small'，默认 'default'
 */
export default function SearchBar({ fields = [], onSearch, onCancel, extra, loading = false, size = 'default' }) {
  const [values, setValues] = React.useState({})

  const submit = () => {
    if (!fields.length) return
    const out = {}
    for (const f of fields) {
      const v = values[f.key]
      if (v !== undefined && v !== '' && v !== null) out[f.key] = v
    }
    onSearch?.(out)
  }

  const handleInput = (key) => (e) => {
    setValues((prev) => ({ ...prev, [key]: e.target.value }))
  }

  const doReset = () => {
    setValues({})
    onCancel?.()
  }

  return (
    <Space wrap style={{ width: '100%' }} align="center" size={[8, 8]}>
      {fields.map((f) => (
        <Input
          key={f.key}
          allowClear
          prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
          placeholder={f.tip || '搜索'}
          size={size}
          style={{ width: f.width || 240 }}
          value={values[f.key] ?? ''}
          onChange={handleInput(f.key)}
          onBlur={submit}
          onPressEnter={submit}
        />
      ))}
      {extra}
      <Button
        type="primary"
        icon={<SearchOutlined />}
        size={size}
        loading={loading}
        onClick={submit}
      >
        搜索
      </Button>
      {onCancel && (
        <Button icon={<ReloadOutlined />} size={size} onClick={doReset}>
          重置
        </Button>
      )}
    </Space>
  )
}
