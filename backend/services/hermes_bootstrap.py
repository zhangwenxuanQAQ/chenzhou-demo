"""容器内 Hermes Home 幂等初始化。

默认智能体固定为 ``default``，业务 SOUL / 工具集 / 技能资产来自
``backend/hermes_default/``，模型凭据按以下优先级解析：
环境变量 HERMES_MODEL / HERMES_BASE_URL / HERMES_API_KEY →
数据库 llm_models 中 is_active/is_default 的模型 → 空值（由管理端补充）。
"""
import logging
import os
import shutil
from pathlib import Path

import yaml

import config as project_config
import database

logger = logging.getLogger(__name__)

DEFAULT_AGENT = 'default'
ASSETS_DIR = Path(__file__).resolve().parent.parent / 'hermes_default'

PROFILE_YAML = """name: default
description: 郴州市经营主体 AI 年报咨询与智能填报助手
version: 1.0.0
"""


def _runtime_from_env() -> dict:
    """只取环境变量中显式声明的键（空串也会覆盖旧值）。"""
    result = {}
    for key in ('HERMES_MODEL', 'HERMES_BASE_URL', 'HERMES_API_KEY'):
        if key in os.environ:
            result[key] = os.environ.get(key) or ''
    return result


def _runtime_from_env_or_db() -> dict:
    env_model = os.environ.get('HERMES_MODEL') or ''
    env_base = os.environ.get('HERMES_BASE_URL') or ''
    env_key = os.environ.get('HERMES_API_KEY') or ''
    if env_model and env_base and env_key:
        return {'model': env_model, 'base_url': env_base, 'api_key': env_key}
    try:
        conn = database.get_connection()
        row = conn.execute(
            "SELECT model_id, base_url, api_key FROM llm_models "
            "WHERE is_active=1 ORDER BY is_default DESC, id DESC LIMIT 1"
        ).fetchone()
        if row:
            return {
                'model': str(row['model_id'] or ''),
                'base_url': str(row['base_url'] or ''),
                'api_key': str(row['api_key'] or ''),
            }
    except Exception as exc:
        logger.warning('从数据库读取 Hermes 模型配置失败: %s', exc)
    return {'model': env_model, 'base_url': env_base, 'api_key': env_key}


def _template_config() -> dict:
    path = ASSETS_DIR / 'config.yaml'
    if not path.exists():
        return {}
    try:
        return yaml.safe_load(path.read_text(encoding='utf-8')) or {}
    except Exception as exc:
        logger.warning('解析 default 配置模板失败: %s', exc)
        return {}


def _merge_dict(base: dict, override: dict) -> dict:
    """用 override 深度覆盖 base，保留 base 中未覆盖的键。"""
    result = dict(base or {})
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge_dict(result[key], value)
        else:
            result[key] = value
    return result


def _ensure_config(agent_dir: Path, runtime: dict, env_runtime: dict = None):
    """写入业务工具/技能配置；.env 显式声明的模型配置覆盖旧值。"""
    path = agent_dir / 'config.yaml'
    existing = {}
    if path.exists():
        try:
            existing = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
        except Exception:
            existing = {}
    if not isinstance(existing, dict):
        existing = {}

    merged = _merge_dict(_template_config(), existing)

    model_cfg = merged.get('model')
    if not isinstance(model_cfg, dict):
        model_cfg = {'default': model_cfg or ''}
    if not model_cfg.get('default') and runtime.get('model'):
        model_cfg['default'] = runtime['model']
    if not model_cfg.get('api_key') and runtime.get('api_key'):
        model_cfg['api_key'] = runtime['api_key']
    if not model_cfg.get('base_url') and runtime.get('base_url'):
        model_cfg['base_url'] = runtime['base_url']
    for env_key, cfg_key in (('HERMES_MODEL', 'default'),
                             ('HERMES_API_KEY', 'api_key'),
                             ('HERMES_BASE_URL', 'base_url')):
        if env_runtime and env_key in env_runtime:
            model_cfg[cfg_key] = env_runtime[env_key]
    # Hermes Agent 要求模型上下文 ≥ 64K；默认值按 DeepSeek 官方 64K 设定，
    # 仍可用 HERMES_CONTEXT_LENGTH 覆盖（如换用长上下文模型）。
    try:
        ctx_len = int(os.environ.get('HERMES_CONTEXT_LENGTH') or 0)
    except ValueError:
        ctx_len = 0
    if ctx_len < 64000:
        ctx_len = 65536
    model_cfg['context_length'] = ctx_len
    merged['model'] = model_cfg

    path.write_text(
        yaml.safe_dump(merged, allow_unicode=True, sort_keys=False),
        encoding='utf-8',
    )


def _ensure_assets(agent_dir: Path):
    """把业务资产（SOUL / AGENTS / 记忆 / 技能）同步到 profile。"""
    if not ASSETS_DIR.exists():
        logger.warning('Hermes 默认资产目录不存在: %s', ASSETS_DIR)
        return
    for name in ('SOUL.md', 'AGENTS.md'):
        src = ASSETS_DIR / name
        if src.exists():
            shutil.copy2(src, agent_dir / name)

    profile_yaml = agent_dir / 'profile.yaml'
    if not profile_yaml.exists():
        profile_yaml.write_text(PROFILE_YAML, encoding='utf-8')

    memories_src = ASSETS_DIR / 'memories'
    if memories_src.is_dir():
        memories_dst = agent_dir / 'memories'
        memories_dst.mkdir(parents=True, exist_ok=True)
        for src in memories_src.glob('*.md'):
            shutil.copy2(src, memories_dst / src.name)

    skills_src = ASSETS_DIR / 'skills'
    if skills_src.is_dir():
        skills_dst = agent_dir / 'skills'
        skills_dst.mkdir(parents=True, exist_ok=True)
        for skill_dir in skills_src.iterdir():
            if not skill_dir.is_dir():
                continue
            dst = skills_dst / skill_dir.name
            dst.mkdir(parents=True, exist_ok=True)
            for src in skill_dir.rglob('*'):
                if src.is_file():
                    target = dst / src.relative_to(skill_dir)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, target)


def _ensure_profile(agent_dir: Path, runtime: dict, env_runtime: dict = None):
    agent_dir.mkdir(parents=True, exist_ok=True)
    _ensure_config(agent_dir, runtime, env_runtime)
    _ensure_assets(agent_dir)


def _migrate_bots_to_default():
    """机器人统一绑定 default，修复数字 agent_id 导致的启动失败。"""
    try:
        conn = database.get_connection()
        rows = conn.execute(
            "SELECT id, agent_id FROM bots WHERE agent_id IS NULL "
            "OR agent_id='' OR agent_id<>?",
            (DEFAULT_AGENT,),
        ).fetchall()
        if not rows:
            return
        from database import write_lock
        with write_lock():
            with conn:
                conn.execute(
                    "UPDATE bots SET agent_id=?, updated_at=datetime('now','localtime') "
                    "WHERE agent_id IS NULL OR agent_id='' OR agent_id<>?",
                    (DEFAULT_AGENT, DEFAULT_AGENT),
                )
        logger.info('已迁移 %s 个机器人到 default 智能体', len(rows))
    except Exception as exc:
        logger.warning('机器人 default 绑定迁移失败: %s', exc)


def bootstrap_hermes_home():
    """幂等创建 default profile、业务技能，并把机器人绑定到 default。"""
    home = Path(project_config.hermes_home()).resolve()
    home.mkdir(parents=True, exist_ok=True)
    runtime = _runtime_from_env_or_db()
    env_runtime = _runtime_from_env()

    _ensure_profile(home, runtime, env_runtime)

    # 兼容历史机器人：先为旧 profile 建目录，再统一迁移到 default
    try:
        conn = database.get_connection()
        rows = conn.execute("SELECT DISTINCT agent_id FROM bots WHERE agent_id IS NOT NULL").fetchall()
        for row in rows or []:
            name = str(row['agent_id'] or '').strip()
            if name and name != DEFAULT_AGENT:
                _ensure_profile(home / 'profiles' / name, runtime, env_runtime)
    except Exception as exc:
        logger.warning('初始化历史机器人 profile 失败: %s', exc)

    _migrate_bots_to_default()
    return str(home)
