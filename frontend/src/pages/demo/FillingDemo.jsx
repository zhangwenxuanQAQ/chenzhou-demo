import React, { useState, useMemo } from 'react'
import {
  Card, Typography, Button, Space,
} from 'antd'
import {
  RocketOutlined, ThunderboltOutlined,
  ToolOutlined, RobotOutlined, FileTextOutlined,
  LeftOutlined,
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import GovShell from './GovShell'
import './demo.css'

const { Text, Paragraph } = Typography

// 5 个演示剧本：模拟企业老板、特别是 CSV 业务在手客户的填报驾驶舱场景
const SCRIPTS = [
  {
    key: 'basic',
    title: '基础信息全量自动填充',
    tag: '场景 A',
    source: '营业执照 OCR + 在线营业执照库',
    summary: 'OCR 识别营业执照上的 6 项基础信息，自动填入「基础信息」节。',
    fields: [
      { code: '企业名称', value: '郴州鑫盛电子有限公司' },
      { code: '统一社会信用代码', value: '91431000MA4L1ABC2K' },
      { code: '法定代表人', value: '张三' },
      { code: '注册资本', value: '500.00万' },
      { code: '成立日期', value: '2018-06-12' },
      { code: '营业期限', value: '长期' },
      { code: '注册地址', value: '湖南省郴州市北湖区解放路 188 号' },
      { code: '联系电话', value: '0735-2888888' },
    ],
    sub: [
      '1. OCR 识别营业执照图片，提取 6 项结构化数据',
      '2. 调用工商在线库校验统一社会信用代码匹配度 100%',
      '3. 自动填充「基础信息」节 8 个字段',
      '4. 提示用户补充经营范围（非 OCR 项）',
    ],
  },
  {
    key: 'financial',
    title: '财务信息联动校验',
    tag: '场景 B',
    source: '上年度工商年报数据（已申报）',
    summary: '查询工商系统后，自动带入上年度财务数据，并执行 3 条联动校验。',
    fields: [
      { code: '资产总额', value: '1250.30万' },
      { code: '负债总额', value: '380.60万' },
      { code: '净资产', value: '869.70万' },
      { code: '营业总收入', value: '800.00万' },
      { code: '净利润', value: '45.20万' },
      { code: '从业人数', value: '38人' },
      { code: '社保参保人数', value: '38' },
    ],
    sub: [
      '1. 调用工商接口，拉取 2024 年报财务数据',
      '2. 自动计算净资产 = 资产总额 - 负债总额（通过）',
      '3. 联动校验：营业总收入 > 净利润（通过）',
      '4. 联动校验：社保参保人数 ≥ 从业人数 0.95 倍（通过）',
    ],
  },
  {
    key: 'linkage',
    title: '许可信息联动必填',
    tag: '场景 C',
    source: '上一节「是否取得许可」选择',
    summary: '根据「是否取得许可」选择，自动展开许可行业、许可证号、有效期等 6 个字段。',
    fields: [
      { code: '是否取得许可', value: '答复：是' },
      { code: '许可证编号', value: 'JX2024188321' },
      { code: '许可颁发机构', value: '郴州市市场监督管理局' },
      { code: '许可有效期', value: '2026-06-30' },
      { code: '许可经营范围', value: '电子产品制造与销售' },
      { code: '许可证PDF', value: '(文件已上传：许可证扫描件.pdf)' },
    ],
    sub: [
      '1. 检测「是否取得许可」= 是，触发联动规则',
      '2. 展开「许可证编号 / 颁发机构 / 有效期 / 经营范围 / PDF 上传」5 项',
      '3. 从许可证扫描件 OCR 识别到期日 = 2026-06-30',
      '4. 校验有效期 > 当前日期，提示「将于 2026 年 6 月到期，建议续期」',
    ],
  },
  {
    key: 'risk',
    title: '信用状况与异常核查',
    tag: '场景 D',
    source: '信用中国 + 经营异常名录',
    summary: '自动核查企业是否处于经营异常名录、严重违法名录，并给出建议。',
    fields: [
      { code: '是否列入经营异常', value: '答复：否' },
      { code: '是否列入严重违法', value: '答复：否' },
      { code: '有无行政处罚', value: '答复：否' },
      { code: '是否具有股权冻结', value: '答复：否' },
    ],
    sub: [
      '1. 查询「国家企业信用信息公示系统」+「信用中国」',
      '2. 命中经营异常名录 / 严重违法名录 0 条',
      '3. 命中行政处罚记录 0 条',
      '4. 自动生成信用状况说明：「信用状况良好」',
    ],
  },
  {
    key: 'submit',
    title: '归档提交 + 一键生成摘要',
    tag: '场景 E',
    source: '已填报 158 项 / 共 158 项',
    summary: '全量数据填报完成，自动执行一致性核查 + 摘要生成 + 提交审核。',
    fields: [
      { code: '提交声明', value: '确认已阅读《企业年报公示声明》' },
      { code: '法定代表人签字', value: '张三' },
      { code: '提交日期', value: '2026-01-25' },
    ],
    sub: [
      '1. 必填项核查：158 项均不为空，通过',
      '2. 一致性核查：关键字段与工商在线比对，无矛盾',
      '3. 自动生成填报摘要（PDF）：1 页 A4，6 个核心指标',
      '4. 调用报表生成 Agent，按定制模板输出《郴州年报 v1.0》',
    ],
  },
]

export default function FillingDemo() {
  const nav = useNavigate()
  const [scripts] = useState(SCRIPTS)
  const [activeKey, setActiveKey] = useState('basic')
  const [currentScript, setCurrentScript] = useState(SCRIPTS[0])
  const [currentStep, setCurrentStep] = useState('基础信息')

  const stats = useMemo(() => ({
    allTag: 'AI 驱动 · 边问边填 · 联动校验 · 自动生成',
    done: 154,
    total: 158,
    lines: SCRIPTS,
  }), [])

  const activeScript = currentScript

  return (
    <GovShell subtitle="演示场景一 · 智能填报">
      <div className="gov-card">
        <div className="demo-page">
          <div className="demo-header">
            <div className="demo-header-title">
              场景一 · 智能填报演示
              <span className="gov-tag gold">已入库 5 部门表单 · 全部 v1.0 已发布</span>
            </div>
            <Space className="demo-header-hint">
              <Text type="secondary" style={{ fontSize: 12 }}>
                提示：左侧为演示剧本，右侧为填报表单布局（mock）
              </Text>
              <Button icon={<ThunderboltOutlined />}>开始演示</Button>
              <Button icon={<LeftOutlined />} onClick={() => nav('/demo')}>返回演示中心</Button>
            </Space>
          </div>

          <div className="demo-banner">
            <RocketOutlined />
            <div style={{ flex: 1 }}>
              <div className="demo-banner-title">智能填报 —— 长表单变形填 158 项</div>
              <div className="demo-banner-desc">
                特定条件身份核验 → 部门数据自动归集 → 与系统字段智能匹配 → 已有数据自动带出 → 生成填报结果 → 一致性校验与摘要归档
              </div>
            </div>
          </div>

          {/* 场景一必备链路：身份核验 → 数据归集 → 字段匹配 → 生成结果 */}
          <div className="demo-verify">
            <div className="demo-verify-cell">
              <span className="demo-verify-step">1</span>
              <div>
                <b>身份核验</b>
                <p>统一社会信用代码 + 联络员手机号 + 电子营业执照扫码，核验通过可填报</p>
              </div>
            </div>
            <div className="demo-verify-cell">
              <span className="demo-verify-step">2</span>
              <div>
                <b>数据自动归集</b>
                <p>已归集 5 个部门 / 12 类数据：工商、税务、社保、许可、信用</p>
              </div>
            </div>
            <div className="demo-verify-cell">
              <span className="demo-verify-step">3</span>
              <div>
                <b>字段智能匹配</b>
                <p>归集数据与年报信息项自动映射，匹配 154 / 158 项，差异项高亮待补</p>
              </div>
            </div>
            <div className="demo-verify-cell">
              <span className="demo-verify-step">4</span>
              <div>
                <b>生成填报结果</b>
                <p>已有数据字段直接生成填报结果，确认后一键提交公示</p>
              </div>
            </div>
          </div>

          {/* 步骤条：基础信息 / 财务信息 / 许可联动 / 信用状态 / 归档提交 */}
          <div className="demo-stepbar">
            {['基础信息', '财务信息', '许可信息', '信用状态', '归档提交'].map((s, idx) => (
              <React.Fragment key={s}>
                <span
                  className={`step-chip ${idx === 0 ? 'active' : 'done'}`}
                  onClick={() => setCurrentStep(s)}
                >
                  {idx + 1}. {s}
                </span>
                {idx < 4 && <span className="step-sep">›</span>}
              </React.Fragment>
            ))}
            <span className="step-current">
              当前节：<strong>{currentStep}</strong>
              <span style={{ marginLeft: 16 }}>
                填报进度：<strong>{stats.done}/{stats.total}</strong>
              </span>
            </span>
          </div>

          <div className="demo-grid" style={{ gridTemplateColumns: '330px 1fr' }}>
            {/* 左：演示剧本卡 */}
            <div className="demo-scroll">
              <div className="demo-list">
                {scripts.map((s) => (
                  <Card
                    key={s.key}
                    size="small"
                    hoverable
                    className={`demo-card ${activeKey === s.key ? 'active' : ''}`}
                    onClick={() => { setActiveKey(s.key); setCurrentScript(s); setCurrentStep(s.title) }}
                    bodyStyle={{ padding: 12 }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className="gov-tag">{s.tag}</span>
                      <span style={{ fontWeight: 700, fontSize: 13, color: '#333' }}>{s.title}</span>
                    </div>
                    <Paragraph type="secondary" style={{ fontSize: 12, margin: '6px 0 0' }} ellipsis={{ rows: 2 }}>
                      {s.summary}
                    </Paragraph>
                    <div style={{ marginTop: 6, fontSize: 12, color: '#999' }}>
                      <Text type="secondary">数据来源：</Text>
                      {s.source}
                    </div>
                  </Card>
                ))}
              </div>
            </div>

            {/* 右：填报表单布局（mock） */}
            <div className="demo-card" style={{ background: '#fff' }}>
              <Card
                size="small"
                title={
                  <Space>
                    <FileTextOutlined style={{ color: '#a67c00' }} />
                    <span>市监部门-年报（年报+清算+备案）</span>
                    <span className="gov-tag ok">v1.0</span>
                    <span className="gov-tag">{activeScript.tag}</span>
                  </Space>
                }
                extra={
                  <Button size="small" icon={<ToolOutlined />} type="link">
                    切换到 FormManage 实际页面
                  </Button>
                }
                bodyStyle={{ padding: 16 }}
              >
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                  {activeScript.fields.map((f) => (
                    <div key={f.code} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                      <span className="demo-auto-label">
                        {f.code}<em>已自动填充</em>
                      </span>
                      <div className="demo-auto-field">{f.value}</div>
                    </div>
                  ))}
                </div>

                <div style={{ marginTop: 16 }}>
                  <Text strong style={{ fontSize: 13, color: '#7a5a12' }}>AI 执行步骤</Text>
                  <div style={{ marginTop: 6 }}>
                    {activeScript.sub.map((line, i) => (
                      <div key={i} style={{ display: 'flex', gap: 8, padding: '4px 0', fontSize: 13 }}>
                        <RobotOutlined style={{ color: '#a67c00', fontSize: 12, marginTop: 2 }} />
                        <span>{line}</span>
                      </div>
                    ))}
                  </div>
                  <div className="demo-token-stat">
                    tokens: {400 + activeScript.fields.length * 28}　·　耗时 1.2s　·　完成率 100%
                  </div>
                </div>
              </Card>
            </div>
          </div>
        </div>
      </div>
    </GovShell>
  )
}
