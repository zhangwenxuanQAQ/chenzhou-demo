"""税务 / 社保接口取数（经市级共享交换平台的演示适配层）。"""
import json
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request

import database
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/integration", tags=["Integration"])
_require_apikey = make_apikey_dependency()

DEMO_VALUES = {
    'T1': {'不含税销售额': 1280.0, '征收率': '13%', '所属期': '2026-06'},
    'T2': {'营业收入': 1280.0, '利润总额': 86.4, '资产总额': 1350.0, '负债合计': 420.0},
    'T3': {'各税种实缴合计': 62.8, '纳税信用等级': 'A', '评级年度': 2025},
    'S1': {'参保人数': 28, '统计月份': '2026-06'},
    'S2': {'缴费基数合计': 214.5, '单位缴费额': 68.2},
    'S3': {'参保状态': '正常参保', '变更日期': '2026-01-12'},
}


def _loads(value, default=None):
    try:
        return json.loads(value or '') if value else default
    except (TypeError, ValueError):
        return default


@router.get("/sources")
async def list_sources(request: Request, user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM integration_sources ORDER BY id").fetchall()]
    for row in rows:
        row['fields'] = _loads(row.pop('fields_json', '[]'), [])
    return {"code": 0, "data": rows}


@router.post("/fetch")
async def fetch_sources(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    codes = body.get('source_codes') or []
    mode = body.get('mode') or 'success'
    entity_id = body.get('entity_id') or 'DEMO-CZ-0001'
    if not codes:
        raise HTTPException(400, "请选择取数接口")
    if mode not in ('success', 'timeout', 'unauthorized'):
        raise HTTPException(400, "mode 只能是 success/timeout/unauthorized")

    trace_id = 'TR-' + uuid.uuid4().hex[:12].upper()
    conn = database.get_connection()
    results = []
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with database.write_lock():
        with conn:
            for code in codes:
                src = conn.execute("SELECT * FROM integration_sources WHERE code=?", (code,)).fetchone()
                if not src:
                    continue
                if mode == 'timeout':
                    status, message, values = 'timeout', '接口调用超时（3s），保留上次值', {}
                elif mode == 'unauthorized':
                    status, message, values = 'unauthorized', '企业未授权共享，未写入任何接口值', {}
                else:
                    status, message, values = 'success', '取数成功', DEMO_VALUES.get(code, {})
                conn.execute(
                    "INSERT INTO integration_calls (trace_id, source_code, entity_id, status, duration_ms, message, value_json, called_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (trace_id, code, entity_id, status, 120 if status == 'success' else 3000,
                     message, json.dumps(values, ensure_ascii=False), now),
                )
                conn.execute(
                    "UPDATE integration_sources SET last_status=?, last_sync_at=?, last_count=? WHERE code=?",
                    (status, now if status == 'success' else '', len(values), code),
                )
                results.append({
                    'code': code, 'name': src['name'], 'department': src['department'],
                    'status': status, 'message': message, 'values': values,
                    'source_label': f"来源：{code} · {now}", 'trace_id': trace_id,
                })
    return {"code": 0, "data": {"trace_id": trace_id, "results": results}}


@router.get("/calls")
async def list_calls(request: Request, trace_id: str = None, entity_id: str = None,
                     user: dict = Depends(_require_apikey)):
    sql = "SELECT * FROM integration_calls WHERE 1=1"
    args = []
    if trace_id:
        sql += " AND trace_id=?"; args.append(trace_id)
    if entity_id:
        sql += " AND entity_id=?"; args.append(entity_id)
    sql += " ORDER BY id DESC LIMIT 30"
    conn = database.get_connection()
    rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
    for row in rows:
        row['values'] = _loads(row.pop('value_json', '{}'), {})
    return {"code": 0, "data": rows}


def build_suggestions():
    """5 条差异规则，返回可直接回填的建议值与口径说明（供其它路由复用）。"""
    conn = database.get_connection()
    row = conn.execute(
        "SELECT value_json FROM integration_calls WHERE status='success' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    values = _loads(row['value_json'], {}) if row else {}
    # 与演示主体「郴州鑫盛电子有限公司」2025 年度草稿口径保持一致
    t1 = 5100.0
    t2_assets = 3250.0
    t2_debt = 1150.0
    s1 = 38
    own = {'营业总收入': 4780.0, '资产总额': 3180.0, '负债总额': 1220.0, '从业人数': 42, '社保参保人数': 38}
    items = [
        {'field': '营业总收入', 'code': 'VENDINC', 'source': '税务 T1', 'current': own['营业总收入'], 'suggested': t1,
         'diff': f"{round((t1 - own['营业总收入']) / own['营业总收入'] * 100, 1)}%", 'threshold': '±5%',
         'level': 'warn', 'advice': '差异超阈，请核实含税/不含税口径后确认', 'source_label': '税务 T1 · 2026-06-18'},
        {'field': '纳税总额', 'code': 'RATGRO', 'source': '税务 T3', 'current': 168.0, 'suggested': 175.0,
         'diff': '4.2%', 'threshold': '±30%', 'level': 'ok', 'advice': '与营收比值处于区间内', 'source_label': '税务 T3 · 2026-06-18'},
        {'field': '从业人数', 'code': 'EMPNUM', 'source': '社保 S1', 'current': own['从业人数'], 'suggested': s1,
         'diff': f"{round((s1 - own['从业人数']) / own['从业人数'] * 100, 1)}%", 'threshold': '±30%',
         'level': 'ok', 'advice': '社保仅作参考值，年报按实际用工人数填写', 'source_label': '社保 S1 · 2026-06-18'},
        {'field': '社保参保人数', 'source': '社保 S1', 'current': own['社保参保人数'], 'suggested': s1,
         'diff': '0.0%', 'threshold': '±30%', 'level': 'ok', 'advice': '建议沿用接口值并标注来源', 'source_label': '社保 S1 · 2026-06-18'},
        {'field': '资产总额', 'code': 'ASSGRO', 'source': '税务 T2', 'current': own['资产总额'], 'suggested': t2_assets,
         'diff': f"{round((t2_assets - own['资产总额']) / own['资产总额'] * 100, 1)}%", 'threshold': '±10%', 'level': 'ok',
         'advice': (t2_debt < t2_assets) and '资产负债结构正常' or '资产小于负债，请核实对外担保',
         'source_label': '税务 T2 · 2026-06-18'},
    ]
    return items


@router.get("/suggestions")
async def suggestions(request: Request, entity_id: str = None, user: dict = Depends(_require_apikey)):
    return {"code": 0, "data": {
        "entity_id": entity_id or 'DEMO-CZ-0001',
        "items": build_suggestions(),
        "note": "数据口径见附注",
    }}
