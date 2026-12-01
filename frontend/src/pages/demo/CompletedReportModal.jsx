import React, { useEffect, useState } from 'react'
import { Button, Checkbox, Empty, Modal, Spin, Tag, message } from 'antd'
import { DownloadOutlined, FileTextOutlined } from '@ant-design/icons'
import apiClient from '../../services/api'
// 复用列表页的 .ar-view-* 版式（全局类选择器，多处引入不会冲突）
import './AnnualReportList.css'

/** 下载年报 PDF：后端生成，前端按报告名保存。列表行与查看弹窗共用。 */
export async function downloadReportPdf(record) {
  if (!record) return false
  try {
    const blob = await apiClient.downloadAnnualReportPdf(record.id)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    const name = (record.name || '年度报告').replace(/[\\/:*?"<>|]/g, '_')
    a.href = url
    a.download = `${name}.pdf`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
    message.success('PDF 已开始下载')
    return true
  } catch {
    message.error('PDF 下载失败，请稍后重试')
    return false
  }
}

/**
 * 已公示年报「查看完整年报」弹窗。
 * 列表页与填报页共用同一份详情渲染，保证文案与内容一致。
 */
export default function CompletedReportModal({ open, report, onCancel, detail: detailProp, preview = false }) {
  // preview 模式直接消费填报页组装的 detail（未提交内容也能预览），不请求后端详情接口
  const [fetched, setFetched] = useState(null)
  const [loading, setLoading] = useState(false)
  const [onlyFilled, setOnlyFilled] = useState(!preview)
  // 仅预览可用：默认隐藏不公示项，勾选后才显示（查看已公示年报始终按公示过滤）
  const [showHidden, setShowHidden] = useState(false)
  const [pdfLoading, setPdfLoading] = useState(false)
  const detail = preview ? (detailProp || null) : fetched

  useEffect(() => {
    if (preview) { setOnlyFilled(false); setShowHidden(false); return undefined }
    if (!open || !report?.id) return undefined
    let cancelled = false
    setFetched(null)
    setOnlyFilled(true)
    setLoading(true)
    apiClient.getAnnualReportDetail(report.id)
      .then(res => { if (!cancelled) setFetched(res.data || null) })
      .catch(() => { if (!cancelled) message.error('年报详情加载失败，请稍后重试') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [open, report?.id, preview])

  return (
    <Modal
      className="ar-view-modal"
      title={<span><FileTextOutlined style={{ color: '#b8860b', marginRight: 8 }} />
        {preview ? '预览完整表单' : `${report?.name || '已公示年报'} · 查看完整年报`}</span>}
      open={open}
      onCancel={onCancel}
      footer={null}
      width={1000}
      style={{ maxWidth: '96vw' }}
      destroyOnClose
    >
      {loading ? (
        <div className="ar-view-loading"><Spin size="large" /><p>正在加载年报内容…</p></div>
      ) : !detail ? (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="年报内容暂不可用" />
      ) : (
        <>
          <div className="ar-view-meta">
            <span>{report?.year} 年度</span>
            {!preview && <Tag color="success">已公示</Tag>}
            <span>模板版本：{detail.version || report?.template_version || '—'}</span>
            <span>已填 {detail.stats?.filled || 0} / {detail.stats?.total || 0} 项</span>
            {!showHidden && !!detail.stats?.hidden_steps && (
              <Tag color="default">已按公示设置隐藏 {detail.stats.hidden_steps} 个步骤</Tag>
            )}
            {!showHidden && !!detail.stats?.hidden && (
              <Tag color="default">已按公示设置隐藏 {detail.stats.hidden} 项</Tag>
            )}
            {!preview && (
              <Button size="small" icon={<DownloadOutlined />} loading={pdfLoading}
                onClick={async () => {
                  setPdfLoading(true)
                  await downloadReportPdf(report)
                  setPdfLoading(false)
                }}>下载 PDF</Button>
            )}
          </div>
          <div className="ar-view-toolbar">
            <div className="ar-view-toolbar-flags">
              <Checkbox checked={onlyFilled} onChange={e => setOnlyFilled(e.target.checked)}>
                仅显示已填写信息项
              </Checkbox>
              {preview && (
                <Checkbox checked={showHidden} onChange={e => setShowHidden(e.target.checked)}>
                  显示不公示的步骤和信息项
                </Checkbox>
              )}
            </div>
            <span className="ar-view-hint">{preview
              ? '必填项以 * 标记；勾选上方复选框可显示不公示的步骤和信息项；此视图只读'
              : '灰底项为未填写，来源标注来自接口取数或历史表单；不公示的信息项不会出现在完整年报与下载文件中'}</span>
          </div>
          <div className="ar-view-body">
            {(detail.groups || [])
              .filter(g => showHidden || !g.hidden)
              .map(g => ({
                ...g,
                visible: g.fields.filter(f =>
                  (showHidden || !f.hidden) && (!onlyFilled || f.filled)),
              }))
              .filter(g => g.visible.length)
              .map((g, i) => (
                <div className={`ar-view-group ${g.hidden ? 'is-hidden' : ''}`} key={g.code}>
                  <div className="ar-view-group-title">
                    {i + 1}. {g.name}
                    {!!g.hidden && <small className="ar-view-hidden-tag">不公示</small>}
                    <em>已填 {g.filled ?? g.visible.length}/{g.total ?? g.fields.length}</em>
                  </div>
                  <div className="ar-view-grid">
                    {g.visible.map(f => (
                      <div className={`ar-view-item ${f.hidden ? 'is-hidden' : ''}`} key={f.code}>
                        <div className="ar-view-item-name">
                          {!!f.required && <span className="ar-view-required">*</span>}{f.name}
                        </div>
                        <div className={`ar-view-item-value ${f.filled ? '' : 'is-empty'}`}>
                          {f.filled ? f.display : '—'}
                          {!!f.hidden && <small className="ar-view-hidden-tag">不公示</small>}
                          {f.source && <small>来源：{f.source}</small>}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
          </div>
        </>
      )}
    </Modal>
  )
}
