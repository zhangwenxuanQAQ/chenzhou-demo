"""六个扩展页的数据与内容生成 API。"""
import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request

import database
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/extensions", tags=["Extensions"])
_require_apikey = make_apikey_dependency()

PAGE_NAMES = {
    'intake': '数据归集与语义解析台',
    'anomaly': '异常识别与归因',
    'templates': '模板与规则版本治理',
    'content': '内容生成工作台',
    'analysis': '监管分析与任务分配',
    'bigscreen': '大屏智能可视化适配',
}


def _loads(value, default=None):
    try:
        return json.loads(value or '') if value else default
    except (TypeError, ValueError):
        return default


@router.get("/pages")
async def list_pages(request: Request, user: dict = Depends(_require_apikey)):
    return {"code": 0, "data": [{'key': k, 'name': v} for k, v in PAGE_NAMES.items()]}


@router.get("/{page}")
async def get_page(page: str, request: Request, user: dict = Depends(_require_apikey)):
    if page not in PAGE_NAMES:
        raise HTTPException(404, "扩展页不存在")
    conn = database.get_connection()
    rows = conn.execute(
        "SELECT * FROM extension_items WHERE page=? ORDER BY sort_order, id", (page,)
    ).fetchall()
    data = []
    for row in rows:
        item = dict(row)
        item['content'] = _loads(item.pop('content_json', '{}'), {})
        data.append(item)
    return {"code": 0, "data": {'page': page, 'name': PAGE_NAMES[page], 'items': data}}


@router.post("/generate")
async def generate_content(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    kind = body.get('kind') or 'enterprise'
    params = body.get('params') or {}
    templates = {
        'enterprise': (
            '未按时公示原因说明\n\n'
            '本单位（{entity}）因 {reason} 未能在规定期限内完成年度报告公示，现已于 {date} 完成补报。'
            '整改措施为：{measure}。本单位对填报信息真实性负责。'
        ),
        'supervision': (
            '核查通知书\n\n'
            '经 {department} 核查发现，{entity} 存在 {issue} 情形。请于 {date} 前完成整改，'
            '并将整改材料报送属地监管部门。逾期未整改的，将按有关规定处理。'
        ),
        'kb': (
            '问题：{question}\n\n答案：{answer}\n\n填报指引：{guide}\n\n来源：年报知识库草稿（待人工审核）'
        ),
    }
    if kind not in templates:
        raise HTTPException(400, "不支持的生成类型")
    text = templates[kind].format(
        entity=params.get('entity') or '郴州鑫盛电子有限公司',
        reason=params.get('reason') or '内部数据归集延迟',
        date=params.get('date') or (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d'),
        measure=params.get('measure') or '建立年报填报复核机制',
        department=params.get('department') or '北湖区市场监管部门',
        issue=params.get('issue') or '年报数据异常',
        question=params.get('question') or '年报截止到哪天',
        answer=params.get('answer') or '每年1月1日至6月30日报送上一年度年报（演示口径）。',
        guide=params.get('guide') or '进入年报列表，选择对应年度后按分组填写并提交。',
    )
    return {"code": 0, "data": {
        'kind': kind, 'text': text, 'status': '待人工审核',
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }}
