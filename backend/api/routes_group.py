"""集团化申报 API：集团架构、进度看板、批量申报与汇总分析（演示数据）。"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request

import database
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/group", tags=["Group"])
_require_apikey = make_apikey_dependency()

SUBMITTED = ('已提交', '已审核')
ABNORMAL = ('异常', '逾期')


def _rows(sql, args=()):
    conn = database.get_connection()
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def _members():
    rows = _rows("SELECT * FROM group_members ORDER BY CASE level WHEN '总部' THEN 0 WHEN '子公司' THEN 1 ELSE 2 END, id")
    for row in rows:
        row['need_attention'] = bool(row.get('issues')) or row.get('status') in ABNORMAL
    return rows


@router.get("/overview")
async def overview(user: dict = Depends(_require_apikey)):
    members = _members()
    total = len(members)
    cnt = {k: 0 for k in ('已审核', '已提交', '暂存', '未报', '异常', '逾期')}
    for m in members:
        if m['status'] in cnt:
            cnt[m['status']] += 1

    declared = cnt['已提交'] + cnt['已审核']
    totals = {
        'assets': round(sum(m['assets'] for m in members), 1),
        'revenue': round(sum(m['revenue'] for m in members), 1),
        'tax': round(sum(m['tax'] for m in members), 1),
        'employees': sum(m['employees'] for m in members),
    }

    industries = {}
    for m in members:
        item = industries.setdefault(m['industry'], {'name': m['industry'], 'count': 0, 'revenue': 0, 'declared': 0})
        item['count'] += 1
        item['revenue'] += m['revenue']
        if m['status'] in SUBMITTED:
            item['declared'] += 1

    regions = {}
    for m in members:
        item = regions.setdefault(m['region'], {'name': m['region'], 'count': 0, 'declared': 0})
        item['count'] += 1
        if m['status'] in SUBMITTED:
            item['declared'] += 1

    levels = {}
    for m in members:
        item = levels.setdefault(m['level'], {'name': m['level'], 'count': 0, 'declared': 0})
        item['count'] += 1
        if m['status'] in SUBMITTED:
            item['declared'] += 1

    risks = [
        {
            'id': m['id'], 'subject': m['name'], 'level': m['level'],
            'status': m['status'], 'issue': m['issues'],
            'region': m['region'], 'industry': m['industry'],
        }
        for m in members if m['issues'] or m['status'] in ABNORMAL
    ]

    return {"code": 0, "data": {
        'group_name': members[0]['group_name'] if members else '',
        'members': members,
        'summary': {
            'total': total,
            'declared': declared,
            'pending': total - declared,
            'reviewed': cnt['已审核'],
            'submitted': cnt['已提交'],
            'draft': cnt['暂存'],
            'unreported': cnt['未报'],
            'abnormal': cnt['异常'],
            'overdue': cnt['逾期'],
            'rate': round(declared / total * 100, 1) if total else 0,
        },
        'totals': totals,
        'by_industry': sorted(industries.values(), key=lambda x: -x['revenue']),
        'by_region': sorted(regions.values(), key=lambda x: -x['count']),
        'by_level': sorted(levels.values(), key=lambda x: x['name'] != '总部'),
        'trend': [
            {'year': '2022', 'assets': 51200, 'revenue': 68400},
            {'year': '2023', 'assets': 59800, 'revenue': 76900},
            {'year': '2024', 'assets': 67400, 'revenue': 88200},
            {'year': '2025', 'assets': 78300, 'revenue': 98600},
            {'year': '2026', 'assets': totals['assets'], 'revenue': totals['revenue']},
        ],
        'risks': risks,
        'note': '集团演示数据，与主体年报数据同口径',
    }}


@router.post("/batch-submit")
async def batch_submit(request: Request, user: dict = Depends(_require_apikey)):
    """一键批量提交：把暂存 / 未报 / 异常成员推进到已提交。"""
    body = await request.json()
    ids = [int(x) for x in (body.get('ids') or [])]
    if not ids:
        raise HTTPException(400, "请至少选择一个分支机构")
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn = database.get_connection()
    with database.write_lock():
        with conn:
            for mid in ids:
                conn.execute(
                    "UPDATE group_members SET status='已提交', progress=100, declared_at=?, updated_at=? WHERE id=?",
                    (now[:10], now, mid),
                )
    return {"code": 0, "data": {"updated": len(ids), "status": "已提交"}}


@router.post("/batch-withdraw")
async def batch_withdraw(request: Request, user: dict = Depends(_require_apikey)):
    """批量撤回：已提交但需修改的年报退回暂存。"""
    body = await request.json()
    ids = [int(x) for x in (body.get('ids') or [])]
    if not ids:
        raise HTTPException(400, "请至少选择一条已提交记录")
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn = database.get_connection()
    with database.write_lock():
        with conn:
            for mid in ids:
                conn.execute(
                    "UPDATE group_members SET status='暂存', progress=MIN(progress, 90), declared_at='', updated_at=? WHERE id=?",
                    (now, mid),
                )
    return {"code": 0, "data": {"updated": len(ids), "status": "暂存"}}


@router.post("/batch-update")
async def batch_update(request: Request, user: dict = Depends(_require_apikey)):
    """共性字段批量修改（演示开放联络人与联系电话两个字段）。"""
    body = await request.json()
    ids = [int(x) for x in (body.get('ids') or [])]
    field = body.get('field')
    value = (body.get('value') or '').strip()
    if not ids:
        raise HTTPException(400, "请至少选择一个分支机构")
    if field not in ('contact', 'phone'):
        raise HTTPException(400, "演示环境仅支持批量修改联络人或联系电话")
    if not value:
        raise HTTPException(400, "修改值不能为空")
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn = database.get_connection()
    with database.write_lock():
        with conn:
            for mid in ids:
                conn.execute(f"UPDATE group_members SET {field}=?, updated_at=? WHERE id=?", (value, now, mid))
    label = '联络人' if field == 'contact' else '联系电话'
    return {"code": 0, "data": {"updated": len(ids), "field": field, "label": label, "value": value}}
