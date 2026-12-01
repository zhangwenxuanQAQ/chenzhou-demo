"""已公示年报的查看数据与 PDF 导出。

- build_detail(): 按年报绑定的模板版本字段 + 填报记录组装分组展示数据
- render_pdf(): 用 PyMuPDF 生成带中文字体的 A4 PDF（无需额外安装系统字体）
"""
import json
from datetime import datetime

import pymupdf

from services import form_service

_STATUS_LABELS = {
    'draft': '未填写', 'filling': '填报中', 'pending': '待公示',
    'submitted': '已提交', 'published': '已公示',
}


def _display_value(value, options=None):
    """把存值转成适合展示的文本；下拉项兼容「1 是」这类带编码前缀的写法。"""
    if value is None:
        return ''
    if isinstance(value, bool):
        return '是' if value else '否'
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    text = str(value).strip()
    if not text:
        return ''
    for opt in options or []:
        if isinstance(opt, dict):
            label = str(opt.get('label') or '')
            oval = str(opt.get('value') or '')
            if oval == text:
                return label or oval
        else:
            s = str(opt).strip()
            if s == text:
                return s
            # "1 是" / "1-是" / "1：是" 形式
            if s.startswith(text + ' ') or s.startswith(text + '-') or s.startswith(text + '：'):
                return s[len(text):].lstrip(' -：')
    return text


def _flat_user(user):
    """把 custom_fields 展开到顶层，模拟填报页 context 中的 user 结构。"""
    u = dict(user or {})
    cf = u.get('custom_fields')
    if isinstance(cf, str):
        try:
            cf = json.loads(cf or '{}')
        except Exception:
            cf = {}
    if isinstance(cf, dict):
        for k, v in cf.items():
            u.setdefault(k, v)
    return u


def _trigger_current(trigger, user, data):
    """联动规则触发值：USER.* 取登录用户，其余取当前填报数据。"""
    u = _flat_user(user)
    text = str(trigger or '')
    if text == 'USER.companyTypeKey':
        return str(u.get('companyTypeKey') or u.get('company_type') or 'private_company')
    if text.startswith('USER.'):
        v = u.get(text[5:], '')
        return '' if v is None else str(v)
    v = data.get(text, '')
    return '' if v is None else str(v)


def _visible_steps(steps, linkage, user, data):
    """与填报页 visibleGroups 同口径：按模板联动规则过滤步骤。

    返回 (可见步骤, 参与分组判定的规则)。trigger_value 为空表示「无适用主体」，
    该步骤对当前主体不展示；多条规则同时命中时按「且」处理。
    """
    rules = [r for r in (linkage or [])
             if r.get('trigger_field') and r.get('trigger_field') != 'USER.extraFlags'
             and r.get('target_field')]
    visible = []
    for step in steps:
        code = step.get('code')
        ok = True
        for r in [x for x in rules if x.get('target_field') == code]:
            allowed = [s.strip() for s in str(r.get('trigger_value') or '').split(',') if s.strip()]
            current = _trigger_current(r.get('trigger_field'), user, data)
            if not any(current == a or a in current for a in allowed):
                ok = False
                break
        if ok:
            visible.append(step)
    return visible, rules


def _filled(value):
    return value is not None and str(value).strip() != ''


def build_detail(report_row, record_row, user=None):
    """返回 {report, groups, data, stats}，供查看弹窗与 PDF 共用。

    按信息项「是否公示」过滤：不公示项、以及「自行选择」但用户在填报页关闭
    公示的项，不进入 groups / stats / data。查看弹窗与 PDF 都消费本结果，
    因此两处展示天然一致，且接口不会把不公示的原文值下发到前端。
    """
    report = dict(report_row) if report_row else {}
    data = {}
    if record_row:
        try:
            loaded = json.loads((record_row['data_json'] if isinstance(record_row, dict)
                                 else record_row['data_json']) or '{}')
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}

    version = form_service.get_version_by_template(report.get('template_id')) or {}
    fields = version.get('fields') or []
    steps = [f for f in fields
             if (f.get('field_type') or f.get('type')) == 'step']
    flat = [f for f in fields
            if (f.get('field_type') or f.get('type')) != 'step' and f.get('code')]

    # 信息项级公示过滤：hidden_codes 里的信息项不出现在完整年报与下载文件中，
    # 但仍计入所在步骤的项数统计，保证与填报页展示口径一致。
    # 步骤级不公示在下面单独处理：整步连同子项一并移除。
    hidden_codes = {f.get('code') for f in flat
                    if not form_service.is_public_item(f, data)}

    def item_of(f):
        code = f.get('code')
        raw = data.get(code, '')
        return {
            'code': code,
            'name': f.get('name') or code,
            'field_type': f.get('field_type') or f.get('type') or 'text',
            'required': bool(f.get('required')),
            'display': _display_value(raw, f.get('options')),
            'filled': _filled(raw),
            'source': data.get(f'{code}__source') or '',
            'publicity': form_service.normalize_publicity(f.get('publicity')),
        }

    def child_of(step):
        return [f for f in flat
                if f.get('parent_id') == step.get('id')
                or f.get('parent') == step.get('code')]

    # 与填报页一致：先按登录主体 / 表单字段的联动规则过滤步骤，
    # 再按「当前可见步骤」重新连续编号，避免出现 1、5、9 这类跳跃。
    visible_steps, rules = _visible_steps(steps, version.get('linkage') or [], user, data)

    # 步骤级不公示：整步及其全部信息项都不进入完整年报 / PDF。
    # 填报页仍展示该步骤（这类信息往往仍需录入，只是不对外公示），
    # 因此这里只在展示视图中剔除，并同步从下发的 data 中移除。
    hidden_step_codes = {s.get('code') for s in visible_steps
                         if not form_service.is_public_item(s, data)}
    if hidden_step_codes:
        visible_steps = [s for s in visible_steps if s.get('code') not in hidden_step_codes]
        for s in steps:
            if s.get('code') in hidden_step_codes:
                hidden_codes.update(f.get('code') for f in child_of(s))

    groups = []
    used = set()
    for idx, step in enumerate(visible_steps, 1):
        children = child_of(step)
        code = step.get('code')
        # 填报页 candidateGroups：无字段且未被联动规则命中的空壳步骤不展示
        if not children and not any(r.get('target_field') == code for r in rules):
            continue
        used.update(f.get('code') for f in children)
        groups.append({
            'code': code or f'GROUP_{idx}',
            'name': step.get('name') or f'第{idx}组',
            'index': len(groups) + 1,
            'fields': [item_of(f) for f in children if f.get('code') not in hidden_codes],
            'total': len(children),  # 该步骤在填报页的信息项数（含不公示项）
            'filled': sum(1 for f in children if _filled(data.get(f.get('code')))),
        })

    # 填报页仅在模板完全没有分组时才用「其他信息项」兜底
    orphans = [f for f in flat if f.get('code') not in used]
    if orphans and not groups:
        groups.append({'code': 'OTHER', 'name': '其他信息项',
                       'index': 1, 'total': len(orphans),
                       'filled': sum(1 for f in orphans if _filled(data.get(f.get('code')))),
                       'fields': [item_of(f) for f in orphans
                                  if f.get('code') not in hidden_codes]})
        used.update(f.get('code') for f in orphans)

    # 统计口径：展示视图中实际存在的步骤下的全部信息项（含字段级不公示项）
    stats = {
        'total': len(used),
        'filled': sum(1 for code in used if _filled(data.get(code))),
        'hidden': len(hidden_codes.intersection(used)),
        'hidden_steps': len(hidden_step_codes),
    }
    report['status_label'] = _STATUS_LABELS.get(report.get('status'), report.get('status') or '')
    # annual_reports 表本身不含填报单位，取填报数据中的企业名称用于 PDF 抬头；
    # 若该字段本身被设为不公示，则不从报送内容里取。
    entname = '' if 'ENTNAME' in hidden_codes else (data.get('ENTNAME') or data.get('ENTNAMECN') or '')
    report['ENTNAME'] = entname or report.get('ENTNAME') or ''
    # 返回给前端的 data 剔除不公示项及其来源/开关辅助键
    hidden_aux = {f'{c}__source' for c in hidden_codes} | {f'{c}__public' for c in hidden_codes}
    visible_data = {k: v for k, v in data.items()
                    if k not in hidden_codes and k not in hidden_aux}
    return {
        'report': report,
        'groups': groups,
        'data': visible_data,
        'stats': stats,
        'version': version.get('version') or report.get('template_version') or '',
    }


# ── PDF ─────────────────────────────────────────────────────────────────────
_FONT = 'china-s'       # PyMuPDF 内置简体中文（含中文标点）
_FONT_SIZE = 8.6
_PAGE_W, _PAGE_H = 595, 842
_MARGIN = 44
_BOTTOM = 792


def _wrap(text, width, fontsize=_FONT_SIZE):
    """按渲染宽度拆行，兼容中英文混排。"""
    text = str(text or '').strip()
    if not text:
        return []
    lines, cur = [], ''
    for ch in text:
        trial = cur + ch
        if cur and pymupdf.get_text_length(trial, fontname=_FONT, fontsize=fontsize) > width:
            lines.append(cur)
            cur = ch
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines or ['']


def render_pdf(detail):
    """把 build_detail() 的结果渲染成 PDF bytes。"""
    doc = pymupdf.open()
    page = doc.new_page(width=_PAGE_W, height=_PAGE_H)
    y = _MARGIN + 18

    def new_page():
        nonlocal page, y
        page = doc.new_page(width=_PAGE_W, height=_PAGE_H)
        y = _MARGIN + 8
        page.insert_text((_MARGIN, y), '年度报告（续）', fontname=_FONT, fontsize=10,
                         color=(0.36, 0.26, 0.08))
        y += 18

    def need(space):
        nonlocal page, y
        if y + space > _BOTTOM:
            new_page()

    report = detail.get('report') or {}
    title = report.get('name') or '年度报告'
    page.insert_text((_PAGE_W / 2 - pymupdf.get_text_length(title, fontname=_FONT, fontsize=17) / 2, y),
                     title, fontname=_FONT, fontsize=17, color=(0.36, 0.26, 0.08))
    y += 22
    sub = f"{report.get('year') or ''} 年度 · {report.get('status_label') or ''}"
    page.insert_text((_PAGE_W / 2 - pymupdf.get_text_length(sub, fontname=_FONT, fontsize=10) / 2, y),
                     sub, fontname=_FONT, fontsize=10, color=(0.55, 0.45, 0.25))
    y += 24

    meta = [
        ('填报单位', report.get('ENTNAME') or report.get('name') or ''),
        ('表单模版', report.get('template_name') or ''),
        ('模板版本', detail.get('version') or report.get('template_version') or ''),
        ('填报进度', f"{report.get('progress') or 0}%"),
        ('生成时间', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
    ]
    for label, value in meta:
        need(16)
        page.insert_text((_MARGIN, y), f'{label}：', fontname=_FONT, fontsize=_FONT_SIZE,
                         color=(0.42, 0.34, 0.18))
        page.insert_text((_MARGIN + 52, y), str(value or '—'), fontname=_FONT,
                         fontsize=_FONT_SIZE, color=(0.16, 0.14, 0.10))
        y += 15
    y += 10

    for gi, group in enumerate(detail.get('groups') or []):
        items = [f for f in group.get('fields') or [] if f.get('filled')]
        if not items:
            continue
        total = group.get('total') or len(group.get('fields') or [])
        filled = group.get('filled')
        if filled is None:
            filled = len(items)
        # 步骤编号与填报页 / 查看弹窗保持一致（按可见步骤连续编号）
        heading = (f"{group.get('index') or gi + 1}、{group.get('name') or ''}"
                   f"（已填 {filled}/{total} 项）")
        need(34)
        page.draw_rect(pymupdf.Rect(_MARGIN - 6, y - 12, _PAGE_W - _MARGIN + 6, y + 4),
                       color=None, fill=(0.965, 0.938, 0.862))
        page.insert_text((_MARGIN, y), heading, fontname=_FONT, fontsize=10.5,
                         color=(0.40, 0.29, 0.07))
        y += 12

        for i, item in enumerate(items):
            name_lines = _wrap(item.get('name') or '', 150)
            value_lines = _wrap(item.get('display') or '—', 300)
            source = item.get('source') or ''
            if source:
                value_lines += _wrap(f'来源：{source}', 300, 7.4)
            row_h = max(17, max(len(name_lines), len(value_lines)) * 12 + 6)
            if y + row_h > _BOTTOM:
                new_page()
                page.insert_text((_MARGIN, y), f"{group.get('name') or ''}（续）",
                                 fontname=_FONT, fontsize=9.5, color=(0.40, 0.29, 0.07))
                y += 16
            if i % 2 == 0:
                page.draw_rect(pymupdf.Rect(_MARGIN - 6, y - 11, _PAGE_W - _MARGIN + 6, y + row_h - 10),
                               color=None, fill=(0.985, 0.978, 0.958))
            page.insert_text((_MARGIN, y), name_lines[0], fontname=_FONT,
                             fontsize=_FONT_SIZE, color=(0.28, 0.24, 0.16))
            for k, line in enumerate(name_lines[1:]):
                page.insert_text((_MARGIN, y + 12 * (k + 1)), line, fontname=_FONT,
                                 fontsize=_FONT_SIZE, color=(0.28, 0.24, 0.16))
            for k, line in enumerate(value_lines):
                page.insert_text((_MARGIN + 160, y + 12 * k), line, fontname=_FONT,
                                 fontsize=_FONT_SIZE, color=(0.12, 0.11, 0.09))
            y += row_h
        y += 12

    stats = detail.get('stats') or {}
    need(20)
    tail = f"共 {stats.get('total', 0)} 项信息项，其中已填写 {stats.get('filled', 0)} 项"
    if stats.get('hidden'):
        tail += f"（其中 {stats['hidden']} 项按公示设置未列入本文件）"
    page.insert_text((_MARGIN, y), tail, fontname=_FONT,
                     fontsize=8.5, color=(0.45, 0.38, 0.24))

    # 页脚页码
    for i, p in enumerate(doc):
        p.insert_text((_PAGE_W - 92, _PAGE_H - 26), f'第 {i + 1} 页 / 共 {len(doc)} 页',
                      fontname=_FONT, fontsize=8, color=(0.52, 0.46, 0.32))
    return doc.tobytes()
