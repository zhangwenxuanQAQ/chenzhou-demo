"""
Authentication service - bcrypt password hashing, API key verification
"""
import os
import secrets
import sqlite3
from datetime import datetime
import hashlib
import base64

try:
    import bcrypt
except ImportError:
    bcrypt = None
    import logging
    logging.warning("bcrypt not available, falling back to salted+iterative SHA-256")

from database import get_connection, write_lock, init_db

# ---------------------------------------------------------------------------
# Password helpers: prefer bcrypt, fallback to salted+iterative SHA-256
# ---------------------------------------------------------------------------
_SHA256_ROUNDS = 101


def hash_password(password: str) -> str:
    if bcrypt is not None:
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    # Fallback: salted iterative SHA-256
    salt = base64.b64encode(os.urandom(16)).decode('ascii')
    h = hashlib.sha256((salt + password).encode('utf-8')).digest()
    for _ in range(_SHA256_ROUNDS - 1):
        h = hashlib.sha256(h + salt.encode('ascii')).digest()
    return '$sha256$' + salt + '$' + h.hex()


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    is_bcrypt = (
        password_hash.startswith('$2a') or
        password_hash.startswith('$2b') or
        password_hash.startswith('$2y')
    )
    is_sha256 = password_hash.startswith('$sha256$')
    if is_bcrypt:
        if bcrypt is None:
            return False
        try:
            return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
        except Exception:
            return False
    if is_sha256:
        try:
            parts = password_hash.split('$')
            salt = parts[2]
            stored_hex = parts[3]
            h = hashlib.sha256((salt + password).encode('utf-8')).digest()
            for _ in range(_SHA256_ROUNDS - 1):
                h = hashlib.sha256(h + salt.encode('ascii')).digest()
            return h.hex() == stored_hex
        except Exception:
            return False
    return False


def generate_api_key() -> str:
    """Generate a random API key."""
    return secrets.token_urlsafe(32)


def get_user_by_api_key(api_key: str):
    """Look up a user by their API key."""
    try:
        conn = get_connection()
        row = conn.execute(
            "SELECT * FROM users WHERE api_key = ? AND status = 'active'", (api_key,)
        ).fetchone()
        if row:
            result = dict(row)
            # Update last_used_at (best-effort: do not fail if api_keys row missing)
            try:
                with write_lock():
                    conn.execute(
                        "UPDATE api_keys SET last_used_at = ? WHERE api_key = ?",
                        (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), api_key)
                    )
                    conn.commit()
            except Exception:
                pass
            return result
        return None
    except Exception as e:
        import logging
        logging.warning(f"get_user_by_api_key failed: {e}")
        return None


def require_apikey(request, roles: tuple = None) -> dict:
    """FastAPI 公共依赖：从 X-API-Key 头部解析当前用户。

    - 头部缺失         -> 401 "缺少API Key"
    - key 无效/已删除  -> 401 "API Key无效或已过期"
    - roles 指定且 user.role 不在白名单 -> 403 "无权限操作"

    两种用法（推荐第 1 种，最简洁）：
        # 仅校验 key 有效，不限制角色
        user = Depends(require_apikey)

        # 限制角色白名单：
        from services.auth import make_apikey_dependency
        _dep = make_apikey_dependency(roles=('admin', 'agent_admin'))
        user = Depends(_dep)
    """
    from fastapi import HTTPException
    api_key = request.headers.get('X-API-Key', '')
    if not api_key:
        raise HTTPException(401, "缺少API Key")
    user = get_user_by_api_key(api_key)
    if not user:
        raise HTTPException(401, "API Key无效或已过期")
    if roles and user.get('role') not in roles:
        raise HTTPException(403, "无权限操作")
    return user


def make_apikey_dependency(roles: tuple = None):
    """绑定 roles 白名单，返回 FastAPI 可直接用于 Depends 的闭包。"""
    from fastapi import Request

    def _dep(request: Request):
        return require_apikey(request, roles=roles)

    _dep.__name__ = 'require_apikey_with_roles'
    _dep.__annotations__ = {'request': Request, 'return': dict}
    return _dep


def login(username: str, password: str):
    """Authenticate user with username and password."""
    init_db()
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if not row:
        return None
    user = dict(row)
    if not verify_password(password, user['password_hash']):
        return None
    # Update last_login (best-effort)
    try:
        with write_lock():
            conn.execute(
                "UPDATE users SET last_login = ? WHERE id = ?",
                (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), user['id'])
            )
            conn.commit()
    except Exception:
        pass
    # Return without password hash
    if 'password_hash' in user:
        del user['password_hash']
    # 菜单可见性 key 一并返回，前端无需额外请求
    from services import role_service
    try:
        user['menu_keys'] = role_service.get_user_menu_keys(user.get('role'))
    except Exception:
        user['menu_keys'] = []
    return user


def register(username: str, password: str, display_name: str = '',
             phone: str = '', email: str = '', user_type: str = 'enterprise') -> dict:
    """Register a new user."""
    init_db()
    conn = get_connection()
    # Check if user exists
    existing = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if existing:
        raise ValueError("用户名已存在")

    api_key = generate_api_key()
    password_hash = hash_password(password)
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    user_type = user_type if user_type in ('enterprise', 'personal') else 'enterprise'

    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, display_name, role, api_key, phone, email, status, user_type, created_at, updated_at) "
                "VALUES (?, ?, ?, 'user', ?, ?, ?, 'active', ?, ?, ?)",
                (username, password_hash, display_name, api_key, phone, email, user_type, now, now)
            )
            user_id = cur.lastrowid
            conn.execute(
                "INSERT INTO api_keys (user_id, key_name, api_key, created_at) VALUES (?, 'default', ?, ?)",
                (user_id, api_key, now)
            )

    user = {
        'id': user_id,
        'username': username,
        'display_name': display_name,
        'role': 'user',
        'api_key': api_key,
        'phone': phone,
        'email': email,
        'user_type': user_type
    }
    from services import role_service
    try:
        user['menu_keys'] = role_service.get_user_menu_keys('user')
    except Exception:
        user['menu_keys'] = []
    return user


def ensure_default_admin():
    """Ensure default admin user exists (from config.yaml)."""
    import config
    init_db()
    conn = get_connection()
    admin_cfg = config.default_admin()
    username = admin_cfg.get('username', 'admin')
    password = admin_cfg.get('password', '123456')
    display_name = admin_cfg.get('display_name', '系统管理员')
    role = admin_cfg.get('role', 'admin')
    existing = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if existing:
        return
    password_hash = hash_password(password)
    api_key = generate_api_key()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, display_name, role, api_key, phone, email, status, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, '', '', 'active', ?, ?)",
                (username, password_hash, display_name, role, api_key, now, now)
            )
            user_id = cur.lastrowid
            conn.execute(
                "INSERT INTO api_keys (user_id, key_name, api_key, created_at) VALUES (?, 'default', ?, ?)",
                (user_id, api_key, now)
            )
    import logging
    logging.info(f"Default admin user '{username}' created. API Key: {api_key}")


def create_api_key(user_id: int, key_name: str = 'default') -> str:
    """Create a new API key for a user."""
    conn = get_connection()
    api_key = generate_api_key()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with write_lock():
        with conn:
            conn.execute(
                "INSERT INTO api_keys (user_id, key_name, api_key, created_at) VALUES (?, ?, ?, ?)",
                (user_id, key_name, api_key, now)
            )
    return api_key
