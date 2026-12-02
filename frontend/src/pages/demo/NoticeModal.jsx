import React, { useRef, useState, useEffect } from 'react'
import { Modal, Button, Checkbox } from 'antd'
import { FileTextOutlined, ArrowDownOutlined } from '@ant-design/icons'
import { FILLING_NOTICE_TITLE, FILLING_NOTICE_LINES } from '../../data/fillingNotice'
import './NoticeModal.css'

/**
 * 填报须知弹窗。
 * firstTime=true 时必须滚动到底部并勾选确认后才能关闭，用于首次登录强制阅读。
 */
export default function NoticeModal({ open, firstTime = false, onConfirm, onCancel }) {
  const bodyRef = useRef(null)
  const [reachedBottom, setReachedBottom] = useState(!firstTime)
  const [agreed, setAgreed] = useState(!firstTime)

  useEffect(() => {
    if (!open) return
    setReachedBottom(!firstTime)
    setAgreed(!firstTime)
    // 打开时重置滚动位置；正文不足一屏时直接视为已阅读完，避免无法确认
    requestAnimationFrame(() => {
      const el = bodyRef.current
      if (!el) return
      el.scrollTop = 0
      if (firstTime && el.scrollHeight - el.clientHeight <= 8) {
        setReachedBottom(true)
      }
    })
  }, [open, firstTime])

  const handleScroll = (e) => {
    if (reachedBottom) return
    const el = e.currentTarget
    if (el.scrollTop + el.clientHeight >= el.scrollHeight - 12) {
      setReachedBottom(true)
    }
  }

  // 一键阅读至文末：滚动到正文底部并解锁勾选/确认
  const readToEnd = () => {
    const el = bodyRef.current
    if (el) el.scrollTop = el.scrollHeight
    setReachedBottom(true)
  }

  const canConfirm = reachedBottom && agreed

  return (
    <Modal
      open={open}
      title={
        <span className="notice-modal-title">
          <FileTextOutlined /> {FILLING_NOTICE_TITLE}
        </span>
      }
      width={860}
      centered
      transitionName=""
      maskClosable={!firstTime}
      closable={!firstTime}
      keyboard={!firstTime}
      destroyOnClose
      className="notice-modal-gov"
      onCancel={onCancel}
      footer={
        <div className="notice-modal-footer">
          <div className="notice-modal-hint">
            {firstTime && !reachedBottom && (
              <span className="notice-scroll-tip"><ArrowDownOutlined /> 请滚动阅读至文末后方可确认</span>
            )}
            {firstTime && !reachedBottom && (
              <Button type="link" size="small" className="notice-read-end" onClick={readToEnd}>
                一键阅读至文末
              </Button>
            )}
            {reachedBottom && <span>您已阅读全部须知内容</span>}
          </div>
          <div className="notice-modal-btns">
            {!firstTime && <Button onClick={onCancel}>关闭</Button>}
            <Checkbox
              checked={agreed}
              disabled={!reachedBottom}
              onChange={e => setAgreed(e.target.checked)}
              className="notice-agree-check"
            >
              我已阅读并知悉上述须知
            </Checkbox>
            <Button type="primary" disabled={!canConfirm} onClick={onConfirm}>
              确认并继续
            </Button>
          </div>
        </div>
      }
    >
      <div className="notice-modal-sub">
        郴州市经营主体AI年报服务平台 · 企业年度报告填报须知（请先完整阅读）
      </div>
      <div
        ref={bodyRef}
        className="notice-modal-body"
        onScroll={handleScroll}
      >
        <h3>{FILLING_NOTICE_TITLE}</h3>
        {FILLING_NOTICE_LINES.map((line, i) => (
          <p key={i} className={line.startsWith('  ') ? 'notice-indent' : ''}>
            {line || '\u00a0'}
          </p>
        ))}
        <div className="notice-modal-end">— 须知全文结束 —</div>
      </div>
    </Modal>
  )
}
