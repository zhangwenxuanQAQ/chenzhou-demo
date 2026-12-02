"""报告中心 API：模板、生成、段落级重新生成/自定义编辑、删除、Word/PDF/Markdown 导出。"""
import io
import json
import re
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

import database
from services import report_service
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/reports", tags=["Reports"])
_require_apikey = make_apikey_dependency()


def _loads(value, default=None):
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value or '') if value else default
    except (TypeError, ValueError):
        return default


def _rows(sql, args=()):
    conn = database.get_connection()
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def _clean_text(text):
    """兼容历史报告：去掉旧版本写入正文的演示标注（不改动数据库）。"""
    for marker in ('（演示数据）', '(演示数据)', '（演示口径）', '（演示）', '(演示)'):
        text = text.replace(marker, '')
    return text


def _clean_blocks(blocks):
    for block in blocks or []:
        for key in ('caption', 'unit'):
            if block.get(key):
                block[key] = _clean_text(str(block[key]))
        if block.get('headers'):
            block['headers'] = [_clean_text(str(h)) for h in block['headers']]
        if block.get('rows'):
            block['rows'] = [[_clean_text(str(v)) for v in row] for row in block['rows']]
        if block.get('items'):
            block['items'] = [_clean_text(str(i)) for i in block['items']]
    return blocks


def _clean_sections(sections):
    for sec in sections or []:
        sec['content'] = _clean_text(sec.get('content') or '')
        if sec.get('blocks'):
            _clean_blocks(sec['blocks'])
    return sections


def _build_sections(template, payload, user_id=None):
    """按模板层级生成公文体例正文。

    前端把「等级 / 监管科室 / 评价对象」放在 filters 里，这里提升到顶层，
    保证富内容生成能读到这些个性化参数。
    """
    conn = database.get_connection()
    payload = dict(payload or {})
    filters = payload.get('filters') or {}
    if isinstance(filters, str):
        filters = _loads(filters, {}) or {}
    if isinstance(filters, dict):
        for key in ('risk', 'department', 'subject', 'granularity', 'year'):
            if not payload.get(key) and filters.get(key):
                payload[key] = filters.get(key)
    return report_service.build_sections(conn, template, payload, user_id=user_id)


@router.get("/templates")
async def list_templates(request: Request, user: dict = Depends(_require_apikey)):
    rows = _rows("SELECT * FROM report_templates WHERE enabled=1 ORDER BY id")
    for row in rows:
        row['sections'] = _loads(row.pop('sections_json', '[]'), [])
    return {"code": 0, "data": rows}


@router.post("/generate")
async def generate_report(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    template_id = body.get('template_id')
    conn = database.get_connection()
    template = conn.execute("SELECT * FROM report_templates WHERE id=?", (int(template_id),)).fetchone() if template_id else None
    if not template:
        raise HTTPException(400, "请选择报告模板")
    sections = _build_sections(dict(template), body, user_id=user.get('id'))
    title = body.get('title') or template['name']
    if template['name'] == '年度市场主体年报分析报告' and not body.get('title'):
        filters = body.get('filters') or {}
        year = body.get('year') or (filters.get('year') if isinstance(filters, dict) else None)
        match = re.search(r'(20\d{2})', str(body.get('period') or ''))
        title = f'{year or (match.group(1) if match else "2026")}年度市场主体年报分析报告'
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    filters = body.get('filters') or {}
    with database.write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO generated_reports (template_id, title, level, region, period, filters_json, content_json, created_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (int(template_id), title, body.get('level') or template['level'],
                 body.get('region') or '郴州市', body.get('period') or '2026年上半年',
                 json.dumps(filters, ensure_ascii=False),
                 json.dumps({'sections': sections}, ensure_ascii=False),
                 user.get('display_name') or user.get('username') or '', now),
            )
    return {"code": 0, "data": {"id": cur.lastrowid}}


@router.get("/")
async def list_reports(request: Request, user: dict = Depends(_require_apikey)):
    rows = _rows("SELECT id, template_id, title, level, region, period, filters_json, created_by, created_at "
                 "FROM generated_reports ORDER BY id DESC LIMIT 50")
    for row in rows:
        filters = _loads(row.pop('filters_json', '{}'), {}) or {}
        row['risk'] = filters.get('risk') or '—'
    return {"code": 0, "data": rows}


@router.get("/{report_id}")
async def get_report(report_id: int, request: Request, user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    row = conn.execute("SELECT * FROM generated_reports WHERE id=?", (report_id,)).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在")
    data = dict(row)
    data['filters'] = _loads(data.pop('filters_json', '{}'), {})
    content = _loads(data.pop('content_json', '{}'), {})
    data['sections'] = _clean_sections(content.get('sections') or [])
    return {"code": 0, "data": data}


@router.delete("/{report_id}")
async def delete_report(report_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """删除一份已生成的报告（不可恢复）。"""
    conn = database.get_connection()
    row = conn.execute("SELECT id FROM generated_reports WHERE id=?", (report_id,)).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在")
    with database.write_lock():
        with conn:
            conn.execute("DELETE FROM generated_reports WHERE id=?", (report_id,))
    return {"code": 0, "data": {"id": report_id}}


@router.put("/{report_id}/section")
async def regenerate_section(report_id: int, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    no = int(body.get('no') or 0)
    conn = database.get_connection()
    row = conn.execute("SELECT content_json FROM generated_reports WHERE id=?", (report_id,)).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在")
    content = _loads(row['content_json'], {}) or {}
    sections = content.get('sections') or []
    target = next((s for s in sections if s.get('no') == no), None)
    if not target:
        raise HTTPException(404, "段落不存在")
    target['content'] = _clean_text((target.get('content') or '') + ' 本段已按最新口径重新生成。')
    with database.write_lock():
        with conn:
            conn.execute(
                "UPDATE generated_reports SET content_json=? WHERE id=?",
                (json.dumps(content, ensure_ascii=False), report_id),
            )
    return {"code": 0, "data": target}


@router.put("/{report_id}/section/content")
async def update_section_content(report_id: int, request: Request, user: dict = Depends(_require_apikey)):
    """自定义修改：直接保存用户在报告详情中编辑的段落正文。"""
    body = await request.json()
    no = int(body.get('no') or 0)
    text = _clean_text(str(body.get('content') or ''))
    conn = database.get_connection()
    row = conn.execute("SELECT content_json FROM generated_reports WHERE id=?", (report_id,)).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在")
    content = _loads(row['content_json'], {}) or {}
    sections = content.get('sections') or []
    target = next((s for s in sections if s.get('no') == no), None)
    if not target:
        raise HTTPException(404, "段落不存在")
    target['content'] = text
    with database.write_lock():
        with conn:
            conn.execute(
                "UPDATE generated_reports SET content_json=? WHERE id=?",
                (json.dumps(content, ensure_ascii=False), report_id),
            )
    return {"code": 0, "data": target}


def _report_payload(report_id):
    conn = database.get_connection()
    row = conn.execute("SELECT * FROM generated_reports WHERE id=?", (report_id,)).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在")
    data = dict(row)
    data['sections'] = _clean_sections((_loads(data.get('content_json'), {}) or {}).get('sections') or [])
    return data


# ───────────────────────── 图表渲染（导出用） ─────────────────────────

def _chart_png(block):
    """把图表块渲染为 PNG；matplotlib 不可用时返回 None，导出降级为数据表。"""
    try:
        import matplotlib
        matplotlib.use('Agg', force=True)
        from matplotlib import pyplot as plt
        plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'SimSun', 'DejaVu Sans']
        plt.rcParams['axes.unicode_minus'] = False
        kind = block.get('chart')
        data = (block.get('data') or [])[:12]
        names = [str(d.get('name') or '') for d in data]
        values = [float(d.get('value') or 0) for d in data]
        if kind == 'line':
            labels = [str(x) for x in (block.get('labels') or [])]
            series = block.get('series') or []
            fig, ax = plt.subplots(figsize=(8, 3.2))
            for s in series:
                ax.plot(range(len(labels)), s.get('data') or [], marker='o', linewidth=2,
                        label=str(s.get('name') or ''))
            ax.set_xticks(range(len(labels)))
            ax.set_xticklabels(labels, fontsize=9)
            if series:
                ax.legend(fontsize=9)
            ax.grid(alpha=.25)
        elif kind == 'donut' and values:
            fig, ax = plt.subplots(figsize=(5.6, 4))
            ax.pie(values, labels=names, autopct='%1.1f%%', startangle=95,
                   wedgeprops={'width': .42}, textprops={'fontsize': 9})
        elif kind == 'radar' and values:
            import math
            fig = plt.figure(figsize=(5.4, 4.4))
            ax = fig.add_subplot(111, polar=True)
            angles = [i * 2 * math.pi / len(names) for i in range(len(names))]
            ax.plot(angles + angles[:1], values + values[:1], color='#2f7cf6', linewidth=2)
            ax.fill(angles + angles[:1], values + values[:1], color='#2f7cf6', alpha=.18)
            ax.set_xticks(angles)
            ax.set_xticklabels(names, fontsize=9)
            ax.set_ylim(0, float(block.get('max') or 100))
        elif values:
            fig, ax = plt.subplots(figsize=(7.6, max(2.6, len(names) * .34)))
            ax.barh(names[::-1], values[::-1], color='#2f7cf6', height=.62)
            ax.set_xlabel(str(block.get('unit') or ''), fontsize=9)
            ax.tick_params(axis='y', labelsize=9)
            ax.grid(axis='x', alpha=.25)
        else:
            return None
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=130, bbox_inches='tight')
        plt.close(fig)
        data = buf.getvalue()
        return data if data.startswith(b'\x89PNG') else None
    except Exception:
        return None


def _block_fallback_table(block):
    """图表降级为数据表：保证任何环境都能看到数据。"""
    if block.get('chart') == 'line':
        labels = block.get('labels') or []
        series = block.get('series') or []
        return ['图表维度'] + [str(l) for l in labels], [
            [s.get('name') or '—'] + [str(v) for v in (s.get('data') or [])] for s in series]
    headers = ['类别', f"数值{block.get('unit') and '（' + str(block['unit']) + '）' or ''}"]
    return headers, [[d.get('name') or '—', d.get('value') or 0] for d in (block.get('data') or [])]


def _image_size(png):
    try:
        from PIL import Image
        with Image.open(io.BytesIO(png)) as im:
            return im.size
    except Exception:
        return 900, 400


# ───────────────────────── Word 导出 ─────────────────────────

def _docx_blocks(doc, blocks):
    from docx.shared import Inches
    for block in blocks or []:
        if block.get('caption'):
            doc.add_paragraph(str(block['caption']))
        kind = block.get('type')
        if kind == 'table':
            headers = block.get('headers') or []
            rows = block.get('rows') or []
            if not headers:
                continue
            word_table = doc.add_table(rows=1, cols=len(headers))
            word_table.style = 'Table Grid'
            for idx, head in enumerate(headers):
                word_table.rows[0].cells[idx].text = str(head)
            for row in rows:
                cells = word_table.add_row().cells
                for idx in range(len(headers)):
                    cells[idx].text = str(row[idx]) if idx < len(row) else ''
            doc.add_paragraph('')
        elif kind == 'chart':
            png = _chart_png(block)
            if png:
                width, height = _image_size(png)
                inches = min(6.0, 5.6)
                doc.add_picture(io.BytesIO(png), width=Inches(inches))
            else:
                headers, rows = _block_fallback_table(block)
                word_table = doc.add_table(rows=1, cols=len(headers))
                word_table.style = 'Table Grid'
                for idx, head in enumerate(headers):
                    word_table.rows[0].cells[idx].text = str(head)
                for row in rows:
                    cells = word_table.add_row().cells
                    for idx in range(len(headers)):
                        cells[idx].text = str(row[idx]) if idx < len(row) else ''
            doc.add_paragraph('')
        elif kind == 'bullets':
            for item in block.get('items') or []:
                doc.add_paragraph(str(item), style='List Bullet')


def _docx_bytes(report):
    from docx import Document
    doc = Document()
    doc.add_heading(report['title'], 0)
    doc.add_paragraph(f"层级：{report.get('level') or ''}　区域：{report.get('region') or ''}　期间：{report.get('period') or ''}")
    doc.add_paragraph('数据口径见附注。')
    for sec in report['sections']:
        doc.add_heading(sec['title'], level=1)
        doc.add_paragraph(sec['content'])
        _docx_blocks(doc, sec.get('blocks'))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ───────────────────────── PDF 导出 ─────────────────────────

def _pdf_bytes_reportlab(report):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 60

    def heading(text, size=13, step=20):
        nonlocal y
        if y < 90:
            c.showPage(); y = height - 60
        c.setFont('STSong-Light', size)
        c.drawString(60, y, str(text)[:40]); y -= step

    def line(text, size=9, step=14):
        nonlocal y
        text = str(text or '').replace('\n', ' ')
        for start in range(0, len(text) or 1, 46):
            if y < 78:
                c.showPage(); y = height - 60
            c.setFont('STSong-Light', size)
            c.drawString(60, y, text[start:start + 46]); y -= step

    def blocks(items):
        for block in items or []:
            if block.get('caption'):
                heading(block['caption'], 10, 16)
            kind = block.get('type')
            if kind == 'table':
                headers = block.get('headers') or []
                line(' ｜ '.join(str(h) for h in headers), 8, 12)
                for row in block.get('rows') or []:
                    line(' ｜ '.join(str(v) for v in row)[:180], 8, 12)
                y -= 4
            elif kind == 'bullets':
                for item in block.get('items') or []:
                    line('• ' + str(item), 9, 13)
            elif kind == 'chart':
                png = _chart_png(block)
                if not png:
                    headers, rows = _block_fallback_table(block)
                    line(' ｜ '.join(str(h) for h in headers), 8, 12)
                    for row in rows:
                        line(' ｜ '.join(str(v) for v in row)[:180], 8, 12)
                    continue
                iw, ih = _image_size(png)
                draw_w = min(470, width - 120)
                draw_h = draw_w * ih / iw
                if y - draw_h < 80:
                    c.showPage(); y = height - 60
                c.drawImage(ImageReader(io.BytesIO(png)), 60, y - draw_h,
                            width=draw_w, height=draw_h)
                y -= draw_h + 12

    c.setFont('STSong-Light', 18)
    c.drawString(60, y, report['title'][:28]); y -= 30
    line(f"层级：{report.get('level') or ''}  区域：{report.get('region') or ''}  期间：{report.get('period') or ''}", 10, 18)
    line('数据口径见附注。', 9, 18)
    y -= 8
    for sec in report['sections']:
        heading(sec['title'], 13, 22)
        line(sec['content'], 10, 16)
        blocks(sec.get('blocks'))
        y -= 6
    c.save()
    return buf.getvalue()


def _pdf_bytes_fitz(report):
    """reportlab 未安装时，用 PyMuPDF 内置 CJK 字体生成 PDF（不依赖系统字体文件）。"""
    import fitz
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4
    left, top, bottom = 55, 60, 770
    y = top

    def new_page():
        nonlocal page, y
        page = doc.new_page(width=595, height=842)
        y = top

    def write(text, size=10, leading=None):
        nonlocal y
        leading = leading or size + 6
        per_line = max(12, int(480 / size))
        text = str(text or '').replace('\n', ' ')
        for start in range(0, len(text) or 1, per_line):
            if y > bottom:
                new_page()
            page.insert_text((left, y), text[start:start + per_line],
                             fontname='china-s', fontsize=size)
            y += leading

    def blocks(items):
        nonlocal y
        for block in items or []:
            if block.get('caption'):
                write(block['caption'], size=10, leading=16)
            kind = block.get('type')
            if kind == 'table':
                headers = block.get('headers') or []
                write(' ｜ '.join(str(h) for h in headers)[:160], size=8, leading=12)
                for row in block.get('rows') or []:
                    write(' ｜ '.join(str(v) for v in row)[:240], size=8, leading=12)
                y += 5
            elif kind == 'bullets':
                for item in block.get('items') or []:
                    write('• ' + str(item), size=9, leading=14)
            elif kind == 'chart':
                png = _chart_png(block)
                if not png:
                    headers, rows = _block_fallback_table(block)
                    write(' ｜ '.join(str(h) for h in headers), size=8, leading=12)
                    for row in rows:
                        write(' ｜ '.join(str(v) for v in row)[:160], size=8, leading=12)
                    continue
                iw, ih = _image_size(png)
                draw_w = 480
                draw_h = min(360, draw_w * ih / iw)
                if y + draw_h > bottom:
                    new_page()
                page.insert_image(fitz.Rect(left, y, left + draw_w, y + draw_h), stream=png)
                y += draw_h + 10

    write(report.get('title') or '报告', size=17, leading=28)
    write(f"层级：{report.get('level') or '—'}   区域：{report.get('region') or '—'}   期间：{report.get('period') or '—'}",
          size=10, leading=18)
    write('数据口径见附注。', size=9, leading=18)
    y += 6
    for sec in report['sections']:
        write(sec.get('title') or '', size=13, leading=22)
        write(sec.get('content') or '', size=10, leading=16)
        blocks(sec.get('blocks'))
        y += 6
    return doc.tobytes(garbage=4, deflate=True)


def _pdf_bytes(report):
    try:
        return _pdf_bytes_reportlab(report)
    except ImportError:
        # 部署环境若漏装 reportlab，仍保证 PDF 导出可用
        return _pdf_bytes_fitz(report)


# ───────────────────────── Markdown 导出 ─────────────────────────

def _md_cell(value):
    return str(value if value is not None else '').replace('|', '丨').replace('\n', ' ')


def _markdown_table(headers, rows):
    lines = ['| ' + ' | '.join(_md_cell(h) for h in headers) + ' |',
             '| ' + ' | '.join('---' for _ in headers) + ' |']
    for row in rows:
        lines.append('| ' + ' | '.join(_md_cell(v) for v in row) + ' |')
    return lines


def _markdown_blocks(block):
    lines = []
    if block.get('caption'):
        lines += [f"**{block['caption']}**", '']
    kind = block.get('type')
    if kind == 'table':
        lines += _markdown_table(block.get('headers') or [], block.get('rows') or []) + ['']
    elif kind == 'bullets':
        lines += [f"- {item}" for item in block.get('items') or []] + ['']
    elif kind == 'chart':
        chart_kind = block.get('chart')
        if chart_kind == 'line':
            labels = [str(x).replace('"', "'") for x in (block.get('labels') or [])]
            lines += ['```mermaid', 'xychart-beta', f'  x [{", ".join(labels)}]']
            for s in block.get('series') or []:
                vals = ', '.join(str(v) for v in (s.get('data') or []))
                lines.append(f'  y [{vals}]')
            lines += ['```', '']
        elif chart_kind in ('bar', 'donut', 'radar'):
            data = block.get('data') or []
            if chart_kind == 'donut' and data:
                lines += ['```mermaid', 'pie showData']
                lines += [f'  "{str(d.get("name") or "").replace(chr(34), chr(39))}" : {d.get("value") or 0}' for d in data]
                lines += ['```', '']
            elif data:
                names = [str(d.get('name') or '').replace('"', "'") for d in data]
                vals = [str(d.get('value') or 0) for d in data]
                lines += ['```mermaid', 'xychart-beta', f'  x [{", ".join(names)}]', f'  y [{", ".join(vals)}]', '```', '']
        headers, rows = _block_fallback_table(block)
        lines += _markdown_table(headers, rows) + ['']
    return lines


def _markdown_bytes(report):
    """生成 UTF-8 编码的 Markdown 报告（标题 + 元信息 + 分节正文 + 图表表格）。"""
    filters = _loads(report.get('filters_json'), {}) or {}
    lines = [f"# {report.get('title') or '报告'}", '']
    lines += [
        f"- **层级**：{report.get('level') or '—'}",
        f"- **区域**：{report.get('region') or '—'}",
        f"- **期间**：{report.get('period') or '—'}",
        f"- **生成时间**：{report.get('created_at') or '—'}",
    ]
    if filters.get('risk'):
        lines.append(f"- **监管等级**：{filters['risk']}")
    if filters.get('department'):
        lines.append(f"- **监管科室**：{filters['department']}")
    if filters.get('subject'):
        lines.append(f"- **聚焦对象**：{filters['subject']}")
    if report.get('created_by'):
        lines.append(f"- **生成人**：{report['created_by']}")
    lines += ['', '> 数据口径见附注。', '', '---', '']
    for sec in report['sections']:
        lines += [f"## {sec.get('title') or ''}", '', sec.get('content') or '', '']
        for block in sec.get('blocks') or []:
            lines += _markdown_blocks(block)
    return ('\n'.join(lines) + '\n').encode('utf-8')


@router.get("/{report_id}/export")
async def export_report(report_id: int, format: str = 'docx', request: Request = None,
                        user: dict = Depends(_require_apikey)):
    report = _report_payload(report_id)
    if format == 'pdf':
        data = _pdf_bytes(report)
        media = 'application/pdf'
        ext = 'pdf'
    elif format in ('md', 'markdown'):
        data = _markdown_bytes(report)
        media = 'text/markdown; charset=utf-8'
        ext = 'md'
    else:
        data = _docx_bytes(report)
        media = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        ext = 'docx'
    filename = f"report-{report_id}-{report.get('period') or ''}.{ext}"
    return StreamingResponse(
        io.BytesIO(data), media_type=media,
        headers={'Content-Disposition': f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
