"""
User service - CRUD operations for users
"""
import json
import sqlite3
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock, init_db
from services.auth import hash_password


_USER_FIELDS = (
    "id, username, display_name, role, api_key, phone, email, status, "
    "user_type, gender, company_name, address, id_card_no, occupation, "
    "unified_credit_code, legal_person, registered_capital, company_type, "
    "business_scope, established_date, business_phone, business_address, "
    "custom_fields, "
    "created_at, updated_at, last_login"
)


def _to_user_dict(row: sqlite3.Row) -> dict:
    """把 sqlite Row 转 dict，并把 custom_fields 字符串解码成对象。"""
    d = dict(row)
    try:
        d['custom_fields'] = json.loads(d.get('custom_fields') or '{}') or {}
    except (TypeError, ValueError):
        d['custom_fields'] = {}
    return d

# 个人账号字段
PERSONAL_FIELDS = [
    'display_name', 'phone', 'email', 'gender', 'company_name',
    'address', 'id_card_no', 'occupation', 'status',
]
# 企业账号字段
ENTERPRISE_FIELDS = [
    'display_name', 'phone', 'email', 'status',
    'unified_credit_code', 'legal_person', 'registered_capital',
    'company_type', 'business_scope', 'established_date',
    'business_phone', 'business_address',
]
# 共同字段（任何类型都可改）
COMMON_FIELDS = ['display_name', 'phone', 'email', 'status', 'user_type']


def _all_profile_fields(user_type: str):
    """根据 user_type 返回允许的 profile 字段。"""
    if user_type == 'personal':
        base = list(PERSONAL_FIELDS)
    elif user_type == 'enterprise':
        base = list(ENTERPRISE_FIELDS)
    else:
        base = list(PERSONAL_FIELDS) + [
            f for f in ENTERPRISE_FIELDS if f not in PERSONAL_FIELDS
        ]
    base = list(dict.fromkeys(base + COMMON_FIELDS))  # 去重保序
    return base


def list_users() -> list:
    """List all users (without password hash)."""
    init_db()
    conn = get_connection()
    rows = conn.execute(
        f"SELECT {_USER_FIELDS} FROM users ORDER BY id"
    ).fetchall()
    return [_to_user_dict(r) for r in rows]


def get_user(user_id: int) -> Optional[dict]:
    """Get a single user by ID."""
    conn = get_connection()
    row = conn.execute(
        f"SELECT {_USER_FIELDS} FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    return _to_user_dict(row) if row else None


def lookup_account_by_credit_code(credit_code: str) -> Optional[dict]:
    """按统一社会信用代码 / 注册号查询登录页可自动带回的账户资料。

    供「联络员登录 / 经营者登录」在尚未登录时调用，因此：
    - 只返回登录表单需要的白名单字段，绝不返回 api_key、password_hash、role、
      status、用户 id 等凭据或权限信息；
    - 证件号仅用于演示环境的自动填充（数据均为构造的演示数据），生产环境
      应改为脱敏值或要求二次校验后再下发；
    - 注册号存于 custom_fields.regNo，用 Python 侧比对以兼容未编译 JSON1 的
      SQLite，用户量很小不会造成性能问题。
    """
    code = str(credit_code or '').strip().upper()
    if not code:
        return None
    conn = get_connection()
    base = f"SELECT {_USER_FIELDS} FROM users WHERE status = 'active' "
    # 1) 样本主体账号：username 本身就是统一社会信用代码（与演示登录取账号一致）
    rows = conn.execute(base + "AND UPPER(username) = ? ORDER BY id", (code,)).fetchall()
    # 2) 企业资料里登记的统一社会信用代码
    if not rows:
        rows = conn.execute(
            base + "AND UPPER(COALESCE(unified_credit_code, '')) = ? ORDER BY id", (code,)
        ).fetchall()
    row = rows[0] if rows else None
    # 3) 注册号：存于 custom_fields.regNo，用 Python 侧比对以兼容未编译 JSON1 的
    #    SQLite；同一信用代码若存在多套演示账号，优先取 username==信用代码的主体账号。
    if row is None:
        preferred = fallback = None
        for candidate in conn.execute(base + "ORDER BY id").fetchall():
            raw = candidate['custom_fields'] if 'custom_fields' in candidate.keys() else '{}'
            try:
                custom = json.loads(raw or '{}') or {}
            except (TypeError, ValueError):
                custom = {}
            if str(custom.get('regNo') or '').strip().upper() != code:
                continue
            if str(candidate['username'] or '') == str(candidate['unified_credit_code'] or ''):
                preferred = preferred or candidate
            else:
                fallback = fallback or candidate
        row = preferred or fallback
    if row is None:
        return None

    u = _to_user_dict(row)
    custom = u.get('custom_fields') or {}
    if not isinstance(custom, dict):
        custom = {}
    return {
        'username': u.get('username') or '',
        'unified_credit_code': u.get('unified_credit_code') or '',
        'reg_no': str(custom.get('regNo') or ''),
        'company_name': u.get('display_name') or u.get('company_name') or '',
        'legal_person': u.get('legal_person') or '',
        'liaison_name': str(custom.get('liaisonName') or u.get('legal_person') or ''),
        'liaison_phone': u.get('phone') or '',
        'liaison_id_no': str(custom.get('liaisonIdNo') or ''),
        'operator_id_no': str(custom.get('operatorIdNo') or u.get('id_card_no') or ''),
        'company_type': u.get('company_type') or '',
        'company_type_key': str(custom.get('companyTypeKey') or ''),
        'business_phone': u.get('business_phone') or '',
        'business_address': u.get('business_address') or '',
        'email': u.get('email') or '',
    }


def update_user(user_id: int, data: dict) -> dict:
    """Update a user's fields. 根据 user_type 自动选择字段集合。

    - custom_fields（dict）会被合并进已有键值，而不是整体覆盖
    - 其余字段按 user_type 选择可改集合
    """
    conn = get_connection()
    cur = conn.execute(
        "SELECT user_type, custom_fields FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if not cur:
        return get_user(user_id)
    old_type = (cur['user_type'] or 'enterprise')
    # 若请求中带了新的 user_type（必须是合法值），用它来收集字段
    req_type = data.get('user_type') if isinstance(data, dict) else None
    new_type = req_type if req_type in ('enterprise', 'personal') else old_type
    allow = set(_all_profile_fields(new_type)) | {'user_type', 'custom_fields'}
    updates = {}
    existing_custom = {}
    try:
        existing_custom = json.loads(cur['custom_fields'] or '{}') or {}
    except (TypeError, ValueError):
        existing_custom = {}
    if isinstance(data, dict):
        for k in allow:
            if k == 'custom_fields':
                v = data.get('custom_fields')
                if isinstance(v, dict):
                    merged = dict(existing_custom)
                    merged.update(v)
                    # key 为 None / '' 的键清掉
                    merged = {kk: vv for kk, vv in merged.items() if kk}
                    updates['custom_fields'] = json.dumps(merged, ensure_ascii=False)
            elif k in data:
                updates[k] = data[k]
    if not updates:
        return get_user(user_id)
    updates['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [user_id]
    with write_lock():
        with conn:
            conn.execute(f"UPDATE users SET {clause} WHERE id = ?", values)
    return get_user(user_id)


def update_password(user_id: int, old_password: str, new_password: str, api_key: str) -> bool:
    """Update a user's password (verify old first)."""
    from services.auth import verify_password
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ? AND api_key = ?", (user_id, api_key)).fetchone()
    if not row:
        return False
    if not verify_password(old_password, row['password_hash']):
        return False
    new_hash = hash_password(new_password)
    with write_lock():
        with conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (new_hash, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), user_id)
            )
    return True


def set_user_status(user_id: int, status: str) -> dict:
    """Enable/disable a user."""
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute("UPDATE users SET status = ?, updated_at = ? WHERE id = ?", (status, now, user_id))
    return get_user(user_id)


def regenerate_api_key(user_id: int) -> str:
    """Regenerate API key for a user."""
    import secrets
    conn = get_connection()
    new_key = secrets.token_urlsafe(32)
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute("UPDATE users SET api_key = ? WHERE id = ?", (new_key, user_id))
            conn.execute(
                "INSERT INTO api_keys (user_id, key_name, api_key, created_at) VALUES (?, 'regenerated', ?, ?)",
                (user_id, new_key, now)
            )
    return new_key
