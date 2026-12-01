"""
SQLite database module - thread-local connections
"""
import os
import sqlite3
import threading
from pathlib import Path

import config

# Project root (kept here for legacy callers that use database.PROJECT_ROOT)
PROJECT_ROOT = config.PROJECT_ROOT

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
        conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA synchronous=NORMAL")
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


# 内置角色（值即 roles.name，也是 users.role 合法值）-- 只保留这两个内置角色
SYSTEM_ROLE_ADMIN = ('admin', '超级管理员')
SYSTEM_ROLE_USER = ('user', '普通用户')
DEFAULT_USER_MENU_KEYS = frozenset({'/', '/qa', '/users/mine', '/users/records'})


def _seed_default_roles(conn: sqlite3.Connection):
    """幂等地初始化 roles / role_menus，并把旧角色收敛成 'user'。"""
    existing = conn.execute("SELECT name FROM roles").fetchall()
    existing_names = {r['name'] for r in existing}
    rows_to_insert = []
    for name, label in (SYSTEM_ROLE_ADMIN, SYSTEM_ROLE_USER):
        if name not in existing_names:
            rows_to_insert.append((name, label))
    if rows_to_insert:
        conn.executemany(
            "INSERT INTO roles (name, description, is_system) VALUES (?, ?, 1)",
            rows_to_insert
        )
    # 用户角色默认菜单：admin 隐式全部，不写 role_menus
    cur_user_role = conn.execute(
        "SELECT id FROM roles WHERE name = ?", (SYSTEM_ROLE_USER[0],)
    ).fetchone()
    if cur_user_role:
        user_role_id = cur_user_role['id']
        already = conn.execute(
            "SELECT COUNT(*) AS c FROM role_menus WHERE role_id = ?", (user_role_id,)
        ).fetchone()['c']
        if already == 0:
            conn.executemany(
                "INSERT OR IGNORE INTO role_menus (role_id, menu_key) VALUES (?, ?)",
                [(user_role_id, key) for key in DEFAULT_USER_MENU_KEYS]
            )
    # 收敛旧角色：除 admin / user 外全部置 user
    conn.execute(
        "UPDATE users SET role = 'user' WHERE role NOT IN ('admin', 'user')"
    )


def _migrate(conn: sqlite3.Connection):
    """轻量级 schema 迁移：补全缺失的表/列"""
    # 提前工作区 schemas defined inside _ensure_extra_tables
    _ensure_extra_tables(conn)
    _seed_default_roles(conn)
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

    # form_items 扩展：默认值 + 父项（步骤条包含的信息项）+ 模板归属
    ficols = {r[1] for r in conn.execute("PRAGMA table_info(form_items)").fetchall()}
    if ficols:
        if 'default_value' not in ficols:
            conn.execute("ALTER TABLE form_items ADD COLUMN default_value TEXT DEFAULT ''")
        if 'parent_id' not in ficols:
            conn.execute("ALTER TABLE form_items ADD COLUMN parent_id INTEGER DEFAULT NULL")
        if 'template_id' not in ficols:
            conn.execute("ALTER TABLE form_items ADD COLUMN template_id INTEGER DEFAULT NULL")
            # 存量信息项全部挂到第一个表单
            first_tmpl = conn.execute("SELECT MIN(id) FROM form_templates").fetchone()
            if first_tmpl and first_tmpl[0]:
                conn.execute("UPDATE form_items SET template_id = ? WHERE template_id IS NULL",
                             (first_tmpl[0],))
        if 'validation_rule' not in ficols:
            conn.execute("ALTER TABLE form_items ADD COLUMN validation_rule TEXT DEFAULT ''")
        if 'publicity' not in ficols:
            # 信息项级「是否公示」：公示 / 不公示 / 自行选择，默认公示
            conn.execute("ALTER TABLE form_items ADD COLUMN publicity TEXT DEFAULT '公示'")
            conn.execute("UPDATE form_items SET publicity='公示' "
                         "WHERE publicity IS NULL OR publicity=''")

    # annual_reports 扩展：关联智能填报表记录（供报告助手聊天使用）
    arcols = {r[1] for r in conn.execute("PRAGMA table_info(annual_reports)").fetchall()}
    if arcols and 'record_id' not in arcols:
        conn.execute("ALTER TABLE annual_reports ADD COLUMN record_id INTEGER DEFAULT NULL")
        arcols.add('record_id')
    # 关联「智能填报」流程（filling_flows），演示端报告与后端智能填报列表一一对应
    if arcols and 'flow_id' not in arcols:
        conn.execute("ALTER TABLE annual_reports ADD COLUMN flow_id INTEGER DEFAULT NULL")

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
    _fix_chat_messages_fk(conn)

    # chat_sessions 旧库补列：metadata_json（chat_service 会读写该字段，缺列会导致 save_session_bindings 抛错被吞）
    cscols = {r[1] for r in conn.execute("PRAGMA table_info(chat_sessions)").fetchall()}
    if cscols and 'metadata_json' not in cscols:
        conn.execute("ALTER TABLE chat_sessions ADD COLUMN metadata_json TEXT DEFAULT '{}'")

    # audit_logs 旧库补列：日志类型 / 模块 / 来源 IP / 结果（后台「日志管理」按此筛选）
    acols = {r[1] for r in conn.execute("PRAGMA table_info(audit_logs)").fetchall()}
    for col, ddl in (
        ('log_type', "TEXT DEFAULT '操作日志'"),
        ('module', "TEXT DEFAULT ''"),
        ('client_ip', "TEXT DEFAULT ''"),
        ('result', "TEXT DEFAULT '成功'"),
    ):
        if acols and col not in acols:
            conn.execute(f"ALTER TABLE audit_logs ADD COLUMN {col} {ddl}")

    # users 表补列：user_type / 个人扩展 / 企业扩展
    ucols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if ucols:
        if 'user_type' not in ucols:
            conn.execute("ALTER TABLE users ADD COLUMN user_type TEXT NOT NULL DEFAULT 'enterprise'")
        user_extra_cols = [
            'gender', 'company_name', 'address', 'id_card_no', 'occupation',
            'unified_credit_code', 'legal_person', 'registered_capital',
            'company_type', 'business_scope', 'established_date',
            'business_phone', 'business_address',
        ]
        for col in user_extra_cols:
            if col not in ucols:
                conn.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT DEFAULT ''")
        # 自定义字段（JSON 文本，前端动态读写）
        if 'custom_fields' not in ucols:
            conn.execute("ALTER TABLE users ADD COLUMN custom_fields TEXT DEFAULT '{}'")

    # 一次性迁移：移除老库 form_items.code 的全局唯一约束（否则同一字段无法挂到多个模板）
    _transition_drop_form_items_code_unique(conn)

    # 一次性迁移：清理历史 form_items 重复项（PRAGMA user_version=1 标记完成）
    _transition_clean_form_items(conn)


def _ensure_extra_tables(conn: sqlite3.Connection):
    """幂等地建周边表（避免依赖 SCHEMA 重写）+ 旧角色一次性收敛。"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS roles (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL UNIQUE,
            description   TEXT DEFAULT '',
            is_system     INTEGER DEFAULT 0,
            created_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS role_menus (
            role_id       INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
            menu_key      TEXT NOT NULL,
            PRIMARY KEY (role_id, menu_key)
        )
    """)

    # 分级分类监管
    conn.execute("""
        CREATE TABLE IF NOT EXISTS supervision_subjects (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            credit_code   TEXT DEFAULT '',
            credit_level  TEXT DEFAULT '',
            industry      TEXT DEFAULT '',
            region        TEXT DEFAULT '',
            anomaly_rate  REAL DEFAULT 0,
            risk_level    TEXT DEFAULT 'low',
            risk_score    INTEGER DEFAULT 0,
            status        TEXT DEFAULT '待核查',
            source        TEXT DEFAULT '',
            tags_json     TEXT DEFAULT '[]',
            updated_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS supervision_rules (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            category      TEXT DEFAULT '',
            condition_json TEXT DEFAULT '{}',
            weight        INTEGER DEFAULT 0,
            enabled       INTEGER DEFAULT 1,
            version       TEXT DEFAULT 'v1.0',
            updated_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    # 集团化申报：集团成员与分支机构年报进度
    conn.execute("""
        CREATE TABLE IF NOT EXISTS group_members (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            group_name    TEXT DEFAULT '',
            name          TEXT NOT NULL,
            credit_code   TEXT DEFAULT '',
            level         TEXT DEFAULT '子公司',
            region        TEXT DEFAULT '',
            industry      TEXT DEFAULT '',
            status        TEXT DEFAULT '未报',
            progress      INTEGER DEFAULT 0,
            assets        REAL DEFAULT 0,
            revenue       REAL DEFAULT 0,
            tax           REAL DEFAULT 0,
            employees     INTEGER DEFAULT 0,
            issues        TEXT DEFAULT '',
            account_status TEXT DEFAULT '启用',
            contact       TEXT DEFAULT '',
            phone         TEXT DEFAULT '',
            declared_at   TEXT DEFAULT '',
            updated_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    # 分级分类监管扩展列：信用得分、规则命中数、历史核查、企业画像与监管建议
    scols = {r[1] for r in conn.execute("PRAGMA table_info(supervision_subjects)").fetchall()}
    for col, ddl in (
        ('credit_score', "INTEGER DEFAULT 0"),
        ('rule_hits', "INTEGER DEFAULT 0"),
        ('last_check_at', "TEXT DEFAULT ''"),
        ('check_count', "INTEGER DEFAULT 0"),
        ('owner_name', "TEXT DEFAULT ''"),
        ('address', "TEXT DEFAULT ''"),
        ('phone', "TEXT DEFAULT ''"),
        ('annual_status', "TEXT DEFAULT '未申报'"),
        ('employee_cnt', "INTEGER DEFAULT 0"),
        ('reg_capital', "REAL DEFAULT 0"),
        ('risk_types', "TEXT DEFAULT '[]'"),
    ):
        if col not in scols:
            conn.execute(f"ALTER TABLE supervision_subjects ADD COLUMN {col} {ddl}")
    # 自愈：早期版本的 supervision_tasks 结构不含 subject_id/task_type，无法与主体关联，
    # 直接重建（种子数据可由 feature_seed 重新生成），避免旧库整段种子回滚。
    legacy_task_cols = [r[1] for r in conn.execute("PRAGMA table_info(supervision_tasks)")]
    if legacy_task_cols and 'subject_id' not in legacy_task_cols:
        conn.execute("DROP TABLE IF EXISTS supervision_tasks")
    legacy_finding_cols = [r[1] for r in conn.execute("PRAGMA table_info(supervision_findings)")]
    if legacy_finding_cols and 'evidence_json' not in legacy_finding_cols:
        conn.execute("DROP TABLE IF EXISTS supervision_findings")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS supervision_tasks (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id    INTEGER NOT NULL,
            task_type     TEXT DEFAULT '分类核查',
            priority      TEXT DEFAULT 'normal',
            status        TEXT DEFAULT '待派发',
            assignee      TEXT DEFAULT '',
            due_date      TEXT DEFAULT '',
            reason        TEXT DEFAULT '',
            result_json   TEXT DEFAULT '{}',
            created_at    TEXT DEFAULT (datetime('now','localtime')),
            updated_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS supervision_findings (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id       INTEGER NOT NULL,
            conclusion    TEXT DEFAULT '',
            description   TEXT DEFAULT '',
            evidence_json TEXT DEFAULT '[]',
            rectification_json TEXT DEFAULT '{}',
            created_by    TEXT DEFAULT '',
            created_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 报告中心
    conn.execute("""
        CREATE TABLE IF NOT EXISTS report_templates (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            category      TEXT DEFAULT '',
            level         TEXT DEFAULT '',
            description   TEXT DEFAULT '',
            sections_json TEXT DEFAULT '[]',
            enabled       INTEGER DEFAULT 1,
            updated_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS generated_reports (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            template_id   INTEGER,
            title         TEXT NOT NULL,
            level         TEXT DEFAULT '',
            region        TEXT DEFAULT '',
            period        TEXT DEFAULT '',
            filters_json  TEXT DEFAULT '{}',
            content_json  TEXT DEFAULT '{}',
            created_by    TEXT DEFAULT '',
            created_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 部门接口取数
    conn.execute("""
        CREATE TABLE IF NOT EXISTS integration_sources (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            code          TEXT NOT NULL UNIQUE,
            name          TEXT NOT NULL,
            department    TEXT DEFAULT '',
            method        TEXT DEFAULT 'REST',
            frequency     TEXT DEFAULT '',
            fields_json   TEXT DEFAULT '[]',
            enabled       INTEGER DEFAULT 1,
            last_status   TEXT DEFAULT 'ready',
            last_sync_at  TEXT DEFAULT '',
            last_count    INTEGER DEFAULT 0,
            updated_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS integration_calls (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            trace_id      TEXT NOT NULL,
            source_code   TEXT NOT NULL,
            entity_id     TEXT DEFAULT '',
            status        TEXT DEFAULT 'success',
            duration_ms   INTEGER DEFAULT 0,
            message       TEXT DEFAULT '',
            value_json    TEXT DEFAULT '{}',
            called_at     TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_integration_calls_trace ON integration_calls (trace_id)")

    # 扩展页数据
    conn.execute("""
        CREATE TABLE IF NOT EXISTS extension_items (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            page          TEXT NOT NULL,
            kind          TEXT DEFAULT '',
            title         TEXT NOT NULL,
            subtitle      TEXT DEFAULT '',
            content_json  TEXT DEFAULT '{}',
            sort_order    INTEGER DEFAULT 0,
            updated_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_extension_items_page ON extension_items (page, sort_order)")


def _transition_drop_form_items_code_unique(conn: sqlite3.Connection):
    """老库 form_items.code 带 UNIQUE 约束（早期 DDL 遗留），会让同一字段无法同时
    挂到多个表单模板，_link_form_items 插入时会整段事务回滚。这里重建表去掉该约束。
    幂等：DDL 中不再包含 UNIQUE 即跳过。"""
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='form_items'"
    ).fetchone()
    ddl = (row[0] if row else '') or ''
    if 'UNIQUE' not in ddl.upper():
        return
    cols = [r[1] for r in conn.execute("PRAGMA table_info(form_items)").fetchall()]
    col_list = ', '.join(cols)
    conn.execute("ALTER TABLE form_items RENAME TO _form_items_legacy")
    conn.execute("""
        CREATE TABLE form_items (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT NOT NULL,
            code            TEXT NOT NULL,
            field_type      TEXT DEFAULT 'text',
            required        INTEGER DEFAULT 0,
            placeholder     TEXT DEFAULT '',
            default_value   TEXT DEFAULT '',
            options_json    TEXT DEFAULT '[]',
            category        TEXT DEFAULT '基础信息',
            verification    TEXT DEFAULT '',
            validation_rule TEXT DEFAULT '',
            description     TEXT DEFAULT '',
            parent_id       INTEGER DEFAULT NULL,
            template_id     INTEGER DEFAULT NULL,
            is_active       INTEGER DEFAULT 1,
            publicity       TEXT DEFAULT '公示',
            sort_order      INTEGER DEFAULT 0,
            created_at      TEXT DEFAULT (datetime('now','localtime')),
            updated_at      TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute(f"INSERT INTO form_items ({col_list}) SELECT {col_list} FROM _form_items_legacy")
    conn.execute("DROP TABLE _form_items_legacy")
    conn.commit()
    print('[migrate] form_items 已移除 code 全局唯一约束')


def _transition_clean_form_items(conn: sqlite3.Connection):
    """老版本代码在「空库」判断里漏掉了 5 部门表单，导致 _make_legacy_form_items 按
    部门表单 category 生成 153 条 name 形如「年度报告-{部门}-1..N」的重复假信息项。
    另有 7 组 unique code 之外的重名项。本迁移：
      1. 删除 category='年度报告' AND name LIKE '年度报告-%' 的记录
      2. 按 (name, field_type, code) 归一化去重，每个组合保留 sort_order 最小的一条
    通过 PRAGMA user_version=1 标记，幂等只跑一次。"""
    ver = conn.execute("PRAGMA user_version").fetchone()[0]
    if ver >= 1:
        return
    # 1. 删除假生成的 153 条
    r = conn.execute(
        "DELETE FROM form_items WHERE category = '年度报告' AND (name LIKE '年度报告-%') AND code NOT IN ("
        "SELECT DISTINCT code FROM form_items WHERE category != '年度报告' OR name NOT LIKE '年度报告-%'"
        ")"
    )
    removed_legacy = r.rowcount
    # 2. 重名 (name, field_type, category) 保留 sort_order 最小
    rows = conn.execute(
        "SELECT id, name, field_type, category, code, sort_order FROM form_items ORDER BY id, sort_order"
    ).fetchall()
    seen = {}
    dupes = 0
    for r in rows:
        key = (r['name'].strip(), r['field_type'], r['category'])
        if key not in seen:
            seen[key] = r
        elif r['code'] != seen[key]['code']:
            # 同 (name,field_type,category) 不同 code 是合法重复项（如 资产总额/本年 vs 上年），保留
            seen[key] = None  # 标记该 key 不要再去重
        else:
            conn.execute("DELETE FROM form_items WHERE id = ?", (r['id'],))
            dupes += 1
    conn.commit()
    if removed_legacy or dupes:
        print(f"[migrate] 清理 form_items 重复: 假生成 {removed_legacy} 条, 重名 {dupes} 条")
    conn.execute("PRAGMA user_version = 1")
    conn.commit()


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


def _fix_chat_messages_fk(conn: sqlite3.Connection):
    """chat_messages.session_id 的 FK 在 chat_sessions 重建后被持久化为
    REFERENCES "_chat_sessions_bak"(id)，该表已 drop，导致 FK 校验报错。
    幂等地重建 chat_messages 表，把外键指回 chat_sessions。"""
    sql_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='chat_messages'"
    ).fetchone()
    if not sql_row:
        return
    ddl = (sql_row[0] or '').lower()
    if '_chat_sessions_bak' not in ddl:
        return
    cols = [r[1] for r in conn.execute("PRAGMA table_info(chat_messages)").fetchall()]
    col_list = ', '.join(cols)
    conn.execute("ALTER TABLE chat_messages RENAME TO _chat_messages_bak")
    conn.execute("""
        CREATE TABLE chat_messages (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id      INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
            role            TEXT NOT NULL,
            content         TEXT DEFAULT '',
            file_id         TEXT DEFAULT '',
            metadata_json   TEXT DEFAULT '{}',
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute(f"INSERT INTO chat_messages ({col_list}) SELECT {col_list} FROM _chat_messages_bak")
    conn.execute("DROP TABLE _chat_messages_bak")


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
    user_type       TEXT NOT NULL DEFAULT 'enterprise',  -- enterprise | personal
    -- 个人账号扩展
    gender          TEXT DEFAULT '',            -- 男 / 女 / 保密
    company_name    TEXT DEFAULT '',            -- 所属企业 / 工作单位
    address         TEXT DEFAULT '',            -- 联系地址
    id_card_no      TEXT DEFAULT '',            -- 身份证号（个人）
    occupation      TEXT DEFAULT '',            -- 职业
    -- 企业账号扩展
    unified_credit_code TEXT DEFAULT '',        -- 统一社会信用代码
    legal_person    TEXT DEFAULT '',            -- 法定代表人
    registered_capital TEXT DEFAULT '',         -- 注册资本
    company_type    TEXT DEFAULT '',            -- 企业类型
    business_scope  TEXT DEFAULT '',            -- 经营范围
    established_date TEXT DEFAULT '',           -- 成立日期
    business_phone  TEXT DEFAULT '',            -- 企业联系电话
    business_address TEXT DEFAULT '',           -- 企业注册地址
    custom_fields   TEXT DEFAULT '{}',           -- 自定义字段（JSON 对象）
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
    code            TEXT NOT NULL,
    field_type      TEXT DEFAULT 'text',
    required        INTEGER DEFAULT 0,
    placeholder     TEXT DEFAULT '',
    default_value   TEXT DEFAULT '',
    options_json    TEXT DEFAULT '[]',
    category        TEXT DEFAULT '基础信息',
    verification    TEXT DEFAULT '',
    validation_rule TEXT DEFAULT '',
    description     TEXT DEFAULT '',
    parent_id       INTEGER DEFAULT NULL,
    template_id     INTEGER DEFAULT NULL,
    is_active       INTEGER DEFAULT 1,
    publicity       TEXT DEFAULT '公示',   -- 是否公示：公示 / 不公示 / 自行选择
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

-- 知识库（目录树 + 文件）：parent_id / dir_id = 0 表示根目录下
CREATE TABLE IF NOT EXISTS kb_dirs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id       INTEGER NOT NULL DEFAULT 0,
    name            TEXT NOT NULL,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_kb_dirs_parent ON kb_dirs (parent_id, sort_order, id);

CREATE TABLE IF NOT EXISTS kb_files (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    dir_id          INTEGER NOT NULL DEFAULT 0,
    name            TEXT NOT NULL,
    stored_path     TEXT NOT NULL DEFAULT '',   -- 相对 data.dir 的实际存储路径
    size            INTEGER NOT NULL DEFAULT 0,
    ext             TEXT NOT NULL DEFAULT '',
    source          TEXT NOT NULL DEFAULT 'upload',  -- upload / dir_upload / manual
    content_preview TEXT DEFAULT '',
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_kb_files_dir ON kb_files (dir_id, id);

CREATE TABLE IF NOT EXISTS audit_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER,
    user_name       TEXT DEFAULT '',
    action          TEXT NOT NULL,
    resource        TEXT DEFAULT '',
    detail          TEXT DEFAULT '',
    log_type        TEXT DEFAULT '操作日志',
    module          TEXT DEFAULT '',
    client_ip       TEXT DEFAULT '',
    result          TEXT DEFAULT '成功',
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS system_params (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    scope           TEXT DEFAULT '通用',
    key             TEXT NOT NULL UNIQUE,
    value           TEXT DEFAULT '',
    value_type      TEXT DEFAULT 'string',
    description     TEXT DEFAULT '',
    updated_by      TEXT DEFAULT '',
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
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

CREATE TABLE IF NOT EXISTS filling_flows (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    description     TEXT DEFAULT '',
    form_id         INTEGER NOT NULL,           -- form_templates.id
    form_version    TEXT DEFAULT '',             -- 快照: 版本字符串（如 v1.0）
    form_name       TEXT DEFAULT '',             -- 快照: 表单名称（避免删表失效）
    form_version_id INTEGER DEFAULT NULL,         -- form_template_versions.id
    status          TEXT DEFAULT 'draft',        -- draft/submit/archive
    progress        INTEGER DEFAULT 0,           -- 0-100
    data_json       TEXT DEFAULT '{}',           -- 表单填写数据 {code: value}
    model_id        INTEGER DEFAULT NULL,          -- 当前关联模型
    chat_session_id INTEGER DEFAULT NULL,         -- 关联 chat_sessions.id
    created_by      INTEGER NOT NULL,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_filling_flows_user
    ON filling_flows (created_by, updated_at DESC);

-- 对外演示门户：用户创建的年度报告（同一表单 + 年度只能创建一次）
CREATE TABLE IF NOT EXISTS annual_reports (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    username        TEXT DEFAULT '',
    template_id     INTEGER NOT NULL,
    template_name   TEXT NOT NULL,
    template_version TEXT DEFAULT '',
    year            INTEGER NOT NULL,
    name            TEXT NOT NULL,
    status          TEXT DEFAULT 'draft',        -- draft/filling/pending/published
    progress        INTEGER DEFAULT 0,
    created_by      TEXT DEFAULT '',
    record_id       INTEGER DEFAULT NULL,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime')),
    UNIQUE(user_id, template_id, year)
);

CREATE INDEX IF NOT EXISTS idx_annual_reports_user
    ON annual_reports (user_id, updated_at DESC);

-- 信用风险分类：年报报送事件（分类分级监管与决策大屏的统一增量来源）
CREATE TABLE IF NOT EXISTS credit_risk_report_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id       INTEGER UNIQUE,
    user_id         INTEGER,
    subject_name    TEXT DEFAULT '',
    credit_code     TEXT DEFAULT '',
    from_level      TEXT DEFAULT 'C',
    to_level        TEXT DEFAULT 'B',
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_credit_risk_events_code
    ON credit_risk_report_events (credit_code);
"""
