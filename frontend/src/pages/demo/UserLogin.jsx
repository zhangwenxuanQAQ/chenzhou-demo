import React, { useState, useEffect, useRef } from 'react'
import { Button, Input, message } from 'antd'
import {
  UserOutlined, MobileOutlined, ShopOutlined, SafetyCertificateOutlined, IdcardOutlined,
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../context'
import GovShell from './GovShell'
import { ENTERPRISE_USERS, findEnterpriseUserByAccount } from '../../data/enterpriseUsers'
import './UserLogin.css'

// 四种登录方式（顶部横排 tab，与示意图金色高亮 tab 一致）
const TABS = [
  { key: 'license',  label: '电子营业执照登录',     icon: <MobileOutlined /> },
  { key: 'liaison',  label: '联络员登录',           icon: <UserOutlined /> },
  { key: 'operator', label: '经营者登录（仅限个体工商户登录）', icon: <ShopOutlined /> },
  { key: 'ca',       label: 'CA证书登录',           icon: <SafetyCertificateOutlined /> },
]

// 主扫码二维码（内置 SVG 占位，离线可用，不依赖远程图片服务）
const QR_IMAGE = (() => {
  const cells = 25
  const pad = 2
  const unit = 8
  const size = (cells + pad * 2) * unit
  let seed = 20261126
  const rnd = () => {
    seed = (seed * 9301 + 49297) % 233280
    return seed / 233280
  }
  const inFinder = (x, y) =>
    (x < 7 && y < 7) || (x >= cells - 7 && y < 7) || (x < 7 && y >= cells - 7)
  const dots = []
  for (let y = 0; y < cells; y++) {
    for (let x = 0; x < cells; x++) {
      if (inFinder(x, y)) continue
      if (rnd() > 0.52) {
        dots.push(`<rect x="${(x + pad) * unit}" y="${(y + pad) * unit}" width="${unit}" height="${unit}"/>`)
      }
    }
  }
  const finder = (ox, oy) => {
    const px = (ox + pad) * unit
    const py = (oy + pad) * unit
    return `<rect x="${px}" y="${py}" width="${7 * unit}" height="${7 * unit}" fill="#000"/>` +
      `<rect x="${px + unit}" y="${py + unit}" width="${5 * unit}" height="${5 * unit}" fill="#fff"/>` +
      `<rect x="${px + 2 * unit}" y="${py + 2 * unit}" width="${3 * unit}" height="${3 * unit}" fill="#000"/>`
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">` +
    `<rect width="${size}" height="${size}" fill="#fff"/>` +
    `<g fill="#000">${dots.join('')}</g>` +
    finder(0, 0) + finder(cells - 7, 0) + finder(0, cells - 7) +
    `</svg>`
  return 'data:image/svg+xml;utf8,' + encodeURIComponent(svg)
})()

// 联络员登录：短信验证码，每次点击「获取验证码」随机生成（演示环境自动填入）
const randomSmsCode = () => {
  const digits = new Uint8Array(6)
  if (window.crypto?.getRandomValues) {
    window.crypto.getRandomValues(digits)
    return Array.from(digits, d => String(d % 10)).join('')
  }
  return Array.from({ length: 6 }, () => Math.floor(Math.random() * 10)).join('')
}

// 经营者登录：数字 + 字母图形验证码
const CAPTCHA_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
const randomCaptcha = () =>
  Array.from({ length: 4 }, () => CAPTCHA_CHARS[Math.floor(Math.random() * CAPTCHA_CHARS.length)]).join('')

const MOCK_CA_INFO = { phone: '4006682666', qq: '4006682666' }

export default function UserLogin() {
  const nav = useNavigate()
  const {
    mockEnterpriseLogin, mockSmsLogin, mockQrcodeLogin, mockCaLogin,
  } = useAuth()


  // 保持原有四种登录方式，默认进入联络员登录（仅验证码登录）
  const [tab, setTab] = useState('liaison')

  // ── 联络员登录 ──
  const [lCredit,  setLCredit]  = useState('')
  const [lCode,    setLCode]    = useState('')
  const [lName,    setLName]    = useState('')
  const [lContact, setLContact] = useState('')
  const [lPhone,   setLPhone]   = useState('')
  const [lSms,     setLSms]     = useState('')
  const [smsCode,  setSmsCode]  = useState('')   // 本次随机生成的短信验证码
  const [countdown, setCountdown] = useState(0)
  const countdownRef = useRef(null)

  // ── 经营者登录（数字字母图形验证码） ──
  const [oCredit, setOCredit] = useState('')
  const [oIdc,    setOIdc]    = useState('')
  const [oCode,   setOCode]   = useState('')
  const [oCaptcha, setOCaptcha] = useState(() => randomCaptcha())

  useEffect(() => () => {
    if (countdownRef.current) clearInterval(countdownRef.current)
  }, [])

  const goHome = () => nav('/u/home')

  const handleQrSimulate = () => {
    setTimeout(async () => {
      await mockQrcodeLogin()
      message.success('电子营业执照登录成功')
      goHome()
    }, 900)
  }

  const sendSms = () => {
    if (!/^1[3-9]\d{9}$/.test(lPhone)) { message.warning('请输入正确的手机号'); return }
    // 演示环境：每次随机生成 6 位验证码并自动填入，无需真实短信
    const code = randomSmsCode()
    setSmsCode(code)
    setLSms(code)
    message.success(`验证码已发送，本次演示验证码：${code}`)
    if (countdown <= 0) {
      // 重发等待时间：30 秒
      setCountdown(30)
      countdownRef.current = setInterval(() => {
        setCountdown(c => {
          if (c <= 1) { clearInterval(countdownRef.current); return 0 }
          return c - 1
        })
      }, 1000)
    }
  }

  const handleLiaison = async () => {
    if (!lCredit.trim())     { message.warning('请输入统一社会信用代码/注册号'); return }
    if (!lName.trim())       { message.warning('请输入企业（个体、农专）名称'); return }
    if (!/^1[3-9]\d{9}$/.test(lPhone)) { message.warning('请输入联络员手机号码'); return }
    if (!smsCode)            { message.warning('请先点击「获取验证码」'); return }
    if (!lSms)               { message.warning('请输入验证码'); return }
    if (lSms !== smsCode)    { message.error('验证码错误，请重新输入或重新获取'); return }
    // 按统一社会信用代码/注册号精确匹配经营主体（验证码登录，不校验密码）。
    // 匹配到即用该主体自己的 API Key，确保报告/历史数据按账号隔离。
    const res = findEnterpriseUserByAccount(lCredit.trim())
    if (res.ok) {
      await mockEnterpriseLogin(res.user, 'liaison')
    } else {
      await mockSmsLogin(lPhone)
    }
    message.success('联络员登录成功')
    goHome()
  }

  const handleOperator = async () => {
    if (!oCredit.trim()) { message.warning('请输入统一社会信用代码/注册号'); return }
    if (!oIdc.trim())    { message.warning('请输入身份证号码'); return }
    if (!oCode.trim())   { message.warning('请输入图形验证码'); return }
    if (oCode.trim().toUpperCase() !== oCaptcha) {
      message.error('验证码错误，请重新输入')
      setOCode('')
      setOCaptcha(randomCaptcha())
      return
    }
    // 按统一社会信用代码/注册号匹配模拟企业账号（仅限个体工商户）
    const res = findEnterpriseUserByAccount(oCredit.trim())
    const matched = res.user
    if (matched && matched.companyTypeKey !== 'individual') {
      message.warning('经营者登录仅适用于个体工商户，请改用其他登录方式')
      return
    }
    if (matched) {
      await mockEnterpriseLogin(matched, 'operator')
    } else {
      // 未匹配到演示主体时，仍绑定到一个明确的个体工商户主体，
      // 避免回退到共享 API Key 造成跨账号数据串号。
      const fallbackIndividual = ENTERPRISE_USERS.find(u => u.companyTypeKey === 'individual')
      await mockEnterpriseLogin(fallbackIndividual, 'operator')
    }
    message.success('经营者登录成功')
    goHome()
  }

  const [envOk, setEnvOk] = useState(true)
  const handleCaCheck = () => { setEnvOk(true); message.success('环境检测通过') }
  const handleCa = async () => {
    if (!envOk) { message.warning('请先完成环境安装检测'); return }
    await mockCaLogin('CA 证书用户', 'CN44202611-CA')
    message.success('CA证书登录成功')
    goHome()
  }

  return (
    <GovShell
      title="郴州AI年报平台"
      titleSub=""
      englishTitle="Chenzhou AI Annual Report Platform"
      subtitle="经营主体年报填报 · 用户登录"
    >
      <div className="gov-card u-login-card-gov">
        {/* 顶部横排 tab：保持原有四种登录方式 */}
        <div className="u-tabs-top">
          {TABS.map(t => (
            <div
              key={t.key}
              className={`u-tab-top ${tab === t.key ? 'on' : ''}`}
              role="button"
              onClick={() => setTab(t.key)}
            >
              <i>{t.icon}</i>
              <span>{t.label}</span>
            </div>
          ))}
        </div>

        {/* 登录面板 */}
        <div className="u-panel">

          {/* 电子营业执照登录 */}
          {tab === 'license' && (
            <div className="u-qr-wrap">
              <div className="u-qr">
                <img src={QR_IMAGE} alt="电子营业执照登录二维码" onError={() => {}} />
                <div className="u-qr-mask">
                  <b>电子营业执照登录二维码</b>
                  <i>企业营业执照 · 相关注册信息可查询</i>
                </div>
              </div>
              <ol className="u-qr-steps">
                <li>请下载并使用电子营业执照APP、微信或支付宝小程序扫一扫登录；</li>
                <li>企业为办事人授权时，授权事项请选择「电子政务-市场监管-企业年报」；</li>
                <li>电子营业执照使用说明</li>
              </ol>
              <Button className="u-sim u-sim-btn" onClick={handleQrSimulate}>
                模拟手机扫码确认
              </Button>
            </div>
          )}

          {/* 联络员登录：仅验证码登录，验证码在点击获取后自动填入 */}
          {tab === 'liaison' && (
            <>
              <div className="u-form-row">
                <label className="u-lab"><b>*</b>统一社会信用代码/注册号</label>
                <div className="u-ctrl">
                  <Input placeholder="请输入统一社会信用代码/注册号" value={lCredit} onChange={e => setLCredit(e.target.value)} />
                </div>
              </div>
              <div className="u-form-row">
                <label className="u-lab">联络员证件号码</label>
                <div className="u-ctrl">
                  <Input placeholder="请输入联络员证件号码" value={lCode} onChange={e => setLCode(e.target.value)} />
                </div>
              </div>
              <div className="u-form-row">
                <label className="u-lab"><b>*</b>企业（个体、农专）名称</label>
                <div className="u-ctrl">
                  <Input placeholder="请输入企业（个体、农专）名称" value={lName} onChange={e => setLName(e.target.value)} />
                </div>
              </div>
              <div className="u-form-row">
                <label className="u-lab">联络员姓名</label>
                <div className="u-ctrl">
                  <Input prefix={<UserOutlined className="u-ico" />} placeholder="请输入联络员姓名" value={lContact} onChange={e => setLContact(e.target.value)} />
                </div>
              </div>
              <div className="u-form-row">
                <label className="u-lab">联络员手机号码</label>
                <div className="u-ctrl">
                  <Input prefix={<MobileOutlined className="u-ico" />} placeholder="请输入联络员手机号码" maxLength={11} value={lPhone} onChange={e => setLPhone(e.target.value)} />
                </div>
              </div>
              <div className="u-form-row">
                <label className="u-lab">验证码</label>
                <div className="u-ctrl">
                  <div className="u-sms-row">
                    <Input placeholder="请输入验证码" maxLength={6} value={lSms} onChange={e => setLSms(e.target.value)} onPressEnter={handleLiaison} />
                    <Button className="u-sms-btn" disabled={countdown > 0} onClick={sendSms}>
                      {countdown > 0 ? `${countdown}s 后重发` : '获取验证码'}
                    </Button>
                  </div>
                </div>
              </div>
              <div className="u-actions-2col">
                <Button size="large" className="u-sec" onClick={() => message.info('请前往信息公示系统完成联络员备案')}>
                  联络员备案及变更
                </Button>
                <Button size="large" type="primary" onClick={handleLiaison}>登 录</Button>
              </div>
              <p className="u-form-tip">
                未进行联络员备案的，请先进入经办机关进行联络员备案；<br/>
                社会信用代码/注册号需与绑定的企业联络员一致；<br/>
                再使用「联络员及变更」前线核查认领；若联络员号码可登录验证或短信验证，可点击「联络员备案及变更」处理。
              </p>
            </>
          )}

          {/* 经营者登录 */}
          {tab === 'operator' && (
            <>
              <div className="u-form-row">
                <label className="u-lab">统一社会信用代码/注册号：</label>
                <div className="u-ctrl">
                  <Input placeholder="请输入统一社会信用代码/注册号" value={oCredit} onChange={e => setOCredit(e.target.value)} />
                </div>
              </div>
              <div className="u-form-row">
                <label className="u-lab">身份证号码：</label>
                <div className="u-ctrl">
                  <Input prefix={<IdcardOutlined className="u-ico" />} placeholder="请输入经营者身份证号码" value={oIdc} onChange={e => setOIdc(e.target.value)} />
                </div>
              </div>
              <div className="u-form-row">
                <label className="u-lab"><b>*</b>图形验证码：</label>
                <div className="u-ctrl">
                  <div className="u-captcha-row">
                    <Input
                      placeholder="请输入右侧数字字母验证码"
                      maxLength={4}
                      value={oCode}
                      onChange={e => setOCode(e.target.value.toUpperCase())}
                      onPressEnter={handleOperator}
                    />
                    <button
                      type="button"
                      className="u-captcha-img"
                      title="点击更换验证码"
                      onClick={() => { setOCaptcha(randomCaptcha()); setOCode('') }}
                    >
                      {oCaptcha.split('').map((c, i) => (
                        <span key={i} style={{ transform: `rotate(${(i % 2 ? 1 : -1) * (6 + i * 3)}deg)` }}>
                          {c}
                        </span>
                      ))}
                    </button>
                    <a className="u-captcha-refresh" onClick={() => { setOCaptcha(randomCaptcha()); setOCode('') }}>
                      换一张
                    </a>
                  </div>
                  <span className="u-captcha-tip">验证码由 4 位数字与字母组成，输入时不区分大小写</span>
                </div>
              </div>
              <Button size="large" type="primary" className="u-submit u-submit-center" onClick={handleOperator}>登 录</Button>
              <p className="u-form-tip">
                经营者采用此种方式登录。
                注册号在个体工商户营业执照上可查，身份证号码为营业执照上的经营者身份证号码；
                个体工商户未注册，且输入的证件号码与营业执照经营签订的一致的；
                （微信、支付宝）小程序是面向本目录下经营主体进行核实对账。
              </p>
            </>
          )}

          {/* CA 证书登录 */}
          {tab === 'ca' && (
            <div className="u-ca-wrap">
              <a className="u-ca-link" onClick={handleCaCheck}>环境安装和检测</a>
              <Button size="large" type="primary" className="u-submit u-submit-center" onClick={handleCa}>登 录</Button>
              <div className="u-ca-links">
                <a className="u-ca-link"><i>申请CA数字证书</i><span className="u-sep"> / </span><i>CA证书驱动下载</i></a>
              </div>
              <p className="u-ca-contact">
                服务电话：{MOCK_CA_INFO.phone} &nbsp;|&nbsp; 服务QQ：{MOCK_CA_INFO.qq}
              </p>
            </div>
          )}
        </div>
      </div>
    </GovShell>
  )
}
