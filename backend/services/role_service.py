"""
Role service — roles CRUD, menu authorization, and per-user menu list.

Menu registry is the single source of truth for all "可授权菜单".
- `admin` (超级管理员): sees every key in MENU_REGISTRY, no rows in role_menus.
- Any other role: visibility = role_menus rows for that role.
"""
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock
from database import (
    SYSTEM_ROLE_ADMIN as _ADMIN,
    SYSTEM_ROLE_USER as _USER,
    DEFAULT_USER_MENU_KEYS,
)

# (key, parent_group, label)  -- parent_group 仅用于前端展示分组合并，不影响授权
MENU_REGISTRY = [
    # 运营总览
    ('/',            '运营总览', '工作台'),
    ('/bigscreen',   '运营总览', '决策大屏'),
    # 场景体验
    ('/filling',     '场景体验', '智能填报'),
    ('/qa',          '场景体验', '智能问答'),
    ('/fusion',      '场景体验', '边问边填'),
    # 监管应用
    ('/supervision', '监管应用', '分级分类监管'),
    ('/reports',     '监管应用', '报告中心'),
    # 业务运营
    ('/forms',       '业务运营', '填报表单'),
    ('/bots',        '业务运营', '机器人'),
    # 智能体与模型
    ('/agents',      '智能体与模型', '智能体'),
    ('/models',      '智能体与模型', '模型库'),
    ('/kb',          '智能体与模型', '知识库'),
    # 扩展演示
    ('/ext/intake',    '扩展演示', '数据归集'),
    ('/ext/anomaly',   '扩展演示', '异常归因'),
    ('/ext/templates', '扩展演示', '模板治理'),
    ('/ext/content',   '扩展演示', '内容生成'),
    ('/ext/analysis',  '扩展演示', '监管分析'),
    # 系统管理
    ('/users',          '系统管理', '用户管理'),
    ('/roles',          '系统管理', '角色管理'),
    ('/system/logs',    '系统管理', '日志管理'),
    ('/system/config',  '系统管理', '参数配置'),
    ('/system/security','系统管理', '数据与安全'),
    # 用户画像
    ('/users/mine',  '用户画像', '我的信息'),
    ('/users/records', '用户画像', '历史填报'),
]

ALL_MENU_KEYS = [k for k, _, _ in MENU_REGISTRY]


def _now() -> str:
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def list_menu_tree() -> list:
    """按 parent group 聚合菜单清单，供前端 Tree 展示授权。
    返回: [{group, label, icon, children: [{key, label}]}]"""
    groups: dict = {}
    for key, parent, label in MENU_REGISTRY:
        groups.setdefault(parent, {'group': parent, 'label': parent, 'icon': '', 'children': []})
        groups[parent]['children'].append({'key': key, 'label': label})
    return list(groups.values())


def _fetch_roles() -> list:
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT r.id, r.name, r.description, r.is_system,
               (SELECT COUNT(*) FROM users u WHERE u.role = r.name) AS user_count
        FROM roles r
        ORDER BY r.is_system DESC, r.id ASC
        """
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        if d['name'] == _ADMIN[0]:
            # 超管默认全部菜单
            d['menu_keys'] = list(ALL_MENU_KEYS)
        else:
            keys = conn.execute(
                "SELECT menu_key FROM role_menus WHERE role_id = ? ORDER BY menu_key",
                (d['id'],)
            ).fetchall()
            d['menu_keys'] = [k['menu_key'] for k in keys]
        d['is_system'] = bool(d['is_system'])
        out.append(d)
    return out


def list_roles() -> list:
    return _fetch_roles()


def get_role(name: str) -> Optional[dict]:
    rows = [r for r in _fetch_roles() if r['name'] == name]
    return rows[0] if rows else None


def create_role(name: str, description: str = '', menu_keys=None) -> dict:
    name = (name or '').strip()
    if not name:
        raise ValueError('角色名不能为空')
    if name in (_ADMIN[0], _USER[0]):
        raise ValueError('这是系统内置角色名，不能创建')
    conn = get_connection()
    existing = conn.execute("SELECT id FROM roles WHERE name = ?", (name,)).fetchone()
    if existing:
        raise ValueError('角色已存在')
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO roles (name, description, is_system, created_at) "
                "VALUES (?, ?, 0, ?)",
                (name, description or '', _now())
            )
            role_id = cur.lastrowid
            _replace_role_menus(conn, role_id, menu_keys or [])
    return get_role(name)


def update_role(name: str, description: Optional[str] = None,
                menu_keys: Optional[list] = None) -> dict:
    conn = get_connection()
    row = conn.execute("SELECT id FROM roles WHERE name = ?", (name,)).fetchone()
    if not row:
        raise ValueError('角色不存在')
    role_id = row['id']
    with write_lock():
        with conn:
            if description is not None:
                conn.execute("UPDATE roles SET description = ? WHERE id = ?",
                             (description, role_id))
            if menu_keys is not None:
                if name == _ADMIN[0]:
                    # 超管不可限制菜单；为兼容传值，按其全集覆盖（或保留原有）
                    keys = list(ALL_MENU_KEYS) if not menu_keys else list(menu_keys)
                else:
                    keys = list(menu_keys)
                _replace_role_menus(conn, role_id, keys)
    return get_role(name)


def delete_role(name: str) -> None:
    if name in (_ADMIN[0], _USER[0]):
        raise ValueError('系统内置角色不可删除')
    conn = get_connection()
    row = conn.execute("SELECT id FROM roles WHERE name = ?", (name,)).fetchone()
    if not row:
        return  # idempotent
    role_id = row['id']
    bound = conn.execute("SELECT COUNT(*) AS c FROM users WHERE role = ?",
                         (name,)).fetchone()['c']
    if bound > 0:
        raise ValueError(f'该角色还有 {bound} 个用户绑定，无法删除')
    with write_lock():
        with conn:
            conn.execute("DELETE FROM role_menus WHERE role_id = ?", (role_id,))
            conn.execute("DELETE FROM roles WHERE id = ?", (role_id,))


def _replace_role_menus(conn, role_id: int, keys: list):
    """原子替换 role_menus 行。keys 只保留 MENU_REGISTRY 里有的 key。"""
    valid = set(ALL_MENU_KEYS)
    normalized = [k for k in keys if k in valid]
    conn.execute("DELETE FROM role_menus WHERE role_id = ?", (role_id,))
    if normalized:
        conn.executemany(
            "INSERT OR IGNORE INTO role_menus (role_id, menu_key) VALUES (?, ?)",
            [(role_id, k) for k in normalized]
        )


def get_user_menu_keys(role_name: Optional[str]) -> list:
    """根据角色返回可见菜单 key 列表。admin 返回全量。"""
    if role_name == _ADMIN[0]:
        return list(ALL_MENU_KEYS)
    name = (role_name or _USER[0]).strip()
    conn = get_connection()
    row = conn.execute("SELECT id FROM roles WHERE name = ?", (name,)).fetchone()
    if not row:
        # 未知角色：回落到默认普通用户菜单
        return [k for k in ALL_MENU_KEYS
                if k in DEFAULT_USER_MENU_KEYS]
    keys = conn.execute(
        "SELECT menu_key FROM role_menus WHERE role_id = ? ORDER BY menu_key",
        (row['id'],)
    ).fetchall()
    visible = [k['menu_key'] for k in keys]
    # 工作台 `/` 永远可见（Pin tab）
    if '/' not in visible:
        visible = ['/', *visible]
    return visible
