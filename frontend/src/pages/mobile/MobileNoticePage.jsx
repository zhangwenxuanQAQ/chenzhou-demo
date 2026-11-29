import React, { useState } from 'react'
import { Button, Switch, Tag, message } from 'antd'
import {
  BellOutlined, CheckCircleOutlined, ClockCircleOutlined, FileTextOutlined,
  LeftOutlined, MobileOutlined, NotificationOutlined, SafetyCertificateOutlined,
  SendOutlined, WarningOutlined,
} from '@ant-design/icons'
import './mobile.css'

const MESSAGES = [
  {
    id: 1, type: 'info', icon: <BellOutlined />, time: '2026-01-05 09:00',
    title: '2026 年度年报开始填报',
    body: '贵单位 2026 年度经营主体年报已开始，请于 6 月 30 日前完成填报。点击进入智能填报，系统可自动带入上年度数据。',
    action: '去填报', to: '/demo/filling', unread: true,
  },
  {
    id: 2, type: 'warning', icon: <WarningOutlined />, time: '2026-03-18 10:20',
    title: '材料缺失提醒',
    body: '您填报的食品经营许可证将于 2026-05-01 到期，请及时上传最新许可证，避免影响年报审核。',
    action: '补传材料', to: '/demo/filling', unread: true,
  },
  {
    id: 3, type: 'info', icon: <ClockCircleOutlined />, time: '2026-05-24 08:30',
    title: '年报截止倒计时 7 天',
    body: '距 2026 年度年报截止仅剩 7 天，您当前填报完成度 68%，建议尽快补充社保与纳税信息。',
    action: '继续填报', to: '/demo/filling', unread: false,
  },
  {
    id: 4, type: 'warning', icon: <SafetyCertificateOutlined />, time: '2026-05-28 15:42',
    title: '跨部门数据比对异常',
    body: '税务部门反馈贵单位营业收入与申报数据差异 8.6%，请核实后修改，逾期将列入经营异常名录风险提示。',
    action: '查看差异', to: '/demo/filling', unread: true,
  },
  {
    id: 5, type: 'danger', icon: <WarningOutlined />, time: '2026-06-16 09:10',
    title: '逾期未报警示',
    body: '贵单位尚未完成 2026 年度年报，已触发逾期预警。请立即补报，逾期将依法列入经营异常名录。',
    action: '立即补报', to: '/demo/filling', unread: false,
  },
]

const TYPE_STYLE = {
  info: { color: '#2f7cf6', bg: '#eef4ff' },
  warning: { color: '#e07b12', bg: '#fff7e8' },
  danger: { color: '#d4380d', bg: '#fff1ec' },
}

export default function MobileNoticePage({ onBack }) {
  const [messages, setMessages] = useState(MESSAGES)
  const [active, setActive] = useState(MESSAGES[0].id)
  const [channels, setChannels] = useState({ wechat: true, sms: true, app: false })

  const unread = messages.filter(m => m.unread).length
  const current = messages.find(m => m.id === active) || messages[0]

  const open = (m) => {
    setActive(m.id)
    setMessages(list => list.map(x => (x.id === m.id ? { ...x, unread: false } : x)))
  }

  return (
    <div className="mnp-page">
      <button className="mnp-back" onClick={onBack || (() => { window.location.hash = '#/demo' })}>
        <LeftOutlined /> 返回演示中心
      </button>

      <div className="mnp-grid">
        <div className="mnp-copy">
          <Tag color="blue">场景扩展 · 移动端服务</Tag>
          <h1>精准化提醒推送</h1>
          <p className="mnp-sub">
            面向经营主体的年报提醒服务：按申报节点、数据比对结果与风险状态自动触发，
            覆盖微信服务号、短信、APP 推送三类渠道，做到「应报尽知、未报催办、异常即警」。
          </p>

          <div className="mnp-features">
            {[
              [<NotificationOutlined />, '节点化提醒', '年报开始、截止前 30/7/1 天、逾期后自动推送'],
              [<FileTextOutlined />, '材料与字段提醒', '证照到期、材料缺失、关键字段未填自动提示'],
              [<SafetyCertificateOutlined />, '异常联动预警', '跨部门比对异常、列入异常名录风险即时通知'],
              [<CheckCircleOutlined />, '触达闭环', '已读回执、催办记录、渠道失败自动补发'],
            ].map(([icon, t, d]) => (
              <div key={t} className="mnp-feature">
                <span>{icon}</span>
                <div>
                  <strong>{t}</strong>
                  <p>{d}</p>
                </div>
              </div>
            ))}
          </div>

          <div className="mnp-policy">
            <h3><MobileOutlined /> 提醒策略（演示）</h3>
            <div className="mnp-switches">
              <label>微信服务号 <Switch size="small" checked={channels.wechat} onChange={v => setChannels(c => ({ ...c, wechat: v }))} /></label>
              <label>短信 <Switch size="small" checked={channels.sms} onChange={v => setChannels(c => ({ ...c, sms: v }))} /></label>
              <label>APP 推送 <Switch size="small" checked={channels.app} onChange={v => setChannels(c => ({ ...c, app: v }))} /></label>
            </div>
            <div className="mnp-stat">
              <div><strong>12,860</strong><span>已推送</span></div>
              <div><strong>9,432</strong><span>已读回执</span></div>
              <div><strong>1,208</strong><span>催办成功</span></div>
              <div><strong>98.6%</strong><span>触达率</span></div>
            </div>
            <Button type="primary" icon={<SendOutlined />} onClick={() => message.success('测试提醒已发送至演示账号（微信服务号）')}>
              发送测试提醒
            </Button>
          </div>
        </div>

        <div className="mnp-phone-wrap">
          <div className="mnp-phone">
            <div className="mnp-notch" />
            <div className="mnp-statusbar">
              <span>9:41</span>
              <span>5G ▮▮▮ 86%</span>
            </div>
            <div className="mnp-head">
              <div>
                <strong>郴州市场监管</strong>
                <em>年报助手 · 服务通知</em>
              </div>
              <Badge count={unread} />
            </div>

            <div className="mnp-list">
              {messages.map(m => {
                const st = TYPE_STYLE[m.type]
                return (
                  <div
                    key={m.id}
                    className={`mnp-msg ${active === m.id ? 'active' : ''}`}
                    onClick={() => open(m)}
                  >
                    <span className="mnp-msg-icon" style={{ color: st.color, background: st.bg }}>{m.icon}</span>
                    <div className="mnp-msg-body">
                      <div className="mnp-msg-top">
                        <strong>{m.title}</strong>
                        {m.unread && <i className="mnp-dot" />}
                      </div>
                      <p>{m.body}</p>
                      <div className="mnp-msg-foot">
                        <span>{m.time}</span>
                        <a onClick={(e) => { e.stopPropagation(); window.location.hash = `#${m.to}` }}>{m.action} ›</a>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>

            <div className="mnp-progress">
              <div>
                <span>2026 年度年报进度</span>
                <strong>68%</strong>
              </div>
              <div className="mnp-bar"><i style={{ width: '68%' }} /></div>
              <Button size="small" type="primary" onClick={() => { window.location.hash = '#/demo/filling' }}>继续填报</Button>
            </div>

            <div className="mnp-tabbar">
              <span className="on"><BellOutlined />消息</span>
              <span><FileTextOutlined />填报</span>
              <span><CheckCircleOutlined />进度</span>
              <span><MobileOutlined />我的</span>
            </div>
          </div>
          <p className="mnp-tip">当前查看：{current.title}</p>
        </div>
      </div>

      <div className="mnp-extra">
        <div className="mnp-card">
          <h3><ClockCircleOutlined /> 五级倒计时提醒</h3>
          <p className="mnp-card-sub">按截止时间自动筛出对应时段未填报企业，触发精准推送</p>
          <div className="mnp-countdown">
            {[
              ['30 天', '提醒启动', 1860],
              ['15 天', '未报预警', 1240],
              ['7 天', '重点催办', 860],
              ['3 天', '短信加推', 412],
              ['1 天', '最后提醒', 208],
            ].map(([d, t, n], i) => (
              <div key={d} className={`mnp-cd ${i === 2 ? 'on' : ''}`}>
                <b>{d}</b><span>{t}</span><em>{n.toLocaleString()} 户</em>
              </div>
            ))}
          </div>
          <div className="mnp-note">当前处于 <b>7 天</b> 节点：已推送 86 户，已读 74 户，跳转填报 61 户。</div>
        </div>

        <div className="mnp-card">
          <h3><CheckCircleOutlined /> 提醒触达记录</h3>
          <p className="mnp-card-sub">自动记录接收、已读与填报跳转状态，为监管催报提供依据</p>
          <table className="mnp-table">
            <thead><tr><th>提醒类型</th><th>渠道</th><th>接收</th><th>跳转</th></tr></thead>
            <tbody>
              {[
                ['截止倒计时 7 天', '服务号 + 短信', '已读', '已进入'],
                ['材料缺失提醒', '服务号', '已读', '已进入'],
                ['跨部门比对异常', '服务号 + APP', '未读', '未进入'],
                ['逾期未报预警', '短信 + APP', '已读', '已进入'],
              ].map(r => (
                <tr key={r[0]}>
                  <td>{r[0]}</td><td>{r[1]}</td>
                  <td><Tag color={r[2] === '已读' ? 'green' : 'gold'}>{r[2]}</Tag></td>
                  <td><Tag color={r[3] === '已进入' ? 'blue' : 'default'}>{r[3]}</Tag></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mnp-card">
          <h3><SafetyCertificateOutlined /> 筛选维度与逾期升级</h3>
          <p className="mnp-card-sub">状态、区域、科室与扩展维度组合筛选，逾期自动升级</p>
          <div className="mnp-chips">
            {['未填报', '逾期填报', '市 → 区县 → 乡镇', '监管科室', '主体类型', '行业', '逾期天数'].map(t => <span key={t}>{t}</span>)}
          </div>
          <div className="mnp-escalate">
            <div><b>逾期 15 天</b><span>推送科室负责人 · 建议电话催报</span></div>
            <div><b>逾期 30 天</b><span>标记高优先级 · 转入线下核查</span></div>
          </div>
          <div className="mnp-note">常用筛选条件已保存 3 组：<b>北湖区未报</b>、<b>制造业逾期</b>、<b>重点监管主体</b></div>
        </div>
      </div>
    </div>
  )
}

function Badge({ count }) {
  if (!count) return null
  return <span className="mnp-badge">{count}</span>
}
