---
name: chenzhou-context
description: 读取平台数据快照并按双向同步协议回写企业画像、当前填报状态与字段值。用于年报咨询与智能填报场景。
version: 1.0.0
platforms: [linux, windows, macos]
metadata:
  hermes:
    tags: [chenzhou, annual-report, context-sync]
---

# 平台数据双向同步

## 何时使用

- 用户询问企业画像、历年填报、当前报告进度、必填项缺失情况时
- 用户明确提供新的企业信息或填报值时
- 用户要求把识别出的材料内容写入当前报告时

## 快照字段

- `enterprise_profile`：企业画像；允许回写的键见快照中已有字段
- `history`：同模板历年填报，按 `data[字段code]` 组织
- `current.report` / `current.record_id` / `current.flow`：当前报告与流程
- `current.data`：当前填报值
- `current.fields`：字段定义（code / name / type / required / options / value）
- `client_state`：页面最新状态，优先级高于快照中已保存的值

## 回写指令

PLATFORM_SYNC_JSON:{"enterprise_profile":{"phone":"13800001234"},"current_filling":{"data":{"ANCHEYEAR":"2025年度"},"progress":80,"status":"filling"},"field_fills":[{"code":"ANCHEYEAR","value":"2025年度","field_name":"报告年度"}]}

约束：
1. 字段 code 必须存在于 `current.fields`。
2. `progress` 为 0-100 整数；`status` 只能用快照中出现过的值或 draft/filling/pending/published。
3. 用户没有明确要求修改时，禁止输出指令。
4. 指令为单行 JSON，输出后不再追加文字。
