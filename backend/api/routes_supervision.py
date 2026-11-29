"""分级分类监管 API（演示数据，按登录用户隔离写操作）。"""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request

import database
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/supervision", tags=["Supervision"])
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


@router.get("/subjects")
async def list_subjects(request: Request,
                        credit_level: str = None, industry: str = None,
                        region: str = None, risk_level: str = None,
                        anomaly_min: float = None, keyword: str = None,
                        user: dict = Depends(_require_apikey)):
    sql = "SELECT * FROM supervision_subjects WHERE 1=1"
    args = []
    for col, val in (('credit_level', credit_level), ('industry', industry),
                     ('region', region), ('risk_level', risk_level)):
        if val:
            sql += f" AND {col}=?"
            args.append(val)
    if anomaly_min is not None:
        sql += " AND anomaly_rate>=?"
        args.append(anomaly_min)
    if keyword:
        sql += " AND (name LIKE ? OR credit_code LIKE ?)"
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    sql += " ORDER BY risk_score DESC, id"
    rows = _rows(sql, args)
    for row in rows:
        row['tags'] = _loads(row.pop('tags_json', '[]'), [])
        row['source_label'] = '演示数据 · ' + (row.get('source') or '')
    return {"code": 0, "data": rows}


@router.get("/rules")
async def list_rules(request: Request, user: dict = Depends(_require_apikey)):
    rows = _rows("SELECT * FROM supervision_rules ORDER BY weight DESC, id")
    for row in rows:
        row['condition'] = _loads(row.pop('condition_json', '{}'), {})
    return {"code": 0, "data": rows}


@router.get("/tasks")
async def list_tasks(request: Request, user: dict = Depends(_require_apikey)):
    rows = _rows(
        "SELECT t.*, s.name AS subject_name, s.credit_code, s.risk_level "
        "FROM supervision_tasks t LEFT JOIN supervision_subjects s ON s.id=t.subject_id "
        "ORDER BY CASE t.priority WHEN 'high' THEN 0 ELSE 1 END, t.id DESC"
    )
    for row in rows:
        row['result'] = _loads(row.pop('result_json', '{}'), {})
    return {"code": 0, "data": rows}


@router.post("/tasks/generate")
async def generate_tasks(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    ids = body.get('subject_ids') or []
    if not ids:
        raise HTTPException(400, "请至少选择一个监管对象")
    conn = database.get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    created = []
    with database.write_lock():
        with conn:
            for sid in ids:
                row = conn.execute("SELECT name FROM supervision_subjects WHERE id=?", (int(sid),)).fetchone()
                if not row:
                    continue
                cur = conn.execute(
                    "INSERT INTO supervision_tasks (subject_id, task_type, priority, status, assignee, due_date, reason, created_at, updated_at) "
                    "VALUES (?, '分类核查任务', 'high', '待派发', '', date('now','localtime','+7 day'), ?, ?, ?)",
                    (int(sid), '演示规则命中：信用等级/异常率/行业风险', now, now),
                )
                created.append(cur.lastrowid)
    return {"code": 0, "data": {"created": created}}


@router.put("/tasks/{task_id}")
async def update_task(task_id: int, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    sets, args = [], []
    for key in ('status', 'assignee', 'priority', 'due_date'):
        if key in body:
            sets.append(f"{key}=?")
            args.append(body[key])
    if not sets:
        raise HTTPException(400, "没有可更新的字段")
    sets.append("updated_at=?")
    args.append(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    args.append(task_id)
    conn = database.get_connection()
    with database.write_lock():
        with conn:
            conn.execute(f"UPDATE supervision_tasks SET {', '.join(sets)} WHERE id=?", args)
    return {"code": 0, "data": {"id": task_id}}


@router.post("/tasks/{task_id}/finding")
async def save_finding(task_id: int, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    conclusion = body.get('conclusion') or ''
    if not conclusion:
        raise HTTPException(400, "核查结论不能为空")
    conn = database.get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    evidence = body.get('evidence') or []
    rectification = body.get('rectification') or {}
    with database.write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO supervision_findings (task_id, conclusion, description, evidence_json, rectification_json, created_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (task_id, conclusion, body.get('description') or '',
                 json.dumps(evidence, ensure_ascii=False),
                 json.dumps(rectification, ensure_ascii=False),
                 user.get('display_name') or user.get('username') or '', now),
            )
            conn.execute(
                "UPDATE supervision_tasks SET status='已完成', result_json=?, updated_at=? WHERE id=?",
                (json.dumps({'conclusion': conclusion, 'finding_id': cur.lastrowid}, ensure_ascii=False), now, task_id),
            )
            row = conn.execute("SELECT subject_id FROM supervision_tasks WHERE id=?", (task_id,)).fetchone()
            if row and '异常' in conclusion:
                conn.execute(
                    "INSERT INTO supervision_tasks (subject_id, task_type, priority, status, assignee, due_date, reason, created_at, updated_at) "
                    "VALUES (?, '整改任务', 'high', '待派发', '', date('now','localtime','+15 day'), ?, ?, ?)",
                    (row['subject_id'], '核查结论：' + conclusion, now, now),
                )
                conn.execute(
                    "UPDATE supervision_subjects SET status='整改中', updated_at=? WHERE id=?",
                    (now, row['subject_id']),
                )
            elif row:
                conn.execute(
                    "UPDATE supervision_subjects SET status='已完成', updated_at=? WHERE id=?",
                    (now, row['subject_id']),
                )
    return {"code": 0, "data": {"finding_id": cur.lastrowid}}


@router.get("/stats")
async def stats(request: Request, user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    by_risk = _rows("SELECT risk_level, COUNT(*) AS c FROM supervision_subjects GROUP BY risk_level")
    by_industry = _rows("SELECT industry, COUNT(*) AS c FROM supervision_subjects GROUP BY industry ORDER BY c DESC")
    by_task = _rows("SELECT status, COUNT(*) AS c FROM supervision_tasks GROUP BY status")
    officers = _rows(
        "SELECT assignee, COUNT(*) AS c FROM supervision_tasks WHERE assignee<>'' GROUP BY assignee ORDER BY c DESC"
    )
    return {"code": 0, "data": {
        "by_risk": by_risk, "by_industry": by_industry,
        "by_task": by_task, "officers": officers,
        "note": "演示数据",
    }}
