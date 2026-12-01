"""
API routes - 对外演示门户的年度报告列表。

- GET    /api/annual-reports                     当前登录用户创建的年度报告列表
- POST   /api/annual-reports                     创建年度报告（表单模版 + 年度唯一）
- PUT    /api/annual-reports/{id}                更新进度 / 状态
- DELETE /api/annual-reports/{id}                删除报告（含智能填报流程与历史填报数据）
- GET    /api/annual-reports/{id}/history-matches  按信息项编码比对历史填报数据

数据联动约定：
  每份年度报告一一对应
    · 一条 form_records（用户历史填报数据，/api/users/me/records）
    · 一条 filling_flows（后端「智能填报」列表，/api/filling/flows）
  保存填报数据时三处同步；删除报告时一并清除。
"""
import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from urllib.parse import quote

import database
from api.routes_integration import build_suggestions
from services import credit_risk, form_service, report_view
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


def _new_form_record(conn, user_id, template_id, data_json='{}'):
    now = _now()
    cur = conn.execute(
        "INSERT INTO form_records "
        "(user_id, template_id, data_json, status, progress, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (user_id, template_id, data_json, 'draft', 0, now, now),
    )
    return cur.lastrowid


def _new_filling_flow(conn, user_id, template_id, name, tpl_name, version):
    now = _now()
    cur = conn.execute(
        "INSERT INTO filling_flows "
        "(name, description, form_id, form_version, form_name, status, progress, "
        " data_json, created_by, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (name, '演示门户年度报告自动创建', template_id, version, tpl_name,
         'draft', 0, '{}', user_id, now, now),
    )
    return cur.lastrowid


def _ensure_bindings(conn, row, user_id, used_records):
    """为报告补齐独立的历史填报记录与智能填报流程（兼容历史数据）。

    历史版本曾让多份报告复用同一条 draft form_record，这里对共用/失效的
    记录另建独立副本，保证删除单份报告不会误伤其它报告。
    """
    d = dict(row)
    record_id = d.get('record_id')
    flow_id = d.get('flow_id')
    changed = False
    old_data = '{}'

    if record_id:
        r = conn.execute("SELECT data_json FROM form_records WHERE id=?", (record_id,)).fetchone()
        if r:
            old_data = r['data_json'] or '{}'
        if not r or record_id in used_records:
            record_id = None
    if not record_id:
        record_id = _new_form_record(conn, user_id, d['template_id'], old_data)
        changed = True
    used_records.add(record_id)

    if flow_id:
        f = conn.execute("SELECT id FROM filling_flows WHERE id=?", (flow_id,)).fetchone()
        if not f:
            flow_id = None
    if not flow_id:
        flow_id = _new_filling_flow(
            conn, user_id, d['template_id'], d.get('name') or '年度报告',
            d.get('template_name') or '', d.get('template_version') or 'v1.0')
        changed = True

    if changed:
        conn.execute("UPDATE annual_reports SET record_id=?, flow_id=? WHERE id=?",
                     (record_id, flow_id, d['id']))
    return record_id, flow_id


_REPORT_SQL = (
    "SELECT ar.*, ft.name AS template_name_current, ft.current_version "
    "FROM annual_reports ar "
    "LEFT JOIN form_templates ft ON ft.id = ar.template_id "
    "WHERE ar.user_id = ? ORDER BY ar.created_at DESC, ar.id DESC"
)


@router.get("")
@router.get("/")
async def list_reports(request: Request, user: dict = Depends(_require_user)):
    """仅返回当前登录用户创建的年度报告，并补齐与后端智能填报/历史数据的绑定。"""
    conn = database.get_connection()
    rows = conn.execute(_REPORT_SQL, (user['id'],)).fetchall()
    used = set()
    with database.write_lock():
        with conn:
            for r in rows:
                _ensure_bindings(conn, r, user['id'], used)
    rows = conn.execute(_REPORT_SQL, (user['id'],)).fetchall()
    return {"code": 0, "data": [_row_to_dict(r) for r in rows]}


@router.post("")
@router.post("/")
async def create_report(request: Request, user: dict = Depends(_require_user)):
    """创建年度报告：同一用户、同一表单模版、同一年度只能创建一次。

    同时创建：独立的历史填报记录（form_records）与后端智能填报流程
    （filling_flows），使演示端报告在管理端「智能填报」列表中可见。
    """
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
    version = tpl['current_version'] or 'v1.0'
    with database.write_lock():
        with conn:
            try:
                # 1) 独立历史填报记录（不复用其它报告的 draft）
                record_id = _new_form_record(conn, user['id'], template_id)
                # 2) 智能填报流程
                flow_id = _new_filling_flow(
                    conn, user['id'], template_id, name, tpl['name'], version)
                # 3) 年度报告
                cur = conn.execute(
                    "INSERT INTO annual_reports "
                    "(user_id, username, template_id, template_name, template_version, "
                    " year, name, status, progress, created_by, record_id, flow_id, "
                    " created_at, updated_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (user['id'], user.get('username', ''), template_id, tpl['name'],
                     version, year, name, 'draft', 0,
                     created_by, record_id, flow_id, now, now),
                )
            except Exception as e:
                # 并发情况下依赖数据库唯一约束兜底（整个事务回滚，不残留脏数据）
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
    is_admin = (user.get('role') or '').strip().lower() == 'admin'
    if is_admin:
        row = conn.execute("SELECT * FROM annual_reports WHERE id=?", (report_id,)).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM annual_reports WHERE id=? AND user_id=?", (report_id, user['id'])
        ).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在或无权限")

    status = body.get('status', row['status'])
    old_status = row['status']
    progress = body.get('progress', row['progress'])
    try:
        progress = int(progress)
    except (TypeError, ValueError):
        progress = row['progress']
    flow_id = dict(row).get('flow_id')
    with database.write_lock():
        with conn:
            conn.execute(
                "UPDATE annual_reports SET status=?, progress=?, updated_at=? WHERE id=?",
                (status, progress, _now(), report_id),
            )
            if flow_id:
                conn.execute(
                    "UPDATE filling_flows SET status=?, progress=?, updated_at=? WHERE id=?",
                    (status, progress, _now(), flow_id),
                )
            # 年报提交 / 公示 → 写入分类分级监管的报送事件；
            # 撤回 / 退回暂存 → 撤销事件。credit_risk 内部按 report_id 幂等。
            submitted_states = ('submitted', 'published')
            if status in submitted_states and old_status not in submitted_states:
                credit_risk.record_submission(conn, dict(row), user)
            elif status not in submitted_states and old_status in submitted_states:
                credit_risk.revoke_submission(conn, report_id)
    row = conn.execute("SELECT * FROM annual_reports WHERE id = ?", (report_id,)).fetchone()
    return {"code": 0, "data": _row_to_dict(row)}


def _owned_report(conn, report_id, user):
    """取当前用户（或管理员）可见的年度报告。"""
    is_admin = (user.get('role') or '').strip().lower() == 'admin'
    if is_admin:
        row = conn.execute("SELECT * FROM annual_reports WHERE id=?", (report_id,)).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM annual_reports WHERE id=? AND user_id=?",
            (report_id, user['id']),
        ).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在或无权限")
    return row


@router.get("/{report_id}/detail")
async def report_detail(report_id: int, request: Request,
                        user: dict = Depends(_require_user)):
    """已公示年报查看：按模板版本字段与填报记录组装分组内容（无需跳转填报页）。"""
    conn = database.get_connection()
    row = _owned_report(conn, report_id, user)
    record = None
    if row['record_id']:
        record = conn.execute(
            "SELECT data_json FROM form_records WHERE id=?", (row['record_id'],)
        ).fetchone()
    return {"code": 0, "data": report_view.build_detail(row, record, user)}


@router.get("/{report_id}/pdf")
async def report_pdf(report_id: int, request: Request,
                     user: dict = Depends(_require_user)):
    """下载已公示年报 PDF（A4，内置中文字体）。"""
    conn = database.get_connection()
    row = _owned_report(conn, report_id, user)
    record = None
    if row['record_id']:
        record = conn.execute(
            "SELECT data_json FROM form_records WHERE id=?", (row['record_id'],)
        ).fetchone()
    detail = report_view.build_detail(row, record, user)
    pdf = report_view.render_pdf(detail)
    name = (row['name'] or f'年度报告_{report_id}').replace('/', '_').replace('\\', '_')
    return Response(
        content=pdf,
        media_type='application/pdf',
        headers={'Content-Disposition': f"attachment; filename*=UTF-8''{quote(name)}.pdf"},
    )


@router.get("/{report_id}/history-matches")
async def history_matches(report_id: int, request: Request,
                          user: dict = Depends(_require_user)):
    """当前报告的信息项（编码）与用户其它历史填报数据中相同编码的值。

    供填报页弹窗展示，用户可勾选后复制到当前表单。
    """
    conn = database.get_connection()
    row = conn.execute(
        "SELECT * FROM annual_reports WHERE id=? AND user_id=?", (report_id, user['id'])
    ).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在或无权限")
    d = dict(row)

    version = form_service.get_version_by_template(d['template_id'])
    fields = [
        f for f in ((version or {}).get('fields') or [])
        if f.get('code') and (f.get('field_type') or f.get('type')) != 'step'
    ]
    rec = form_service.get_record(d['record_id']) if d.get('record_id') else None
    current = (rec or {}).get('data') or {}

    rows = conn.execute(
        "SELECT fr.id, fr.template_id, ft.name AS template_name, fr.data_json, "
        "fr.status, fr.updated_at "
        "FROM form_records fr LEFT JOIN form_templates ft ON ft.id = fr.template_id "
        "WHERE fr.user_id = ? AND fr.id <> ? ORDER BY fr.updated_at DESC, fr.id DESC",
        (user['id'], d.get('record_id') or -1),
    ).fetchall()
    # 历史表单候选展示「模板版本」，不再展示保存时间
    version_map = {}
    for v in conn.execute(
        "SELECT template_id, version, is_published FROM form_template_versions ORDER BY id"
    ).fetchall():
        if v['is_published'] or v['template_id'] not in version_map:
            version_map[v['template_id']] = v['version']

    hist = []
    for r in rows:
        try:
            data = json.loads(r['data_json'] or '{}')
        except Exception:
            data = {}
        if isinstance(data, dict) and data:
            hist.append({
                'record_id': r['id'],
                'template_id': r['template_id'],
                'template_name': r['template_name'] or '历史填报',
                'template_version': version_map.get(r['template_id'], ''),
                'status': r['status'] or '',
                'updated_at': r['updated_at'] or '',
                'data': data,
            })

    # 接口取数建议也作为可切换来源加入候选
    suggestions_by_code = {
        s.get('code'): s for s in build_suggestions(user) if s.get('code')
    }

    out = []
    for f in fields:
        code = f['code']
        candidates, seen = [], set()
        for h in hist:
            if code not in h['data']:
                continue
            v = h['data'][code]
            if v is None or (not isinstance(v, (list, dict)) and str(v).strip() == ''):
                continue
            key = json.dumps(['form', v], ensure_ascii=False, sort_keys=True, default=str)
            if key in seen:
                continue
            seen.add(key)
            candidates.append({
                'value': v,
                'source_type': 'form',
                'record_id': h['record_id'],
                'template_name': h['template_name'],
                'template_version': h['template_version'],
                'status': h['status'],
            })
        sug = suggestions_by_code.get(code)
        if sug:
            v = sug.get('suggested')
            key = json.dumps(['interface', v], ensure_ascii=False, sort_keys=True, default=str)
            if v is not None and key not in seen:
                seen.add(key)
                candidates.append({
                    'value': v,
                    'source_type': 'interface',
                    'template_name': '接口取数',
                    'source_label': sug.get('source_label') or f"接口取数 · {sug.get('source') or ''}",
                    'department': sug.get('source') or '',
                    'advice': sug.get('advice') or '',
                })
        if candidates:
            out.append({
                'code': code,
                'name': f.get('name') or code,
                'current': current.get(code, ''),
                'candidates': candidates[:8],
            })
    return {"code": 0, "data": {
        "fields": out,
        "history_count": len(hist),
        "record_id": d.get('record_id'),
        "flow_id": d.get('flow_id'),
    }}


@router.delete("/{report_id}")
async def delete_report(report_id: int, request: Request, user: dict = Depends(_require_user)):
    """删除报告，并同步删除后端智能填报流程、历史填报数据及关联聊天数据。"""
    conn = database.get_connection()
    row = conn.execute(
        "SELECT * FROM annual_reports WHERE id=? AND user_id=?", (report_id, user['id'])
    ).fetchone()
    if not row:
        raise HTTPException(404, "报告不存在或无权限")
    d = dict(row)
    record_id = d.get('record_id')
    flow_id = d.get('flow_id')
    deleted = {'report': 0, 'flow': 0, 'record': 0}

    with database.write_lock():
        with conn:
            cur = conn.execute("DELETE FROM annual_reports WHERE id=?", (report_id,))
            deleted['report'] = cur.rowcount or 0
            if flow_id:
                cur = conn.execute(
                    "DELETE FROM filling_flows WHERE id=? AND created_by=?",
                    (flow_id, user['id']),
                )
                deleted['flow'] = cur.rowcount or 0
            # 历史填报记录：仅当没有其它报告仍在引用时才删除
            if record_id:
                others = conn.execute(
                    "SELECT COUNT(*) AS c FROM annual_reports WHERE record_id=?",
                    (record_id,),
                ).fetchone()
                if not others or not others['c']:
                    conn.execute(
                        "DELETE FROM chat_messages WHERE session_id IN "
                        "(SELECT id FROM chat_sessions WHERE form_record_id=?)",
                        (record_id,),
                    )
                    conn.execute(
                        "DELETE FROM chat_sessions WHERE form_record_id=?", (record_id,)
                    )
                    cur = conn.execute(
                        "DELETE FROM form_records WHERE id=? AND user_id=?",
                        (record_id, user['id']),
                    )
                    deleted['record'] = cur.rowcount or 0
    return {"code": 0, "data": deleted, "message": "报告及关联填报数据已删除"}
