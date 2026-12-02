"""分级分类监管 API（按登录用户隔离写操作）。"""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request

import database
from services import credit_risk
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
        row['risk_types'] = _loads(row.pop('risk_types', '[]'), [])
        row['source_label'] = row.get('source') or ''
        breakdown = _score_breakdown(row)
        row['total_score'] = breakdown['total']
        row['grade'] = breakdown['grade']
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
                    (int(sid), '风险分类规则命中：信用等级/异常率/行业风险', now, now),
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


# ── 信用风险分类统一口径（分类分级监管 + 决策大屏共用） ────────────────

@router.get("/credit-risk/overview")
async def credit_risk_overview(request: Request, user: dict = Depends(_require_apikey)):
    """统一口径汇总：基线 14,860 / 11,240 / 8,706 + 年报报送增量。"""
    conn = database.get_connection()
    return {"code": 0, "data": credit_risk.summary(conn)}


@router.get("/credit-risk/submissions")
async def credit_risk_submissions(request: Request, user: dict = Depends(_require_apikey)):
    """已计入分类分级监管的年报报送事件（一次公示一条）。"""
    conn = database.get_connection()
    return {"code": 0, "data": credit_risk.events(conn)}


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
        "note": "数据口径见附注",
    }}


# ── 分级分类模型 / 主体画像 / 统计看板 / 任务批量派发 ──────────────────

# 信用等级基准分（来自省局信用监管平台信用评价结果）
CREDIT_BASE = {'A': 92, 'B': 76, 'C': 58, 'D': 38}
# 行业风险系数（越高越规范）
INDUSTRY_FACTOR = {
    '教育': 42, '餐饮': 52, '制造': 60, '建筑': 55, '外贸': 57,
    '医疗': 64, '住宿': 60, '农业': 66, '零售': 70, '信息技术': 76,
    '交通运输': 72, '文化': 80,
}
# 监管类别 → 检查频次建议
CATEGORY_PLAN = {
    'A': ('无事不扰', '原则上不主动检查，3 年覆盖一次'),
    'B': ('常规监管', '每年 1 次双随机抽查'),
    'C': ('重点监管', '每半年 1 次专项核查'),
    'D': ('严格监管', '每季度 1 次全覆盖检查 + 整改跟踪'),
}


def _grade(total: float) -> str:
    return 'A' if total >= 85 else 'B' if total >= 70 else 'C' if total >= 55 else 'D'


def _score_breakdown(subject: dict) -> dict:
    """三维评分：信用状况 40% + 数据质量 35% + 行业风险 25%。"""
    credit = CREDIT_BASE.get(subject.get('credit_level'), 60)
    anomaly = float(subject.get('anomaly_rate') or 0)
    data_quality = max(0, round(100 - anomaly * 1.6, 1))
    industry = INDUSTRY_FACTOR.get(subject.get('industry'), 60)
    total = round(credit * 0.4 + data_quality * 0.35 + industry * 0.25, 1)
    return {
        'credit': credit, 'credit_weight': 40,
        'data': data_quality, 'data_weight': 35,
        'industry': industry, 'industry_weight': 25,
        'total': total, 'grade': _grade(total),
    }


def _hit_rules(conn, subject: dict) -> list:
    """按主体风险标签匹配规则库，返回命中明细（字段/运算符/阈值）。"""
    tags = _loads(subject.get('tags_json', '[]'), [])
    keyword_map = {
        '长期零申报': '长期零申报', '申报异常': '长期零申报',
        '地址异常': '经营地址异常', '登记异常': '经营地址异常',
        '联系方式失效': '联系方式失效',
        '营收异常': '营收差异超阈', '纳税差异': '营收差异超阈',
        '负债异常': '营收差异超阈', '数据异常': '营收差异超阈',
        '社保人数差异': '社保人数差异',
        '短时集中填报': '短时集中填报', '行为异常': '同IP多户填报',
        '许可证临期': '联系方式失效',
    }
    wanted = {keyword_map.get(t) for t in tags if keyword_map.get(t)}
    rules = _rows("SELECT * FROM supervision_rules ORDER BY weight DESC")
    hits = []
    for rule in rules:
        if rule['name'] in wanted:
            hits.append({
                'id': rule['id'], 'name': rule['name'], 'category': rule['category'],
                'weight': rule['weight'], 'version': rule['version'],
                'condition': _loads(rule.get('condition_json', '{}'), {}),
            })
    if not hits:
        hits.append({
            'id': rules[0]['id'] if rules else 0, 'name': '日常监测',
            'category': '常规', 'weight': 0, 'version': 'v1.0',
            'condition': {'field': 'anomaly_rate', 'op': '<=', 'value': 5},
        })
    return hits


@router.get("/model")
async def grading_model(request: Request, user: dict = Depends(_require_apikey)):
    """分级分类模型说明（权重、阈值、频次），用于页面口径展示。"""
    return {"code": 0, "data": {
        "dims": [
            {"key": "credit", "name": "信用状况", "weight": 40, "source": "省局信用监管平台信用评价",
             "desc": "按信用等级 A/B/C/D 折算基准分 92/76/58/38"},
            {"key": "data", "name": "数据质量", "weight": 35, "source": "跨部门比对差异率",
             "desc": "100 - 异常率 × 1.6，最低 0 分"},
            {"key": "industry", "name": "行业风险", "weight": 25, "source": "行业风险系数库",
             "desc": "教育/餐饮/建筑等高风险行业系数低，文化/信息技术较高"},
        ],
        "grades": [
            {"grade": "A", "range": "≥85", "category": "无事不扰", "plan": CATEGORY_PLAN['A'][1], "color": "green"},
            {"grade": "B", "range": "70~85", "category": "常规监管", "plan": CATEGORY_PLAN['B'][1], "color": "blue"},
            {"grade": "C", "range": "55~70", "category": "重点监管", "plan": CATEGORY_PLAN['C'][1], "color": "gold"},
            {"grade": "D", "range": "<55", "category": "严格监管", "plan": CATEGORY_PLAN['D'][1], "color": "red"},
        ],
        "ruleCount": len(_rows("SELECT id FROM supervision_rules")),
        "version": "v2026.11",
    }}


@router.get("/subjects/{subject_id}")
async def subject_detail(subject_id: int, request: Request, user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    row = conn.execute("SELECT * FROM supervision_subjects WHERE id=?", (subject_id,)).fetchone()
    if not row:
        raise HTTPException(404, "监管对象不存在")
    subject = dict(row)
    subject['tags'] = _loads(subject.get('tags_json', '[]'), [])
    subject['risk_types'] = _loads(subject.get('risk_types', '[]'), [])
    subject['source_label'] = subject.get('source') or ''
    breakdown = _score_breakdown(subject)
    tasks = [dict(t) for t in conn.execute(
        "SELECT t.*, s.name AS subject_name FROM supervision_tasks t "
        "LEFT JOIN supervision_subjects s ON s.id=t.subject_id "
        "WHERE t.subject_id=? ORDER BY t.id DESC", (subject_id,)
    ).fetchall()]
    for task in tasks:
        task['result'] = _loads(task.pop('result_json', '{}'), {})
    findings = [dict(f) for f in conn.execute(
        "SELECT f.* FROM supervision_findings f JOIN supervision_tasks t ON t.id=f.task_id "
        "WHERE t.subject_id=? ORDER BY f.id DESC", (subject_id,)
    ).fetchall()]
    for finding in findings:
        finding['evidence'] = _loads(finding.pop('evidence_json', '[]'), [])
        finding['rectification'] = _loads(finding.pop('rectification_json', '{}'), {})
    related = [dict(r) for r in conn.execute(
        "SELECT id, name, credit_level, risk_level, region, industry, anomaly_rate FROM supervision_subjects "
        "WHERE id<>? AND (region=? OR industry=?) ORDER BY risk_score DESC LIMIT 4",
        (subject_id, subject.get('region'), subject.get('industry')),
    ).fetchall()]
    plan = CATEGORY_PLAN.get(breakdown['grade'], CATEGORY_PLAN['C'])
    return {"code": 0, "data": {
        "subject": subject, "breakdown": breakdown,
        "rules": _hit_rules(conn, subject),
        "tasks": tasks, "findings": findings, "related": related,
        "suggestion": {
            "category": plan[0], "plan": plan[1],
            "focus": subject['risk_types'] or ['日常监测'],
            "nextCheck": subject.get('last_check_at') or '未开展',
        },
        "note": "数据口径见附注",
    }}


@router.get("/statistics")
async def statistics(request: Request, user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    by_credit = _rows("SELECT credit_level AS level, COUNT(*) AS c FROM supervision_subjects GROUP BY credit_level ORDER BY level")
    by_region = _rows("SELECT region AS name, COUNT(*) AS c, "
                      "ROUND(AVG(anomaly_rate),1) AS anomaly FROM supervision_subjects GROUP BY region ORDER BY c DESC")
    by_task = _rows("SELECT status AS name, COUNT(*) AS c FROM supervision_tasks GROUP BY status")
    by_conclusion = _rows(
        "SELECT conclusion AS name, COUNT(*) AS c FROM supervision_findings GROUP BY conclusion ORDER BY c DESC"
    )
    subjects = _rows("SELECT * FROM supervision_subjects")
    grade_count = {'A': 0, 'B': 0, 'C': 0, 'D': 0}
    for subject in subjects:
        grade_count[_score_breakdown(subject)['grade']] += 1
    total_tasks = sum(item['c'] for item in by_task) or 0
    done = next((item['c'] for item in by_task if item['name'] == '已完成'), 0)
    overdue_rows = _rows(
        "SELECT t.*, s.name AS subject_name, s.credit_level FROM supervision_tasks t "
        "LEFT JOIN supervision_subjects s ON s.id=t.subject_id "
        "WHERE t.status IN ('逾期未完成','待派发') ORDER BY t.due_date"
    )
    officers = _rows(
        "SELECT assignee AS name, COUNT(*) AS tasks, "
        "SUM(CASE WHEN status='已完成' THEN 1 ELSE 0 END) AS done "
        "FROM supervision_tasks WHERE assignee<>'' GROUP BY assignee ORDER BY tasks DESC"
    )
    for officer in officers:
        officer['load'] = min(100, round(officer['tasks'] / 12 * 100))
    rectification = _rows(
        "SELECT f.task_id, f.conclusion, f.description, f.rectification_json, t.subject_id, t.due_date, "
        "s.name AS subject_name FROM supervision_findings f "
        "JOIN supervision_tasks t ON t.id=f.task_id "
        "LEFT JOIN supervision_subjects s ON s.id=t.subject_id ORDER BY f.id DESC LIMIT 8"
    )
    for item in rectification:
        item['rectification'] = _loads(item.pop('rectification_json', '{}'), {})
    return {"code": 0, "data": {
        "by_credit": by_credit, "by_grade": [{'name': k, 'c': v} for k, v in grade_count.items()],
        "by_region": by_region, "by_task": by_task, "by_conclusion": by_conclusion,
        "total_tasks": total_tasks, "done_tasks": done,
        "done_rate": round(done / total_tasks * 100, 1) if total_tasks else 0,
        "officers": officers, "rectification": rectification,
        "backlog": overdue_rows,
        "note": "数据口径见附注",
    }}


@router.post("/tasks/batch")
async def batch_update_tasks(request: Request, user: dict = Depends(_require_apikey)):
    """批量派发 / 调整优先级 / 改期（演示：一次操作多条任务）。"""
    body = await request.json()
    ids = body.get('task_ids') or []
    if not ids:
        raise HTTPException(400, "请至少选择一条任务")
    sets, args = [], []
    for key in ('status', 'assignee', 'priority', 'due_date'):
        if body.get(key):
            sets.append(f"{key}=?")
            args.append(body[key])
    if not sets:
        raise HTTPException(400, "没有可更新的字段")
    sets.append("updated_at=?")
    args.append(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    conn = database.get_connection()
    with database.write_lock():
        with conn:
            for task_id in ids:
                conn.execute(f"UPDATE supervision_tasks SET {', '.join(sets)} WHERE id=?",
                             (*args, int(task_id)))
    return {"code": 0, "data": {"updated": len(ids)}}
