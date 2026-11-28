---
name: form-filling
description: 根据当前表单字段、历史填报和材料内容推荐字段值、检查必填项并生成结构化回填指令。用于智能填报对话。
version: 1.0.0
platforms: [linux, windows, macos]
metadata:
  hermes:
    tags: [form-filling, field-mapping, validation]
---

# 智能填报

## 工作步骤

1. 从快照 `current.fields` 读取字段编码、名称、类型、必填标记和值域。
2. 优先使用 `client_state.data` / `current.data` 中已有值，避免重复询问。
3. 参考 `history` 中同模板历年数据，但必须提示用户确认是否沿用。
4. 对用户提供的文字或材料图片，抽取与字段对应的值并复述确认。
5. 用户明确要求写入时，输出 `PLATFORM_SYNC_JSON` 或 `FIELD_FILLS_JSON`。

## 字段匹配规则

- 优先按 `field_name` / 中文字段名匹配，其次按 `field.code`。
- 值域字段只能从 `options` 中选择，或给出最接近的候选项。
- 日期格式统一 `YYYY-MM-DD`；金额保留原单位说明。
- 无法可靠抽取的值返回空，不要猜测。

## 校验清单

- 必填项是否已填
- 统一社会信用代码是否 18 位
- 手机号是否 11 位
- 数值字段是否非负
- 日期是否合法

## 输出要求

- 用中文字段名向用户说明推荐结果。
- 回填时 `code` 使用快照中的真实字段编码。
- 用户未明确确认前，只输出建议，不输出写入指令。
