"""报告中心 API：模板、生成、段落级重生成、Word/PDF 导出。"""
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


def _build_sections(template, payload, user_id=None):
    """按模板层级聚合库内真实演示数据生成公文体例正文。"""
    conn = database.get_connection()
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
    with database.write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO generated_reports (template_id, title, level, region, period, filters_json, content_json, created_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (int(template_id), title, body.get('level') or template['level'],
                 body.get('region') or '郴州市', body.get('period') or '2026年上半年',
                 json.dumps(body.get('filters') or {}, ensure_ascii=False),
                 json.dumps({'sections': sections}, ensure_ascii=False),
                 user.get('display_name') or user.get('username') or '', now),
            )
    return {"code": 0, "data": {"id": cur.lastrowid}}


@router.get("/")
async def list_reports(request: Request, user: dict = Depends(_require_apikey)):
    rows = _rows("SELECT id, template_id, title, level, region, period, created_by, created_at FROM generated_reports ORDER BY id DESC LIMIT 50")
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
    data['sections'] = content.get('sections') or []
    return {"code": 0, "data": data}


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
    target['content'] = (target.get('content') or '') + ' 本段已按最新口径重新生成（演示数据）。'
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
    data['sections'] = (_loads(data.get('content_json'), {}) or {}).get('sections') or []
    return data


def _docx_bytes(report):
    from docx import Document
    doc = Document()
    doc.add_heading(report['title'], 0)
    doc.add_paragraph(f"层级：{report.get('level') or ''}　region：{report.get('region') or ''}　期间：{report.get('period') or ''}")
    doc.add_paragraph('数据口径见附注；本报告数据均为演示数据。')
    for sec in report['sections']:
        doc.add_heading(sec['title'], level=1)
        doc.add_paragraph(sec['content'])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _pdf_bytes(report):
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
    c.drawString(60, y, '数据口径见附注；本报告数据均为演示数据。')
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


@router.get("/{report_id}/export")
async def export_report(report_id: int, format: str = 'docx', request: Request = None,
                        user: dict = Depends(_require_apikey)):
    report = _report_payload(report_id)
    if format == 'pdf':
        data = _pdf_bytes(report)
        media = 'application/pdf'
        ext = 'pdf'
    else:
        data = _docx_bytes(report)
        media = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        ext = 'docx'
    filename = f"report-{report_id}-{report.get('period') or ''}.{ext}"
    return StreamingResponse(
        io.BytesIO(data), media_type=media,
        headers={'Content-Disposition': f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
