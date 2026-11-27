import React from 'react'
import dayjs from 'dayjs'
import './gov.css'

/* ────────────────────────────────────────────────────────────
   国家企业信用信息公示系统（湖南）风格 · 共享外壳
   白底横幅（国徽 + 金色标题 + 长城水墨） + 金色信息条 + 白卡片
   ──────────────────────────────────────────────────────────── */

const STAR_PATH = 'M0,-10 L2.2,-3.1 L9.5,-3.1 L3.6,1.2 L5.9,8.1 L0,3.8 L-5.9,8.1 L-3.6,1.2 L-9.5,-3.1 L-2.2,-3.1 Z'

/** 简化国徽（红底 + 五星 + 天安门 + 齿轮麦穗） */
export function NationalEmblem({ size = 54 }) {
  const stars = [
    { x: 50, y: 31, s: 1.15 },
    { x: 33, y: 23, s: 0.42 },
    { x: 45, y: 19, s: 0.38 },
    { x: 57, y: 19, s: 0.38 },
    { x: 68, y: 24, s: 0.42 },
  ]
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" aria-hidden="true">
      <circle cx="50" cy="50" r="48" fill="#bd160d" />
      <circle cx="50" cy="50" r="43.5" fill="none" stroke="#f8dc7c" strokeWidth="1.1" opacity=".9" />
      {stars.map((st, i) => (
        <path key={i} d={STAR_PATH} fill="#ffdf6b" transform={`translate(${st.x} ${st.y}) scale(${st.s})`} />
      ))}
      {/* 天安门城楼 */}
      <g fill="#ffdf6b">
        <path d="M28 58 L36 50 L64 50 L72 58 Z" />
        <rect x="30" y="58" width="40" height="3" />
        <rect x="34" y="61" width="32" height="15" />
        <rect x="29" y="76" width="42" height="3" />
      </g>
      <path d="M44 76 L44 70 A6 6 0 0 1 56 70 L56 76 Z" fill="#bd160d" />
      {/* 底部齿轮 */}
      <g fill="#ffdf6b">
        {Array.from({ length: 14 }).map((_, i) => (
          <rect key={i} x="49" y="91" width="2" height="5" transform={`rotate(${i * (360 / 14)} 50 50)`} />
        ))}
      </g>
      {/* 两侧麦穗 */}
      <path d="M23 63 Q13 73 21 87 M77 63 Q87 73 79 87" stroke="#ffdf6b" strokeWidth="2.2" fill="none" strokeLinecap="round" />
    </svg>
  )
}

/** 长城 / 山峦水墨纹理（横幅右侧） */
function GreatWallTexture() {
  return (
    <svg className="gov-banner-texture" viewBox="0 0 600 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs>
        <linearGradient id="gw-mountain" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#d8bd86" stopOpacity=".5" />
          <stop offset="1" stopColor="#d8bd86" stopOpacity=".04" />
        </linearGradient>
      </defs>
      <path d="M0 76 Q80 34 150 58 T300 42 T450 56 T600 30 L600 100 L0 100 Z" fill="url(#gw-mountain)" />
      <path d="M0 88 Q100 60 200 76 T400 66 T600 52 L600 100 L0 100 Z" fill="#e2cb99" opacity=".38" />
      <path d="M110 72 L168 50 L222 60 L280 42 L340 54 L402 36 L462 48 L520 34"
        stroke="#c4a463" strokeWidth="2.6" fill="none" opacity=".35" strokeLinejoin="round" />
      <path d="M130 66 L130 58 M180 54 L180 46 M240 57 L240 49 M300 46 L300 38 M360 50 L360 42 M420 40 L420 32 M480 44 L480 36"
        stroke="#c4a463" strokeWidth="2.2" opacity=".32" />
    </svg>
  )
}

/** 政府门户外壳 */
export default function GovShell({
  user,
  subtitle,
  title,
  titleSub,
  englishTitle,
  onLogout,
  extraRight,
  children,
  wide = false,
}) {
  const today = dayjs().format('YYYY年M月D日')
  const displayName = user?.display_name || user?.username || user?.company || '经营主体'
  const mainTitle = title || '国家企业信用信息公示系统'
  const mainTitleSub = titleSub === undefined ? '（湖南）' : titleSub
  const subTitle = englishTitle === undefined
    ? 'National Enterprise Credit Information Publicity System'
    : englishTitle

  return (
    <div className="gov-shell">
      <div className="gov-top-line" />

      {/* 白底品牌横幅 */}
      <div className="gov-banner">
        <GreatWallTexture />
        <div className="gov-banner-inner">
          <NationalEmblem size={56} />
          <div className="gov-banner-text">
            <h1>{mainTitle}<span>{mainTitleSub}</span></h1>
            <p>{subTitle}</p>
          </div>
        </div>
      </div>

      {/* 金色信息条 */}
      <div className="gov-infobar">
        <div className="gov-infobar-inner">
          <div className="gov-info-left">
            <span className="gov-clock">◷</span>
            <span>{today}</span>
            <span className="gov-info-sep" />
            <span className="gov-info-user">👤 {displayName}　欢迎您</span>
          </div>
          <div className="gov-info-right">
            {extraRight}
            {onLogout && (
              <button type="button" className="gov-logout" onClick={onLogout}>
                <span className="gov-logout-icon">⏻</span> 退出登录
              </button>
            )}
          </div>
        </div>
      </div>

      {/* 主体 */}
      <div className={`gov-main ${wide ? 'gov-main-wide' : ''}`}>{children}</div>

      {/* 页脚 */}
      <div className="gov-footer">
        <p>主办单位：郴州市市场监督管理局　·　技术支持：郴州AI年报平台</p>
        <p>服务热线：0735-12345（湘易办）　© 2026 郴州AI年报平台</p>
      </div>
    </div>
  )
}

/** 区块标题（左侧金色竖条，与截图一致） */
export function GovSectionTitle({ children, extra }) {
  return (
    <div className="gov-section-title">
      <span>{children}</span>
      {extra && <span className="gov-section-extra">{extra}</span>}
    </div>
  )
}

/** 金色线性功能图标网格（截图中第一屏的 7+4 图标区） */
export function GovIconGrid({ items, columns = 7 }) {
  return (
    <div className="gov-icon-grid" style={{ gridTemplateColumns: `repeat(${columns}, 1fr)` }}>
      {items.map((it, i) => (
        <div
          key={i}
          className={`gov-icon-item ${it.active ? 'active' : ''} ${it.disabled ? 'disabled' : ''}`}
          onClick={it.onClick}
          title={it.title || it.label}
        >
          <span className="gov-icon-svg">{it.icon}</span>
          <span className="gov-icon-label">{it.label}</span>
        </div>
      ))}
    </div>
  )
}
