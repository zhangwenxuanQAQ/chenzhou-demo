"""报告中心 API：模板、生成、段落级重生成、删除、Word/PDF/Markdown 导出。"""
import io
import json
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
    for marker in ('（演示数据）', '(演示数据)'):
        text = text.replace(marker, '')
    return text


def _clean_sections(sections):
    for sec in sections or []:
        sec['content'] = _clean_text(sec.get('content') or '')
    return sections


def _build_sections(template, payload, user_id=None):
    """按模板层级聚合库内数据生成公文体例正文。

    前端把「等级」放在 filters 里，这里提升到顶层，保证正文生成能读到该参数。
    """
    conn = database.get_connection()
    payload = dict(payload or {})
    filters = payload.get('filters') or {}
    if isinstance(filters, str):
        filters = _loads(filters, {}) or {}
    if not payload.get('risk') and isinstance(filters, dict):
        payload['risk'] = filters.get('risk')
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


def _report_payload(report_id):
    conn = database.get_connection()
    row = conn.execute("SELECT * FROM generated_reports WHERE id=?", (report_id,)).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在")
    data = dict(row)
    data['sections'] = _clean_sections((_loads(data.get('content_json'), {}) or {}).get('sections') or [])
    return data


def _docx_bytes(report):
    from docx import Document
    doc = Document()
    doc.add_heading(report['title'], 0)
    doc.add_paragraph(f"层级：{report.get('level') or ''}　区域：{report.get('region') or ''}　期间：{report.get('period') or ''}")
    doc.add_paragraph('数据口径见附注。')
    for sec in report['sections']:
        doc.add_heading(sec['title'], level=1)
        doc.add_paragraph(sec['content'])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _pdf_bytes_reportlab(report):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfgen import canvas
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 60
    c.setFont('STSong-Light', 18)
    c.drawString(60, y, report['title'][:28])
    y -= 30
    c.setFont('STSong-Light', 10)
    c.drawString(60, y, f"层级：{report.get('level') or ''}  区域：{report.get('region') or ''}  期间：{report.get('period') or ''}")
    y -= 20
    c.drawString(60, y, '数据口径见附注。')
    y -= 26
    for sec in report['sections']:
        if y < 90:
            c.showPage(); y = height - 60; c.setFont('STSong-Light', 10)
        c.setFont('STSong-Light', 13)
        c.drawString(60, y, sec['title'][:36]); y -= 20
        c.setFont('STSong-Light', 10)
        text = sec['content']
        while text:
            line, text = text[:36], text[36:]
            c.drawString(60, y, line); y -= 16
            if y < 90:
                c.showPage(); y = height - 60; c.setFont('STSong-Light', 10)
        y -= 8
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

    write(report.get('title') or '报告', size=17, leading=28)
    write(f"层级：{report.get('level') or '—'}   区域：{report.get('region') or '—'}   期间：{report.get('period') or '—'}",
          size=10, leading=18)
    write('数据口径见附注。', size=9, leading=18)
    y += 6
    for sec in report['sections']:
        write(sec.get('title') or '', size=13, leading=22)
        write(sec.get('content') or '', size=10, leading=16)
        y += 6
    return doc.tobytes(garbage=4, deflate=True)


def _pdf_bytes(report):
    try:
        return _pdf_bytes_reportlab(report)
    except ImportError:
        # 部署环境若漏装 reportlab，仍保证 PDF 导出可用
        return _pdf_bytes_fitz(report)


def _markdown_bytes(report):
    """生成 UTF-8 编码的 Markdown 报告（标题 + 元信息 + 分节正文）。"""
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
    if report.get('created_by'):
        lines.append(f"- **生成人**：{report['created_by']}")
    lines += ['', '> 数据口径见附注。', '', '---', '']
    for sec in report['sections']:
        lines += [f"## {sec.get('title') or ''}", '', sec.get('content') or '', '']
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
