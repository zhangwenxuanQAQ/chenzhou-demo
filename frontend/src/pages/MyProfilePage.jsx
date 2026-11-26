import React, { useState, useEffect } from 'react'
import {
  Card, Row, Col, Tag, Typography, Form, Button, Space, message, Modal, Spin,
  Input as AntInput, Select, DatePicker, Divider,
} from 'antd'
import {
  UserOutlined, LockOutlined, SaveOutlined, PlusOutlined, MinusCircleOutlined,
} from '@ant-design/icons'
import dayjs from 'dayjs'
import { apiClient } from '../services/api'

const { Text, Paragraph } = Typography

const GENDER_OPTIONS = ['男', '女', '保密'].map(v => ({ label: v, value: v }))
const COMPANY_TYPE_OPTIONS = [
  '有限责任公司', '股份有限公司', '个人独资企业', '合伙企业',
  '个体工商户', '农民专业合作社', '其他',
].map(v => ({ label: v, value: v }))

export default function MyProfilePage() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(false)
  const [savingProfile, setSavingProfile] = useState(false)
  const [changingPwd, setChangingPwd] = useState(false)
  const [pwdModal, setPwdModal] = useState(false)
  const [profileForm] = Form.useForm()
  const [pwdForm] = Form.useForm()

  const userType = user?.user_type || 'enterprise'
  const isPersonal = userType === 'personal'
  const isEnterprise = userType === 'enterprise'

  const fetchMe = async () => {
    try {
      setLoading(true)
      const res = await apiClient.getMe()
      const d = res.data || {}
      setUser(d)
      profileForm?.setFieldsValue({
        display_name: d.display_name,
        phone: d.phone,
        email: d.email,
        user_type: d.user_type || 'enterprise',
        // 个人扩展
        gender: d.gender || undefined,
        company_name: d.company_name,
        address: d.address,
        id_card_no: d.id_card_no,
        occupation: d.occupation,
        // 企业扩展
        unified_credit_code: d.unified_credit_code,
        legal_person: d.legal_person,
        registered_capital: d.registered_capital,
        company_type: d.company_type || undefined,
        business_scope: d.business_scope,
        established_date: d.established_date ? dayjs(d.established_date) : undefined,
        business_phone: d.business_phone,
        business_address: d.business_address,
        // 自定义字段：[{key, value}]
        custom_fields: (Object.keys(d.custom_fields || {}) || []).map((k) => ({
          key: k,
          value: d.custom_fields[k],
        })),
      })
    } catch (e) {
      message.error('加载个人信息失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetchMe() }, [])

  const onUserTypeChange = (value) => {
    // 切换类型只更新本地状态，提交时再发给后端
    setUser({ ...user, user_type: value })
  }

  const saveProfile = async () => {
    try {
      const v = await profileForm.validateFields()
      setSavingProfile(true)
      // established_date 序列化
      const payload = { ...v }
      if (payload.established_date && typeof payload.established_date === 'object'
        && payload.established_date.format) {
        payload.established_date = payload.established_date.format('YYYY-MM-DD')
      }
      // 自定义字段：[ { key, value } ] -> { key: value }
      const cfObj = {}
      ;(Array.isArray(payload.custom_fields) ? payload.custom_fields : []).forEach((cf) => {
        if (cf && cf.key && typeof cf.key !== 'undefined' && cf.key !== '') {
          cfObj[String(cf.key).trim()] = cf.value ?? ''
        }
      })
      payload.custom_fields = cfObj
      const res = await apiClient.updateMe(payload)
      const d = res.data || {}
      setUser({ ...user, ...d })
      profileForm?.setFieldsValue({
        established_date: d.established_date ? dayjs(d.established_date) : undefined,
      })
      message.success('个人信息已更新')
    } catch (e) {
      if (e?.errorFields) return // 表单校验
      message.error('保存失败：' + e.message)
    } finally {
      setSavingProfile(false)
    }
  }

  const changePwd = async () => {
    try {
      const v = await pwdForm.validateFields()
      setChangingPwd(true)
      await apiClient.changeMyPassword({
        old_password: v.oldPassword,
        new_password: v.newPassword,
      })
      message.success('密码修改成功，请重新登录')
      setPwdModal(false)
      pwdForm.resetFields()
    } catch (e) {
      if (e?.errorFields) return
      message.error('修改密码失败：' + (e.response?.data?.message || e.message))
    } finally {
      setChangingPwd(false)
    }
  }

  const renderTypeFields = () => {
    if (isPersonal) {
      return (
        <>
          <Divider orientation="left" plain style={{ margin: '16px 0 8px' }}>个人账号信息</Divider>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="gender" label="性别">
                <Select options={GENDER_OPTIONS} placeholder="请选择" allowClear />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="occupation" label="职业">
                <AntInput placeholder="如：工程师 / 教师 / 自由职业" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="company_name" label="所属企业 / 工作单位">
            <AntInput placeholder="如：郴州鑫盛电子有限公司" />
          </Form.Item>
          <Form.Item name="address" label="联系地址">
            <AntInput placeholder="省市区详细门牌" />
          </Form.Item>
          <Form.Item name="id_card_no" label="身份证号">
            <AntInput placeholder="18 位身份证号" />
          </Form.Item>
        </>
      )
    }
    if (isEnterprise) {
      return (
        <>
          <Divider orientation="left" plain style={{ margin: '16px 0 8px' }}>企业账号信息</Divider>
          <Form.Item name="unified_credit_code" label="统一社会信用代码"
            rules={[{ len: 18, message: '必须为 18 位', warnOnly: true }]}
            tooltip="18 位统一社会信用代码">
            <AntInput placeholder="18 位信用代码" />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="legal_person" label="法定代表人">
                <AntInput placeholder="法定代表人 / 经营者姓名" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="registered_capital" label="注册资本">
                <AntInput placeholder="如：500.00 万元" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="company_type" label="企业类型">
                <Select options={COMPANY_TYPE_OPTIONS} placeholder="请选择企业类型" allowClear />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="established_date" label="成立日期">
                <DatePicker style={{ width: '100%' }} placeholder="YYYY-MM-DD" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="business_scope" label="经营范围">
            <AntInput.TextArea rows={2} placeholder="企业经营业务范围" />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="business_phone" label="企业联系电话">
                <AntInput placeholder="座机或手机" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="business_address" label="企业注册地址">
                <AntInput placeholder="省市区详细门牌" />
              </Form.Item>
            </Col>
          </Row>
        </>
      )
    }
    return null
  }

  return (
    <div style={{ padding: 16, background: '#f5f7fa', minHeight: 'calc(100vh - 120px)' }}>
      {loading ? (
        <div style={{ textAlign: 'center', padding: 80 }}>
          <Spin />
        </div>
      ) : (
        <Row gutter={[16, 16]}>
          <Col xs={24} lg={10}>
            <Card
              title={
                <Space>
                  <UserOutlined /> 基本信息
                  <Tag color={isPersonal ? 'purple' : 'blue'}>
                    {isPersonal ? '个人账号' : '企业账号'}
                  </Tag>
                </Space>
              }
              bodyStyle={{ padding: 16 }}
            >
              <Form form={profileForm} layout="vertical">
                <Form.Item label="用户名">
                  <AntInput value={user?.username} disabled />
                </Form.Item>
                <Form.Item label="角色">
                  <AntInput value={user?.role} disabled />
                </Form.Item>
                <Form.Item name="user_type" label="账号类型" initialValue="enterprise">
                  <Select
                    options={[
                      { label: '企业账号', value: 'enterprise' },
                      { label: '个人账号', value: 'personal' },
                    ]}
                    onChange={onUserTypeChange}
                  />
                </Form.Item>
                <Form.Item name="display_name" label="显示名称" rules={[{ required: true, max: 60 }]}>
                  <AntInput />
                </Form.Item>
                <Form.Item name="phone" label="联系电话">
                  <AntInput />
                </Form.Item>
                <Form.Item name="email" label="邮箱">
                  <AntInput />
                </Form.Item>

                {/* 根据账号类型动态展示扩展字段 */}
                {/* 注：用 key 强制切换类型时重建子控件，避免残留值 */}
                <div key={userType}>{renderTypeFields()}</div>

                <Divider orientation="left" plain style={{ margin: '16px 0 8px' }}>
                  <Space>
                    自定义字段
                    <Button size="small" type="dashed" icon={<PlusOutlined />}
                      onClick={() => {
                        const form = profileForm
                        const list = form.getFieldValue('custom_fields') || []
                        form.setFieldsValue({
                          custom_fields: [...list, { key: '', value: '' }],
                        })
                      }}>
                      添加
                    </Button>
                  </Space>
                </Divider>
                <Form.List name="custom_fields">
                  {(fields, { remove }) => (
                    <>
                      {fields.map(({ key, name, ...restField }) => (
                        <Row gutter={8} key={key} align="middle">
                          <Col span={8}>
                            <Form.Item
                              {...restField}
                              name={[name, 'key']}
                              rules={[
                                { required: true, message: '请输入字段名' },
                                { max: 30 },
                              ]}
                              style={{ marginBottom: 8 }}
                            >
                              <AntInput placeholder="字段名（如：备注）" />
                            </Form.Item>
                          </Col>
                          <Col span={13}>
                            <Form.Item
                              {...restField}
                              name={[name, 'value']}
                              rules={[{ max: 200 }]}
                              style={{ marginBottom: 8 }}
                            >
                              <AntInput placeholder="字段值" />
                            </Form.Item>
                          </Col>
                          <Col span={3} style={{ textAlign: 'center' }}>
                            <Button danger size="small" icon={<MinusCircleOutlined />} onClick={() => remove(name)} />
                          </Col>
                        </Row>
                      ))}
                      {fields.length === 0 && (
                        <Text type="secondary" style={{ fontSize: 12 }}>
                          暂无自定义字段，可点击右上角「添加」
                        </Text>
                      )}
                    </>
                  )}
                </Form.List>

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 0' }}>
                  <div>
                    <Text type="secondary">API Key：</Text>
                    <Text copyable style={{ fontSize: 12 }}>{user?.api_key?.slice(0, 8)}…</Text>
                  </div>
                  <div style={{ fontSize: 12, color: '#8c8c8c' }}>
                    创建：{user?.created_at}
                    <br />
                    最近登录：{user?.last_login || '—'}
                  </div>
                </div>
                <Button type="primary" icon={<SaveOutlined />} loading={savingProfile} onClick={saveProfile}>
                  保存
                </Button>
              </Form>
            </Card>
          </Col>
          <Col xs={24} lg={14}>
            <Card
              title={<Space><LockOutlined /> 修改密码</Space>}
              extra={
                <Button type="link" onClick={() => setPwdModal(true)}>
                  修改密码 →
                </Button>
              }
              bodyStyle={{ padding: 16 }}
            >
              <Paragraph type="secondary" style={{ margin: 0 }}>
                出于安全考虑，密码修改后需要重新登录。建议定期更换密码（至少 6 位，包含字母与数字）。
              </Paragraph>
              <Paragraph style={{ marginTop: 12 }}>
                <Tag color="green">提示</Tag>
                如忘记密码，请联系管理员 {user?.role === 'admin' ? '（你是管理员，可后台重置）' : '重置'}。
              </Paragraph>
              <Divider plain orientation="left">账号能力</Divider>
              <Paragraph type="secondary" style={{ fontSize: 13 }}>
                {isPersonal
                  ? '个人账号：可填报个人信息类表单（人社厅毕业登记、医保待遇认证等），并完成智能问答。'
                  : '企业账号：可填报企业年报、商务、海关等业务表单，并使用行政智能问答。'}
              </Paragraph>
            </Card>
          </Col>
        </Row>
      )}

      {/* 修改密码弹窗 */}
      <Modal
        title="修改密码"
        open={pwdModal}
        onCancel={() => setPwdModal(false)}
        onOk={changePwd}
        okText="确认修改"
        cancelText="取消"
        confirmLoading={changingPwd}
      >
        <Form form={pwdForm} layout="vertical">
          <Form.Item
            name="oldPassword"
            label="原密码"
            rules={[{ required: true, message: '请输入原密码' }]}
          >
            <AntInput.Password placeholder="请输入原密码" />
          </Form.Item>
          <Form.Item
            name="newPassword"
            label="新密码"
            rules={[
              { required: true, message: '请输入新密码' },
              { min: 6, message: '新密码至少 6 位' },
            ]}
          >
            <AntInput.Password placeholder="请输入新密码" />
          </Form.Item>
          <Form.Item
            name="confirmPassword"
            label="确认新密码"
            rules={[
              { required: true, message: '请再次输入新密码' },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  if (!value || getFieldValue('newPassword') === value) return Promise.resolve()
                  return Promise.reject(new Error('两次密码输入不一致'))
                },
              }),
            ]}
          >
            <AntInput.Password placeholder="请再次输入新密码" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
