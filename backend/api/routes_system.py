"""系统管理补充接口：日志管理 / 参数配置 / 数据分级分类与安全管控。"""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request

import database
from services.auth import make_apikey_dependency

router = APIRouter(prefix="/api/system", tags=["System"])
_require_apikey = make_apikey_dependency()

LOG_TYPES = ['登录日志', '操作日志', '审计日志']
LOG_MODULES = ['登录认证', '年报填报', '智能问答', '知识库', '智能体', '模型库',
               '监管核查', '报告生成', '系统配置', '数据共享']


def _write_log(conn, user, action, resource, detail, log_type='审计日志', module='系统配置', result='成功'):
    conn.execute(
        "INSERT INTO audit_logs (user_name, action, resource, detail, log_type, module, client_ip, result, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (user.get('display_name') or user.get('username') or 'admin', action, resource, detail,
         log_type, module, '10.210.6.31', result, datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
    )


@router.get("/logs")
async def list_logs(request: Request, log_type: str = '', module: str = '',
                    result: str = '', keyword: str = '', limit: int = 60,
                    user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    sql = "SELECT * FROM audit_logs WHERE 1=1"
    args = []
    if log_type:
        sql += " AND log_type=?"
        args.append(log_type)
    if module:
        sql += " AND module=?"
        args.append(module)
    if result:
        sql += " AND result=?"
        args.append(result)
    if keyword:
        sql += " AND (action LIKE ? OR resource LIKE ? OR detail LIKE ? OR user_name LIKE ?)"
        args += [f"%{keyword}%"] * 4
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(max(1, min(limit, 200)))
    rows = [dict(r) for r in conn.execute(sql, args).fetchall()]

    by_type = [dict(r) for r in conn.execute(
        "SELECT log_type AS name, COUNT(*) AS c FROM audit_logs GROUP BY log_type").fetchall()]
    by_module = [dict(r) for r in conn.execute(
        "SELECT module AS name, COUNT(*) AS c FROM audit_logs WHERE module<>'' GROUP BY module ORDER BY c DESC").fetchall()]
    failed = conn.execute("SELECT COUNT(*) AS c FROM audit_logs WHERE result='失败'").fetchone()['c']
    today = datetime.now().strftime('%Y-%m-%d')
    today_count = conn.execute(
        "SELECT COUNT(*) AS c FROM audit_logs WHERE substr(created_at,1,10)=?", (today,)).fetchone()['c']
    return {'code': 0, 'data': {
        'list': rows,
        'summary': {'total': sum(x['c'] for x in by_type), 'failed': failed,
                    'today': today_count, 'types': by_type, 'modules': by_module},
        'options': {'types': LOG_TYPES, 'modules': LOG_MODULES, 'results': ['成功', '失败']},
        'note': '数据口径见附注',
    }}


@router.get("/params")
async def list_params(request: Request, user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM system_params ORDER BY scope, id").fetchall()]
    scopes = []
    for row in rows:
        if row['scope'] not in scopes:
            scopes.append(row['scope'])
    return {'code': 0, 'data': {'list': rows, 'scopes': scopes, 'note': '数据口径见附注'}}


@router.put("/params/{key}")
async def update_param(key: str, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    value = body.get('value')
    if value is None:
        raise HTTPException(400, '参数值不能为空')
    conn = database.get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with database.write_lock():
        with conn:
            row = conn.execute("SELECT * FROM system_params WHERE key=?", (key,)).fetchone()
            if not row:
                raise HTTPException(404, '参数不存在')
            conn.execute("UPDATE system_params SET value=?, updated_by=?, updated_at=? WHERE key=?",
                         (str(value), user.get('display_name') or user.get('username') or 'admin', now, key))
            _write_log(conn, user, '修改参数', key, f'参数由 {row["value"]} 调整为 {value}', '审计日志', '系统配置')
    return {'code': 0, 'data': {'key': key, 'value': value}}


SECURITY_FIELDS = [
    ('统一社会信用代码', '公开', 'L1', '可对外公示', '否'),
    ('企业名称 / 注册地址', '公开', 'L1', '可对外公示', '否'),
    ('法定代表人姓名', '内部', 'L2', '脱敏展示（张*明）', '是'),
    ('联系电话 / 手机号', '敏感', 'L3', '中间四位掩码', '是'),
    ('身份证号码', '敏感', 'L3', '仅保留前 1 后 1 位', '是'),
    ('参保人数 / 缴费基数', '内部', 'L2', '仅监管端可见', '否'),
    ('纳税总额', '敏感', 'L3', '分级授权、按需共享', '是'),
    ('银行账户信息', '敏感', 'L4', '禁止出库、仅校验比对', '是'),
]

SECURITY_POLICIES = [
    ('数据分级分类', '按 L1 公开 / L2 内部 / L3 敏感 / L4 核心 四级分类，字段级打标 268 项', '已启用'),
    ('脱敏与水印', '手机号、身份证、法定代表人姓名按角色脱敏，导出文件带水印与操作人', '已启用'),
    ('共享授权', '跨部门共享按"最小必要 + 用途绑定"授权，授权单可撤销、可追溯', '已启用'),
    ('AI 应用安全', '提示词防注入、敏感字段不出域、回答附引用来源、越权工具调用拦截', '已启用'),
    ('日志审计', '登录/操作/审计三类日志留存 180 天，支持按人、按资源追溯', '已启用'),
]


@router.get("/data-security")
async def data_security(request: Request, user: dict = Depends(_require_apikey)):
    conn = database.get_connection()
    share = [
        {'dept': '市税务局', 'scope': '增值税销售额、纳税总额', 'purpose': '年报预填与差异比对',
         'mode': '接口按需', 'status': '生效中', 'expire': '2027-06-30'},
        {'dept': '市人社局', 'scope': '参保人数、缴费基数', 'purpose': '年报预填与异常核验',
         'mode': '接口按需', 'status': '生效中', 'expire': '2027-06-30'},
        {'dept': '市统计局', 'scope': '统计名录库', 'purpose': '主体底数比对',
         'mode': '批量同步', 'status': '生效中', 'expire': '2026-12-31'},
        {'dept': '长沙海关郴州办', 'scope': '进出口企业备案', 'purpose': '外贸主体核验',
         'mode': '接口按需', 'status': '待续签', 'expire': '2026-11-30'},
    ]
    audit_recent = [dict(r) for r in conn.execute(
        "SELECT user_name, action, resource, result, created_at FROM audit_logs "
        "WHERE log_type='审计日志' ORDER BY id DESC LIMIT 5").fetchall()]
    return {'code': 0, 'data': {
        'fields': [{'name': f[0], 'level': f[2], 'sensitivity': f[1], 'rule': f[3],
                    'masked': f[4] == '是'} for f in SECURITY_FIELDS],
        'policies': [{'name': p[0], 'detail': p[1], 'status': p[2]} for p in SECURITY_POLICIES],
        'share': share,
        'auditRecent': audit_recent,
        'summary': {'fields': 268, 'level3': 96, 'level4': 24, 'shareActive': 3,
                    'injectionBlocked': 17, 'overreachBlocked': 6},
        'note': '数据口径见附注',
    }}
