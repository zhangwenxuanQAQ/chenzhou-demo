"""
SQLite database module - thread-local connections
"""
import os
import sqlite3
import threading
from pathlib import Path

import config

# Derived from config.yaml
DATA_DIR = config.data_dir()
DB_PATH = config.db_path()

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Thread-local storage
_thread_local = threading.local()
_write_lock = threading.Lock()
_init_lock = threading.Lock()
_db_initialized = False


def get_connection() -> sqlite3.Connection:
    """Get a thread-local SQLite connection."""
    conn = getattr(_thread_local, 'conn', None)
    if conn is None:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        _thread_local.conn = conn
    return conn


def write_lock():
    """Acquire the global write lock."""
    return _write_lock


def init_db():
    """Initialize database schema."""
    global _db_initialized
    if _db_initialized:
        return
    with _init_lock:
        if _db_initialized:
            return
    conn = get_connection()
    with conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
    _db_initialized = True


def _migrate(conn: sqlite3.Connection):
    """轻量级 schema 迁移：补全缺失的表/列"""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(agents)").fetchall()}
    if 'agent_name' not in cols:
        conn.execute("ALTER TABLE agents ADD COLUMN agent_name TEXT")
        conn.execute("UPDATE agents SET agent_name = name WHERE agent_name IS NULL")

    mcols = {r[1] for r in conn.execute("PRAGMA table_info(llm_models)").fetchall()}
    if 'model_type' not in mcols:
        conn.execute("ALTER TABLE llm_models ADD COLUMN model_type TEXT NOT NULL DEFAULT 'text'")
    # 模型库扩展字段
    if 'display_name' not in mcols:
        conn.execute("ALTER TABLE llm_models ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
        conn.execute("UPDATE llm_models SET display_name = name WHERE display_name IS NULL OR display_name = ''")
    if 'support_image' not in mcols:
        conn.execute("ALTER TABLE llm_models ADD COLUMN support_image INTEGER NOT NULL DEFAULT 0")
    if 'enable_deep_thinking' not in mcols:
        conn.execute("ALTER TABLE llm_models ADD COLUMN enable_deep_thinking INTEGER NOT NULL DEFAULT 0")
    if 'connection_status' not in mcols:
        conn.execute("ALTER TABLE llm_models ADD COLUMN connection_status INTEGER DEFAULT 0")
    if 'is_default' not in mcols:
        conn.execute("ALTER TABLE llm_models ADD COLUMN is_default INTEGER NOT NULL DEFAULT 0")
        # 默认第一行为默认
        conn.execute(
            "UPDATE llm_models SET is_default = 1 WHERE id = (SELECT MIN(id) FROM llm_models)"
        )

    # 旧库补列：bots.description
    try:
        bcols = [r[1] for r in conn.execute("PRAGMA table_info(bots)").fetchall()]
        if bcols and 'description' not in bcols:
            conn.execute("ALTER TABLE bots ADD COLUMN description TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    # 补建 agent_config_history 表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_config_history (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_name      TEXT NOT NULL,
            version_label   TEXT DEFAULT '',
            note            TEXT DEFAULT '',
            content         TEXT NOT NULL,
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_agent_config_history_agent
            ON agent_config_history (agent_name, id DESC)
    """)

    # form_items 扩展：默认值 + 父项（步骤条包含的信息项）
    ficols = {r[1] for r in conn.execute("PRAGMA table_info(form_items)").fetchall()}
    if ficols:
        if 'default_value' not in ficols:
            conn.execute("ALTER TABLE form_items ADD COLUMN default_value TEXT DEFAULT ''")
        if 'parent_id' not in ficols:
            conn.execute("ALTER TABLE form_items ADD COLUMN parent_id INTEGER DEFAULT NULL")

    # bots 扩展：补充描述和欢迎语
    bcols = {r[1] for r in conn.execute("PRAGMA table_info(bots)").fetchall()}
    if bcols:
        if 'description' not in bcols:
            conn.execute("ALTER TABLE bots ADD COLUMN description TEXT DEFAULT ''")
            bcols.add('description')
        if 'welcome_message' not in bcols:
            conn.execute("ALTER TABLE bots ADD COLUMN welcome_message TEXT DEFAULT ''")
            bcols.add('welcome_message')

    # bots.agent_id 从 INTEGER（外键 id）迁移到 TEXT（hermes profile name）
    if 'agent_id' in bcols:
        agent_id_col = next((r for r in conn.execute("PRAGMA table_info(bots)").fetchall() if r[1] == 'agent_id'), None)
        if agent_id_col and 'INT' in (agent_id_col[2] or '').upper():
            conn.execute("ALTER TABLE bots RENAME TO _bots_bak")
            conn.execute("""
                CREATE TABLE bots (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    name            TEXT NOT NULL,
                    agent_id        TEXT,
                    model_id        INTEGER,
                    description     TEXT DEFAULT '',
                    config_json     TEXT DEFAULT '{}',
                    greeting        TEXT DEFAULT '',
                    welcome_message TEXT DEFAULT '',
                    is_published    INTEGER DEFAULT 0,
                    created_at      TEXT,
                    updated_at      TEXT
                )
            """)
            # 迁移数据：动态读取旧表列
            bak_cols = [r[1] for r in conn.execute("PRAGMA table_info(_bots_bak)").fetchall()]
            for row in conn.execute("SELECT * FROM _bots_bak").fetchall():
                d = dict(zip(bak_cols, row))
                old_aid = d.get('agent_id')
                new_aid = ''
                if old_aid is not None:
                    arow = conn.execute("SELECT name FROM agents WHERE id = ?", (old_aid,)).fetchone()
                    new_aid = arow[0] if arow else str(old_aid)
                conn.execute(
                    "INSERT INTO bots (id, name, agent_id, model_id, description, config_json, greeting, welcome_message, is_published, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (d.get('id'), d.get('name'), new_aid, d.get('model_id'),
                     d.get('description', ''), d.get('config_json', '{}'),
                     d.get('greeting', ''), d.get('welcome_message', ''),
                     d.get('is_published', 0), d.get('created_at'), d.get('updated_at')),
                )
            conn.execute("DROP TABLE _bots_bak")

    _fix_chat_sessions_fk_to_bots(conn)

    # chat_sessions 旧库补列：metadata_json（chat_service 会读写该字段，缺列会导致 save_session_bindings 抛错被吞）
    cscols = {r[1] for r in conn.execute("PRAGMA table_info(chat_sessions)").fetchall()}
    if cscols and 'metadata_json' not in cscols:
        conn.execute("ALTER TABLE chat_sessions ADD COLUMN metadata_json TEXT DEFAULT '{}'")


def _fix_chat_sessions_fk_to_bots(conn: sqlite3.Connection):
    """历史迁移遗留：`bots` 表迁移过程中 `RENAME TO _bots_bak` 时，已存在的
    `chat_sessions.bot_id REFERENCES bots(id)` 被 SQLite 持久化为
    `REFERENCES "_bots_bak"(id)`，而 `_bots_bak` 随后被 drop。
    在 foreign_keys=ON 下，INSERT/UPDATE chat_sessions 时 SQLite 引擎校验外键会
    报 `no such table: main._bots_bak`。这里幂等地重建 chat_sessions 表，把外键指回 bots。
    """
    sql_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='chat_sessions'"
    ).fetchone()
    if not sql_row:
        return
    ddl = (sql_row[0] or '').lower()
    # 幂等：未命中残留外键则跳过
    if '_bots_bak' not in ddl:
        return
    # 重建：原样保留现有列/数据，仅修正外键
    cols = [r[1] for r in conn.execute("PRAGMA table_info(chat_sessions)").fetchall()]
    col_list = ', '.join(cols)
    conn.execute("ALTER TABLE chat_sessions RENAME TO _chat_sessions_bak")
    conn.execute(f"""
        CREATE TABLE chat_sessions (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            bot_id          INTEGER REFERENCES bots(id),
            form_record_id  INTEGER REFERENCES form_records(id),
            title           TEXT DEFAULT '新对话',
            created_at      TEXT DEFAULT (datetime('now','localtime')),
            last_message_at TEXT DEFAULT (datetime('now','localtime')),
            metadata_json   TEXT DEFAULT '{{}}'
        )
    """)
    conn.execute(f"INSERT INTO chat_sessions ({col_list}) SELECT {col_list} FROM _chat_sessions_bak")
    conn.execute("DROP TABLE _chat_sessions_bak")


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    display_name    TEXT DEFAULT '',
    role            TEXT DEFAULT 'user',
    api_key         TEXT NOT NULL UNIQUE,
    phone           TEXT DEFAULT '',
    email           TEXT DEFAULT '',
    status          TEXT DEFAULT 'active',
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime')),
    last_login      TEXT
);

CREATE TABLE IF NOT EXISTS api_keys (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    key_name        TEXT DEFAULT 'default',
    api_key         TEXT NOT NULL UNIQUE,
    is_active       INTEGER DEFAULT 1,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    last_used_at    TEXT
);

CREATE TABLE IF NOT EXISTS llm_models (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    display_name    TEXT NOT NULL DEFAULT '',
    version         TEXT DEFAULT '',
    model_type      TEXT DEFAULT 'text',
    provider        TEXT DEFAULT '',
    model_id        TEXT DEFAULT '',
    base_url        TEXT DEFAULT '',
    api_key         TEXT DEFAULT '',
    params_json     TEXT DEFAULT '{}',
    description     TEXT DEFAULT '',
    support_image   INTEGER NOT NULL DEFAULT 0,
    enable_deep_thinking INTEGER NOT NULL DEFAULT 0,
    connection_status INTEGER DEFAULT 0,
    is_default      INTEGER NOT NULL DEFAULT 0,
    is_active       INTEGER DEFAULT 1,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS agents (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    agent_name      TEXT,
    model_id        INTEGER REFERENCES llm_models(id),
    system_prompt   TEXT DEFAULT '',
    description     TEXT DEFAULT '',
    tools_json      TEXT DEFAULT '[]',
    config_json     TEXT DEFAULT '{}',
    status          TEXT DEFAULT 'active',
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS bots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    agent_id        TEXT,
    model_id        INTEGER REFERENCES llm_models(id),
    description     TEXT DEFAULT '',
    config_json     TEXT DEFAULT '{}',
    greeting        TEXT DEFAULT '',
    welcome_message TEXT DEFAULT '',
    is_published    INTEGER DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS form_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    code            TEXT NOT NULL UNIQUE,
    field_type      TEXT DEFAULT 'text',
    required        INTEGER DEFAULT 0,
    placeholder     TEXT DEFAULT '',
    default_value   TEXT DEFAULT '',
    options_json    TEXT DEFAULT '[]',
    category        TEXT DEFAULT '基础信息',
    verification    TEXT DEFAULT '',
    description     TEXT DEFAULT '',
    parent_id       INTEGER DEFAULT NULL,
    is_active       INTEGER DEFAULT 1,
    sort_order      INTEGER DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS form_templates (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    category        TEXT DEFAULT '年度报告',
    entity_type     TEXT DEFAULT '企业',
    description     TEXT DEFAULT '',
    is_published    INTEGER DEFAULT 0,
    current_version TEXT DEFAULT 'v1.0',
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS form_template_versions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    template_id     INTEGER NOT NULL REFERENCES form_templates(id) ON DELETE CASCADE,
    version         TEXT NOT NULL,
    fields_json     TEXT DEFAULT '[]',
    layout_json     TEXT DEFAULT '{}',
    linkage_json    TEXT DEFAULT '[]',
    is_published    INTEGER DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS form_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    template_id     INTEGER NOT NULL REFERENCES form_templates(id) ON DELETE CASCADE,
    data_json       TEXT DEFAULT '{}',
    status          TEXT DEFAULT 'draft',
    progress        INTEGER DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    bot_id          INTEGER REFERENCES bots(id),
    form_record_id  INTEGER REFERENCES form_records(id),
    title           TEXT DEFAULT '新对话',
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    last_message_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role            TEXT NOT NULL,
    content         TEXT DEFAULT '',
    file_id         TEXT DEFAULT '',
    metadata_json   TEXT DEFAULT '{}',
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS kb_documents (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    file_path       TEXT DEFAULT '',
    file_type       TEXT DEFAULT 'text',
    category        TEXT DEFAULT '年报知识',
    content_preview TEXT DEFAULT '',
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER,
    user_name       TEXT DEFAULT '',
    action          TEXT NOT NULL,
    resource        TEXT DEFAULT '',
    detail          TEXT DEFAULT '',
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS agent_config_history (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_name      TEXT NOT NULL,
    version_label   TEXT DEFAULT '',
    note            TEXT DEFAULT '',
    content         TEXT NOT NULL,
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_agent_config_history_agent
    ON agent_config_history (agent_name, id DESC);
"""
