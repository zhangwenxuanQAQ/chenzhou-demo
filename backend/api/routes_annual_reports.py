"""
API routes - 对外演示门户的年度报告列表。

- GET    /api/annual-reports          当前登录用户创建的年度报告列表
- POST   /api/annual-reports          创建年度报告（表单模版 + 年度唯一）
- PUT    /api/annual-reports/{id}     更新进度 / 状态
- DELETE /api/annual-reports/{id}     删除报告（仅本人）
"""
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

import database
from services import form_service
from services.auth import make_apikey_dependency

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/annual-reports", tags=["AnnualReports"])

_require_user = make_apikey_dependency()


def _now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _row_to_dict(row):
    d = dict(row)
    d.setdefault('created_by', '')
    return d


@router.get("")
@router.get("/")
async def list_reports(request: Request, user: dict = Depends(_require_user)):
    """仅返回当前登录用户创建的年度报告。"""
    conn = database.get_connection()
    rows = conn.execute(
        "SELECT ar.*, ft.name AS template_name_current, ft.current_version "
        "FROM annual_reports ar "
        "LEFT JOIN form_templates ft ON ft.id = ar.template_id "
        "WHERE ar.user_id = ? ORDER BY ar.updated_at DESC, ar.id DESC",
        (user['id'],),
    ).fetchall()
    # 兼容历史报告：首次访问时补建智能填报记录
    for r in rows:
        if not r['record_id']:
            record = form_service.get_filling_record(user['id'], r['template_id'])
            if record and record.get('id'):
                with database.write_lock():
                    with conn:
                        conn.execute("UPDATE annual_reports SET record_id=? WHERE id=?",
                                     (record['id'], r['id']))
                r = conn.execute(
                    "SELECT ar.*, ft.name AS template_name_current, ft.current_version "
                    "FROM annual_reports ar LEFT JOIN form_templates ft ON ft.id = ar.template_id "
                    "WHERE ar.id=?", (r['id'],)).fetchone()
    return {"code": 0, "data": [_row_to_dict(r) for r in rows]}


@router.post("")
@router.post("/")
async def create_report(request: Request, user: dict = Depends(_require_user)):
    """创建年度报告：同一用户、同一表单模版、同一年度只能创建一次。"""
    body = await request.json()
    template_id = body.get('template_id')
    year = body.get('year')
    try:
        template_id = int(template_id)
        year = int(year)
    except (TypeError, ValueError):
        raise HTTPException(400, "请选择有效的表单模版和年报年度")

    conn = database.get_connection()
    tpl = conn.execute(
        "SELECT id, name, current_version FROM form_templates WHERE id = ?", (template_id,)
    ).fetchone()
    if not tpl:
        raise HTTPException(404, "所选表单模版不存在")

    dup = conn.execute(
        "SELECT id FROM annual_reports WHERE user_id=? AND template_id=? AND year=?",
        (user['id'], template_id, year),
    ).fetchone()
    if dup:
        return JSONResponse(
            {"code": 409, "message": f"该表单模版的 {year} 年度报告已创建，请勿重复创建"},
            status_code=409,
        )

    now = _now()
    name = f"{tpl['name']}（{year}年度）"
    created_by = user.get('display_name') or user.get('username') or ''
    # 每个报告绑定一份智能填报记录，供右侧报告助手流式对话与实时保存使用
    record = form_service.get_filling_record(user['id'], template_id)
    record_id = record.get('id') if record else None
    with database.write_lock():
        with conn:
            try:
                cur = conn.execute(
                    "INSERT INTO annual_reports "
                    "(user_id, username, template_id, template_name, template_version, "
                    " year, name, status, progress, created_by, record_id, created_at, updated_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (user['id'], user.get('username', ''), template_id, tpl['name'],
                     tpl['current_version'] or 'v1.0', year, name, 'draft', 0,
                     created_by, record_id, now, now),
                )
            except Exception as e:
                # 并发情况下依赖数据库唯一约束兜底
                if 'UNIQUE' in str(e).upper():
                    return JSONResponse(
                        {"code": 409, "message": "该表单模版的该年度年报已创建，请勿重复创建"},
                        status_code=409,
                    )
                raise
    row = conn.execute("SELECT * FROM annual_reports WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {"code": 0, "data": _row_to_dict(row), "message": "年度报告创建成功"}


@router.put("/{report_id}")
async def update_report(report_id: int, request: Request, user: dict = Depends(_require_user)):
    body = await request.json()
    conn = database.get_connection()
    row = conn.execute(
        "SELECT * FROM annual_reports WHERE id=? AND user_id=?", (report_id, user['id'])
    ).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在或无权限")

    status = body.get('status', row['status'])
    progress = body.get('progress', row['progress'])
    try:
        progress = int(progress)
    except (TypeError, ValueError):
        progress = row['progress']
    with database.write_lock():
        with conn:
            conn.execute(
                "UPDATE annual_reports SET status=?, progress=?, updated_at=? WHERE id=?",
                (status, progress, _now(), report_id),
            )
    row = conn.execute("SELECT * FROM annual_reports WHERE id = ?", (report_id,)).fetchone()
    return {"code": 0, "data": _row_to_dict(row)}


@router.delete("/{report_id}")
async def delete_report(report_id: int, request: Request, user: dict = Depends(_require_user)):
    conn = database.get_connection()
    row = conn.execute(
        "SELECT id FROM annual_reports WHERE id=? AND user_id=?", (report_id, user['id'])
    ).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在或无权限")
    with database.write_lock():
        with conn:
            conn.execute("DELETE FROM annual_reports WHERE id=?", (report_id,))
    return {"code": 0, "message": "报告已删除"}
