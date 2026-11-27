import React, { useState } from 'react'
import {
  Form, Input, Button, Tabs, message, Radio, Typography
} from 'antd'
import { UserOutlined, LockOutlined, MailOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context'
import './Login.css'

const { Text } = Typography

const userTypeOptions = [
  { label: '个人用户', value: 'personal' },
  { label: '企业用户', value: 'enterprise' },
]

export default function LoginPage() {
  const [mode, setMode] = useState('login')
  const [userType, setUserType] = useState('enterprise')
  const { login, register } = useAuth()
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)
  const [form] = Form.useForm()
  const inputSize = 'small'

  const handleLogin = async (values) => {
    setLoading(true)
    try {
      await login(values.username, values.password)
      message.success('登录成功')
      navigate('/')
    } catch (e) {
      message.error(e.response?.data?.detail || '登录失败')
    } finally {
      setLoading(false)
    }
  }

  const handleRegister = async (values) => {
    setLoading(true)
    try {
      await register({
        username: values.username,
        password: values.password,
        display_name: values.display_name,
        phone: values.phone,
        email: values.email,
        user_type: userType,
      })
      message.success('注册成功，已自动登录')
      navigate('/')
    } catch (e) {
      message.error(e.response?.data?.detail || '注册失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-bg">
        <div className="login-bg-circle c1" />
        <div className="login-bg-circle c2" />
        <div className="login-bg-circle c3" />
      </div>

      <div className="login-container animate-fade-in">
        <div className="login-card">
          <div className="login-logo">
            <svg width="48" height="48" viewBox="0 0 48 48">
              <rect width="48" height="48" rx="10" fill="#1677ff" />
              <text x="24" y="33" textAnchor="middle" fill="white" fontSize="24" fontWeight="bold">郴</text>
            </svg>
            <h1>AI年报服务平台</h1>
            <p>郴州市经营主体AI年报服务平台</p>
          </div>

          <Tabs
            activeKey={mode}
            onChange={setMode}
            centered
            items={[
              { key: 'login', label: '登录' },
              { key: 'register', label: '注册' }
            ]}
          />

          <Form
            form={form}
            layout="vertical"
            onFinish={mode === 'login' ? handleLogin : handleRegister}
            className={`login-form ${inputSize === 'small' ? 'login-form-sm' : ''}`}
          >
            {mode === 'register' && (
              <Form.Item label="用户类型" required>
                <Radio.Group
                  value={userType}
                  onChange={(e) => setUserType(e.target.value)}
                  options={userTypeOptions}
                  optionType="button"
                  buttonStyle="solid"
                  size={inputSize}
                  style={{ width: '100%' }}
                />
              </Form.Item>
            )}

            <Form.Item
              name="username"
              label="用户名"
              rules={[{ required: true, message: '请输入用户名' }]}
            >
              <Input prefix={<UserOutlined />} placeholder="请输入用户名" size={inputSize} />
            </Form.Item>

            <Form.Item
              name="password"
              label="密码"
              rules={[{ required: true, message: '请输入密码' },
                      { min: 6, message: '密码长度不能少于6位' }]}
            >
              <Input.Password prefix={<LockOutlined />} placeholder="请输入密码" size={inputSize} />
            </Form.Item>

            {mode === 'register' && (
              <Form.Item name="display_name" label="显示名称">
                <Input prefix={<UserOutlined />} placeholder="请输入显示名称" size={inputSize} />
              </Form.Item>
            )}

            {mode === 'register' && (
              <>
                <Form.Item name="phone" label="手机号">
                  <Input prefix={<UserOutlined />} placeholder="请输入手机号" size={inputSize} />
                </Form.Item>
                <Form.Item name="email" label="邮箱">
                  <Input prefix={<MailOutlined />} placeholder="请输入邮箱" size={inputSize} />
                </Form.Item>
              </>
            )}

            <Form.Item>
              <Button
                type="primary"
                htmlType="submit"
                size={inputSize}
                block
                loading={loading}
                className="login-btn"
              >
                {mode === 'login' ? '登 录' : '注 册'}
              </Button>
            </Form.Item>

            {mode === 'login' && (
              <div className="login-hint">
                <Text type="secondary">默认账号: admin / 123456</Text>
              </div>
            )}
          </Form>
        </div>

        <div className="login-footer" style={{color: 'rgba(255,255,255,0.6)', fontSize: 12}}>
          <p>郴州市经营主体AI年报服务平台 © 2025</p>
          <p>基于AI大模型的智能填报 · 智能问答</p>
        </div>
      </div>
    </div>
  )
}
