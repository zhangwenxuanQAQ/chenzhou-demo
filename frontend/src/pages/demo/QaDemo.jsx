import React, { useState, useMemo } from 'react'
import {
  Card, Typography, Button, Space, Input, Upload, message,
} from 'antd'
import {
  QuestionCircleOutlined, RobotOutlined, SendOutlined,
  TeamOutlined, CheckCircleFilled, LeftOutlined,
  PictureOutlined, FileTextOutlined, DatabaseOutlined,
  CloudUploadOutlined, SyncOutlined, PaperClipOutlined,
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import GovShell from './GovShell'
import './demo.css'

const { Text, Paragraph } = Typography

// 三组自然对话：业务方/老板会怎么问
const BOT_DIALOGS = [
  {
    key: 'deadline',
    tag: 'Q1',
    contextHints: [
      '已检测到统一社会信用代码：91431000MA4L1ABC2K',
      '已检测到企业类型：有限责任公司',
      '已检测到所属辖区：北湖区（郴州市）',
    ],
    user: '你好，2025 年度年报什么时候截止？',
    bot: [
      '根据《企业信息公示暂行条例》第九条、《湖南省市场主体登记管理条例》实施细则：',
      '　· 年报填报期：2026年1月1日 — 2026年6月30日',
      '　· 个体工商户可延至 2026年9月30日',
      '',
      '你的公司属于"有限责任公司"，请在 2026年6月30日前完成填报。建议留 1 周缓冲，避免钉钉/邮箱通知遗漏。',
    ].join('\n'),
    tokens: 1820,
    latency: '1.0s',
    toolHints: ['regulation_lookup', 'date_range_check'],
  },
  {
    key: 'partner',
    tag: 'Q2',
    contextHints: [
      '工商登记：3 名股东 + 2 名自然人',
      '股权登记表：股东 A 已实缴 70%',
    ],
    user: '我们公司今年增资 200 万，年报里要怎么填？',
    bot: [
      '增资 200 万需要在年报的「注册资本 / 实缴资本 / 股东出资信息」字段体现：',
      '',
      '　1. 注册资本栏：填写最新登记值（变更前 → 变更后）',
      '　2. 股东出资信息：按股东分别填写「认缴数额 / 实缴数额 / 出资方式 / 出资时间」',
      '　3. 货币 / 股权 / 实物 / 知识产权几种方式的支持选择',
      '',
      '你公司股东 A 已实缴 70%，请在"出资时间"栏补齐 2026 年实缴金额与日期，并保留股权变更凭证。',
    ].join('\n'),
    tokens: 1437,
    latency: '0.8s',
    toolHints: ['opensql_decrypt', 'capital_flow_lookup'],
  },
  {
    key: 'violation',
    tag: 'Q3',
    contextHints: [
      '已检测到行政处罚（2025-03）：1 条',
      '信用分级：B 级（次低）',
    ],
    user: '去年我们有一笔行政处罚，今年年报还要申报吗？会扣分吗？',
    bot: [
      '需要申报。根据《国家企业信用信息公示管理办法》第 14 条：',
      '',
      '　· 行政处罚自处罚决定作出之日起 2 年内，需在"行政处罚信息"栏目公示',
      '　· 未按时公示会被列入经营异常名录（"未按期年报"类别）',
      '',
      '已为你代收「在以下字段」：',
      '> 行政处罚编号：郴北市监罚字〔2025〕0302号',
      '> 处罚事由：未按期年报',
      '> 处罚依据：[《企业信息公示暂行条例》第 13 条]',
      '',
      '对信用分级评估：本年度将触发"被扣分"，建议配合整改措施。',
    ].join('\n'),
    tokens: 2210,
    latency: '1.3s',
    toolHints: ['violation_registry', 'credit_score_lookup'],
  },
]

const KNOWLEDGE_CARDS = [
  { title: '年报填报期',   body: '2026/01/01 - 2026/06/30',        tag: '工商' },
  { title: '注册资本',     body: '认缴 / 实缴差额自动校验',        tag: '规则' },
  { title: '经营异常名单', body: '未年报 / 异常名录 自查',         tag: '信用' },
  { title: '许可有效期',   body: '到期日前 60 天预警',            tag: '联动' },
  { title: '社保参保人数', body: '≥ 从业人数 × 95%',              tag: '联动' },
]

/** 知识库建设与维护：文档入库 → 解析分片 → 建索引 → 可被召回 */
const KB_DOCS = [
  { name: '企业信息公示暂行条例.pdf', type: 'PDF', chunks: 214, status: '已索引' },
  { name: '湖南省年报填报指引（2026）.docx', type: 'DOCX', chunks: 128, status: '已索引' },
  { name: '年报常见问题问答集.xlsx', type: 'XLSX', chunks: 96, status: '已索引' },
  { name: '许可事项字段口径说明.md', type: 'MD', chunks: 41, status: '待重建' },
]

const KB_STATS = { bases: 3, docs: 126, chunks: 1842 }

export default function QaDemo() {
  const nav = useNavigate()
  const [dialogs, setDialogs] = useState([BOT_DIALOGS[0]])
  const [input, setInput] = useState('')
  const [activeIndex, setActiveIndex] = useState(0)
  const [files, setFiles] = useState([])

  const allHints = useMemo(() => [
    { k: '当前会话：2026-02-03 会话 38281', v: true },
    { k: '在线知识库：郴州AI年报知识库 v3.1', v: true },
    { k: 'OCR 识别命中：营业执照（北工商）', v: true },
  ], [])

  const active = dialogs[activeIndex]

  /** 附件只做演示：不上传后端，仅用于展示多模态提问链路 */
  const handlePickFile = (kind) => (file) => {
    setFiles(prev => [...prev, { name: file.name, kind }])
    message.success(`已添加${kind === 'image' ? '图片' : '文件'}：${file.name}（演示）`)
    return Upload.LIST_IGNORE
  }

  const handleSend = () => {
    if (!input.trim() && !files.length) return
    const hasImage = files.some(f => f.kind === 'image')
    const hasDoc = files.some(f => f.kind === 'file')
    const parsed = [
      hasImage ? `已调用 OCR 识别图片「${files.find(f => f.kind === 'image').name}」，提取 3 项字段` : '',
      hasDoc ? `已解析文件「${files.find(f => f.kind === 'file').name}」，抽取 5 段正文` : '',
    ].filter(Boolean)
    const next = {
      key: `q${Date.now()}`,
      tag: `Q${dialogs.length + 1}`,
      contextHints: allHints.map(h => h.k),
      user: input || '（仅上传附件提问）',
      files: [...files],
      parsed,
      bot: [
        parsed.length ? `${parsed.join('；')}。` : '',
        '已检索到相关条款，请在 2026-06-30 前完成年报填报。',
        '',
        '（在线调用 regulation_lookup 完成合规检查）',
      ].filter(Boolean).join('\n'),
      tokens: 980,
      latency: '0.7s',
      toolHints: [...(hasImage ? ['ocr_extract'] : []), ...(hasDoc ? ['document_parse'] : []), 'regulation_lookup'],
    }
    setDialogs((prev) => [...prev, next])
    setActiveIndex(dialogs.length)
    setInput('')
    setFiles([])
  }

  const addDialog = (i) => {
    setActiveIndex(i)
    setDialogs((prev) => {
      if (prev.some((d) => d.key === BOT_DIALOGS[i].key)) return prev
      return [...prev, BOT_DIALOGS[i]]
    })
  }

  return (
    <GovShell subtitle="演示场景二 · 智能问答">
      <div className="gov-card">
        <div className="demo-page">
          <div className="demo-header">
            <div className="demo-header-title">
              场景二 · 智能问答演示
              <span className="gov-tag gold">接机器人平台「小郴」</span>
            </div>
            <Space className="demo-header-hint">
              <Text type="secondary" style={{ fontSize: 12 }}>
                {dialogs.length} 轮对话　·　多轮上下文　·　3 类工具调用
              </Text>
              <Button icon={<span style={{ marginRight: 4 }}>＋</span>}>追加剧本</Button>
              <Button icon={<LeftOutlined />} onClick={() => nav('/demo')}>返回演示中心</Button>
            </Space>
          </div>

          <div className="demo-banner demo-banner-qa">
            <QuestionCircleOutlined />
            <div style={{ flex: 1 }}>
              <div className="demo-banner-title">智能问答 —— 老板问，AI 答</div>
              <div className="demo-banner-desc">
                知识库可建设可维护（上传 → 解析分片 → 建索引 → 召回），提问支持文字、图片、文件多模态，结合主体画像与知识片段生成个性化答复。
              </div>
            </div>
          </div>

          <div className="demo-grid" style={{ gridTemplateColumns: '300px 1fr 290px' }}>
            {/* 左：剧本选择 */}
            <div className="demo-scroll">
              <div className="demo-list">
                {BOT_DIALOGS.map((d, i) => (
                  <Card
                    key={d.key}
                    size="small"
                    hoverable
                    className={`demo-card ${activeIndex === i ? 'active' : ''}`}
                    onClick={() => addDialog(i)}
                    bodyStyle={{ padding: 12 }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className="gov-tag">{d.tag}</span>
                      <span style={{ fontWeight: 700, fontSize: 13, color: '#333' }}>{d.user.slice(0, 14)}…</span>
                    </div>
                    <Paragraph type="secondary" style={{ fontSize: 12, margin: '6px 0 0' }} ellipsis={{ rows: 2 }}>
                      {d.bot.slice(0, 80)}…
                    </Paragraph>
                  </Card>
                ))}
                {dialogs.length > BOT_DIALOGS.length && (
                  <Card size="small" bodyStyle={{ padding: 12 }}>
                    <Text type="secondary" style={{ fontSize: 12 }}>
                      本轮对话由你输入：「{dialogs[dialogs.length - 1].user.slice(0, 12)}…」
                    </Text>
                  </Card>
                )}
              </div>
            </div>

            {/* 中：对话区 */}
            <div className="demo-card" style={{ background: '#fff', padding: 16 }}>
              <div style={{ marginBottom: 12 }}>
                {active?.contextHints?.map((h, i) => (
                  <span key={i} className="demo-chip green" style={{ marginRight: 6 }}>
                    <CheckCircleFilled style={{ marginRight: 4 }} />{h}
                  </span>
                ))}
              </div>

              <div style={{ display: 'flex', gap: 10, marginBottom: 12 }}>
                <RobotOutlined style={{ fontSize: 28, color: '#a67c00' }} />
                <div>
                  <Text strong>年报问答 · 小郴机器人</Text>
                  <div style={{ fontSize: 12, color: '#999' }}>
                    已接入：知识库 v3.1 + 工商在线 + 信用库 / 在线运行时
                  </div>
                </div>
              </div>

              {/* 用户消息：金色浅底 */}
              <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 12 }}>
                <div style={{
                  maxWidth: '70%', width: '70%',
                  padding: '8px 12px',
                  background: '#f8f1df',
                  border: '1px solid #e6d2a2',
                  borderRadius: '2px',
                  fontSize: 13,
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 4, marginBottom: 4 }}>
                    <TeamOutlined style={{ color: '#a67c00' }} />
                    <Text strong style={{ color: '#7a5a12' }}>郴州鑫盛电子 · 张三（老板）</Text>
                  </div>
                  {active?.user}
                  {!!active?.files?.length && (
                    <div className="qa-files">
                      {active.files.map((f, i) => (
                        <span key={i} className="qa-file-chip">
                          {f.kind === 'image' ? <PictureOutlined /> : <PaperClipOutlined />}
                          {f.name}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* 机器人回复 */}
              <div style={{ display: 'flex', gap: 10, marginBottom: 12 }}>
                <RobotOutlined style={{ fontSize: 28, color: '#a67c00' }} />
                <div style={{ flex: 1, maxWidth: 700 }}>
                  <div style={{
                    padding: '10px 12px',
                    background: '#fdfbf5',
                    border: '1px solid #eae3d2',
                    borderRadius: '2px',
                    fontSize: 13,
                    lineHeight: 1.7,
                    whiteSpace: 'pre-wrap',
                  }}>
                    {active?.bot}
                  </div>
                  <div style={{ marginTop: 6 }}>
                    {active?.toolHints?.map((t) => (
                      <span key={t} className="demo-chip">{t}</span>
                    ))}
                  </div>
                  <div className="demo-token-stat">
                    tokens: {active?.tokens}　·　推理 {active?.latency}　·　置信度 0.92
                  </div>
                </div>
              </div>

              {!!files.length && (
                <div className="qa-files" style={{ marginBottom: 8 }}>
                  {files.map((f, i) => (
                    <span key={i} className="qa-file-chip">
                      {f.kind === 'image' ? <PictureOutlined /> : <PaperClipOutlined />}
                      {f.name}
                      <i onClick={() => setFiles(prev => prev.filter((_, idx) => idx !== i))}>×</i>
                    </span>
                  ))}
                </div>
              )}
              <div style={{ display: 'flex', gap: 8 }}>
                <Upload showUploadList={false} beforeUpload={handlePickFile('image')} accept="image/*">
                  <Button icon={<PictureOutlined />}>图片</Button>
                </Upload>
                <Upload showUploadList={false} beforeUpload={handlePickFile('file')}>
                  <Button icon={<FileTextOutlined />}>文件</Button>
                </Upload>
                <Input
                  placeholder="继续向小郴提问，可文字 / 图片 / 文件（演示模拟）…"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onPressEnter={handleSend}
                  style={{ flex: 1 }}
                />
                <Button type="primary" icon={<SendOutlined />} onClick={handleSend}>
                  发送
                </Button>
              </div>
            </div>

            {/* 右：知识库建设与维护 + 召回卡片 */}
            <div className="demo-scroll">
              <div style={{ marginBottom: 10 }}>
                <Text strong style={{ fontSize: 13, color: '#7a5a12' }}>知识库建设与维护</Text>
                <Paragraph type="secondary" style={{ fontSize: 12, margin: '4px 0 8px' }}>
                  {KB_STATS.bases} 个知识库 · {KB_STATS.docs} 篇文档 · {KB_STATS.chunks.toLocaleString()} 个分片
                </Paragraph>
                <Space size={6} style={{ marginBottom: 8 }}>
                  <Upload showUploadList={false} beforeUpload={() => { message.success('文档已上传，进入解析队列（演示）'); return Upload.LIST_IGNORE }}>
                    <Button size="small" icon={<CloudUploadOutlined />}>上传文档</Button>
                  </Upload>
                  <Button size="small" icon={<SyncOutlined />} onClick={() => message.success('已触发增量索引重建（演示）')}>
                    重建索引
                  </Button>
                </Space>
                <div className="qa-kb-docs">
                  {KB_DOCS.map(d => (
                    <div key={d.name} className="qa-kb-doc">
                      <span className="gov-tag">{d.type}</span>
                      <div className="qa-kb-doc-body">
                        <b title={d.name}>{d.name}</b>
                        <i>{d.chunks} 个分片</i>
                      </div>
                      <span className={`qa-kb-status ${d.status === '已索引' ? 'ok' : ''}`}>{d.status}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div style={{ margin: '14px 0 12px', borderTop: '1px dashed #e6d2a2', paddingTop: 12 }}>
                <Text strong style={{ fontSize: 13, color: '#7a5a12' }}>
                  <DatabaseOutlined style={{ marginRight: 5 }} />知识卡片（自动召回）
                </Text>
                <Paragraph type="secondary" style={{ fontSize: 12, margin: '4px 0 8px' }}>
                  当前问题命中以下结构化知识，机器人答案置信度由这些卡片加权。
                </Paragraph>
              </div>
              <div className="demo-list">
                {KNOWLEDGE_CARDS.map((k) => (
                  <Card key={k.title} size="small" className="demo-card" bodyStyle={{ padding: 12 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className="gov-tag">{k.tag}</span>
                      <Text strong style={{ fontSize: 12, color: '#333' }}>{k.title}</Text>
                    </div>
                    <Paragraph type="secondary" style={{ fontSize: 12, margin: '6px 0 0' }}>
                      {k.body}
                    </Paragraph>
                  </Card>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </GovShell>
  )
}
