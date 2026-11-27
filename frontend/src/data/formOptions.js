/**
 * 表单值域选项统一归一化
 * ------------------------------------------------------------------
 * 历史数据中部分选项写成了带编码前缀的字符串（"1 是" / "0 否" / "1 开业"），
 * 直接渲染会把编码一起显示出来。这里统一转成 { label, value }：
 *   - 对象 { label, value } → 原样（兼容 name/text/code 等别名）
 *   - 字符串 "1 是"        → { value: '1', label: '是' }
 *   - 字符串 "是"          → { value: '是', label: '是' }
 * 这样下拉/单选/多选只显示名称，存储值仍保留原编码，不破坏已有填报数据与联动规则。
 */

/** 剥离名称里误带的值域编码前缀，如 "0 从业人数是否公示" → "从业人数是否公示" */
export const cleanFieldName = (name = '') =>
  String(name ?? '').replace(/^\d+\s+(?=\S)/, '')

export function normalizeOptions(opts = []) {
  const list = Array.isArray(opts) ? opts : []
  return list.map((o) => {
    if (o && typeof o === 'object') {
      const label = String(o.label ?? o.name ?? o.text ?? o.value ?? '').trim()
      const value = String(o.value ?? o.code ?? label ?? '')
      return { label: cleanFieldName(label), value }
    }
    const s = String(o ?? '').trim()
    const m = s.match(/^(\d+)\s+(.+)$/)
    return m ? { value: m[1], label: m[2] } : { value: s, label: s }
  }).filter(o => o.label || o.value)
}

export default normalizeOptions
