import React, { useState } from 'react'
import { Modal, Form, Input, Select, message } from 'antd'
import { BookOutlined, InboxOutlined } from '@ant-design/icons'
import { apiClient } from '../services/api'

/**
 * 新增技能弹窗：填写 名称/分类/描述 + 编写 SKILL.md 主体
 * - 命名规则：小写字母/数字/点/下划线/连字符（与后端 SKILL_NAME_PATTERN 一致）
 * - 分类：单一级目录名（custom 兜底）
 * - 主体：直接使用 markdown 内容；后端会拼 front-matter（name/description）
 */
const NAME_RE = /^[a-z0-9][a-z0-9._-]*$/

export default function SkillFormModal({ open, agentName, onClose, onCreated }) {
  const [form] = Form.useForm()
  const [saving, setSaving] = useState(false)

  const handleOk = async () => {
    try {
      const values = await form.validateFields()
      setSaving(true)
      await apiClient.createAgentSkill(agentName, {
        skill_dir: values.name,
        category: values.category || 'custom',
        description: values.description || values.name,
        content: values.content || '',
      })
      message.success(`技能「${values.name}」已创建`)
      form.resetFields()
      onCreated?.()
      onClose?.()
    } catch (e) {
      if (e?.errorFields) return
      message.error(e?.message || '创建失败')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title={<span><BookOutlined style={{ marginRight: 6 }} />新增技能</span>}
      open={open}
      onCancel={() => { form.resetFields(); onClose?.() }}
      onOk={handleOk}
      okText="创建"
      cancelText="取消"
      confirmLoading={saving}
      width={680}
      destroyOnClose
    >
      <Form form={form} layout="vertical" style={{ marginTop: 8 }}>
        <Form.Item
          name="name"
          label="技能名称"
          rules={[
            { required: true, message: '请输入技能名称' },
            { pattern: NAME_RE, message: '仅允许小写字母、数字、点、下划线、连字符，且以字母或数字开头' },
            { max: 64, message: '名称不超过 64 字符' },
          ]}
          style={{ marginBottom: 12 }}
        >
          <Input placeholder="如 check-weather" maxLength={64} />
        </Form.Item>
        <Form.Item
          name="category"
          label="分类（单一级目录，留空则归入 custom）"
          rules={[
            { pattern: NAME_RE, message: '分类名规则同上' },
            { max: 64, message: '分类名不超过 64 字符' },
          ]}
          style={{ marginBottom: 12 }}
        >
          <Input placeholder="如 weather / custom" maxLength={64} />
        </Form.Item>
        <Form.Item
          name="description"
          label="描述"
          rules={[{ required: true, message: '请输入描述' }]}
          style={{ marginBottom: 12 }}
        >
          <Input.TextArea
            placeholder="一句话描述该技能的用途"
            rows={2}
            maxLength={200}
          />
        </Form.Item>
        <Form.Item
          name="content"
          label="SKILL.md 主体（Markdown）"
          style={{ marginBottom: 0 }}
        >
          <Input.TextArea
            placeholder={'在此编写技能正文，支持完整 Markdown\n\n例如：\n# 检查天气\n\n1. 用户输入地点\n2. 调用天气工具\n3. 返回温度与天气'}
            autoSize={{ minRows: 10, maxRows: 22 }}
            style={{
              fontFamily: "'SF Mono', Monaco, Consolas, monospace",
              fontSize: 13,
            }}
          />
        </Form.Item>
      </Form>
    </Modal>
  )
}
