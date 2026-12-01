// 内置校验规则：管理端信息项下拉与填报页实时校验共用
export const VALIDATION_RULES = [
  { value: '', label: '不校验' },
  { value: 'unified_credit_code', label: '统一社会信用代码（18位）' },
  { value: 'reg_no', label: '注册号（字母数字）' },
  { value: 'phone', label: '手机号码' },
  { value: 'tel', label: '联系电话（手机/座机）' },
  { value: 'email', label: '电子邮箱' },
  { value: 'postal_code', label: '邮政编码（6位）' },
  { value: 'amount', label: '金额（非负数字，最多两位小数）' },
  { value: 'integer', label: '整数' },
  { value: 'positive_integer', label: '正整数（含0）' },
  { value: 'date', label: '日期' },
  { value: 'percent', label: '百分比（0~100）' },
  { value: 'id_card', label: '身份证号码' },
  { value: 'url', label: '网址 URL' },
  { value: 'text_len_50', label: '文本长度不超过 50 字' },
  { value: 'text_len_200', label: '文本长度不超过 200 字' },
]

const PATTERNS = {
  unified_credit_code: /^[0-9A-HJ-NPQRTUWXY]{18}$/i,
  reg_no: /^[0-9A-Z()-]{6,30}$/i,
  phone: /^1[3-9]\d{9}$/,
  tel: /^(1[3-9]\d{9}|0\d{2,3}-?\d{7,8})$/,
  email: /^[^\s@]+@[^\s@]+\.[^\s@]+$/,
  postal_code: /^\d{6}$/,
  amount: /^\d+(\.\d{1,2})?$/,
  integer: /^-?\d+$/,
  positive_integer: /^\d+$/,
  date: /^\d{4}[-/]\d{1,2}[-/]\d{1,2}$/,
  percent: /^\d{1,3}(\.\d{1,2})?$/,
  id_card: /^\d{17}[\dXx]$/,
  url: /^https?:\/\/\S+$/i,
}

const MESSAGES = {
  unified_credit_code: '请输入 18 位统一社会信用代码',
  reg_no: '注册号只能包含数字、字母和括号',
  phone: '请输入正确的 11 位手机号',
  tel: '请输入正确的手机号码或座机号码',
  email: '请输入正确的电子邮箱',
  postal_code: '请输入 6 位邮政编码',
  amount: '请输入非负金额，最多两位小数',
  integer: '请输入整数',
  positive_integer: '请输入非负整数',
  date: '请输入正确日期（YYYY-MM-DD）',
  percent: '请输入 0~100 的百分比',
  id_card: '请输入 18 位身份证号码',
  url: '请输入以 http:// 或 https:// 开头的网址',
}

/** 数值类规则：把数值/数字字符串归一化成可判断的数值文本；非数值返回 null */
function numericText(value) {
  if (typeof value === 'number') return Number.isFinite(value) ? String(value) : null
  if (typeof value !== 'string') return null
  // 接口回填、历史数据常以 "4780.00" / "1,000" 形式传入，需先清洗
  const text = value.trim().replace(/,/g, '')
  return /^[+-]?\d+(\.\d+)?$/.test(text) ? text : null
}

/** 返回错误文案；通过校验返回空字符串。空值由必填规则单独处理。 */
export function validateValue(rule, value) {
  if (!rule || value === undefined || value === null || value === '') return ''
  const text = Array.isArray(value) ? value.join(',') : String(value)
  if (rule === 'text_len_50') return text.length <= 50 ? '' : '长度不能超过 50 字'
  if (rule === 'text_len_200') return text.length <= 200 ? '' : '长度不能超过 200 字'
  // 整数规则按数值判断：优先走原生 Number.isInteger，避免 "888.00" 这类
  // 数值字符串被正则 /^-?\d+$/ 误判为非整数（数字输入框回填场景常见）。
  if (rule === 'integer' || rule === 'positive_integer') {
    const num = numericText(value)
    const n = num === null ? NaN : Number(num)
    if (!Number.isFinite(n) || !Number.isInteger(n) || (rule === 'positive_integer' && n < 0)) {
      return MESSAGES[rule]
    }
    return ''
  }
  const pattern = PATTERNS[rule]
  if (!pattern) return ''
  return pattern.test(text) ? '' : (MESSAGES[rule] || '格式不正确')
}

export const ruleLabelOf = (rule) =>
  VALIDATION_RULES.find(r => r.value === rule)?.label || ''
