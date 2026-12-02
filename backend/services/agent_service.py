"""
Hermes Agent service
封装 hermes CLI 的调用，提供智能体（Profile）的管理与详情数据读取。
- 列表 / 创建 / 删除 / 重命名 / 描述：subprocess 调用官方 CLI
- 文件内容（SOUL.md / MEMORY.md / USER.md）：直接读写 profile 目录
- 模型配置       ：yaml 读写智能体目录的 config.yaml
- 技能/工具列表  ：基于目录扫描 + hermes_cli 模块（如可导入）
"""

import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import yaml

import config as project_config

logger = logging.getLogger(__name__)

# 默认智能体名称（hermes_home 根目录即 default，不可删除）
DEFAULT_AGENT_NAME = "default"

# 工具名 → 中文展示名（问答页工具步骤用，避免暴露 skill_view / read_file 这类编码）
TOOL_LABELS = {
    'skill_view': '查看技能内容',
    'skills_list': '获取技能列表',
    'skill_list': '获取技能列表',
    'skill_load': '加载技能',
    'skill': '加载技能',
    'read_file': '读取文件',
    'write_file': '写入文件',
    'edit_file': '编辑文件',
    'list_dir': '浏览目录',
    'list_files': '浏览目录',
    'create_dir': '创建目录',
    'delete_file': '删除文件',
    'search_files': '搜索文件',
    'memory': '记忆检索',
    'memory_add': '写入记忆',
    'memory_search': '记忆检索',
    'clarify': '澄清提问',
    'vision': '图像识别',
    'web_search': '联网搜索',
    'web_extract': '网页解析',
    'file': '文件操作',
    'knowledge_base_search': '检索知识库',
    'report_business_rules': '年报业务规则引擎',
    'local-fallback': '年报业务规则引擎',
}


def tool_label(name: str) -> str:
    """把工具编码名转换成中文展示名；未知工具保留原名。"""
    key = (name or '').strip()
    if not key:
        return '工具调用'
    return TOOL_LABELS.get(key, key)


def _stringify_tool_value(value):
    """把工具参数/结果规范为可安全展示的字符串（避免前端渲染成 [object Object]）。"""
    if value is None:
        return ''
    if isinstance(value, str):
        return value
    try:
        import json as _json
        return _json.dumps(value, ensure_ascii=False, default=str)
    except Exception:
        return str(value)

# hermes profile create 的名称规则：小写字母、数字、连字符
PROFILE_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
# 技能目录名规则（与 hermes CLI 的 VALID_NAME_RE 一致）
SKILL_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

# 头像支持格式
AVATAR_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
AVATAR_MAX_SIZE = 5 * 1024 * 1024


class HermesAgentError(Exception):
    """hermes 智能体操作异常"""
    pass


class AgentNotFoundError(Exception):
    """资源不存在"""
    pass


class HermesAgentService:
    """
    Hermes 智能体服务

    通过 hermes CLI 管理智能体（Profile），并读写其文件内容。
    """

    def __init__(self):
        home = project_config.load_config().get('hermes', {})
        self.hermes_home = Path(home.get('home', './hermes-home')).resolve()
        hermes_bin = home.get('hermes_bin') or ''
        if hermes_bin:
            self.hermes_bin = hermes_bin
        else:
            here = Path(sys.executable).parent
            ext = 'hermes.exe' if os.name == 'nt' else 'hermes'
            self.hermes_bin = str(here / ext)
        # 工具集缓存：按 agent 名缓存 list_tools 结果，
        # 避免 list_agents 时为每个 agent 都跑 discover_plugins（首次最慢）
        self._tools_cache: dict = {}

    def _invalidate_tools_cache(self, name: Optional[str] = None):
        """显式清除工具缓存（save_config_yaml 等改配置后调用）"""
        if name is None:
            self._tools_cache.clear()
        else:
            self._tools_cache.pop(name, None)

    # ==================== 基础工具 ====================

    def get_agent_dir(self, name: str) -> Path:
        """default 智能体位于 hermes_home 根目录，其他位于 profiles/<name> 下"""
        if name == DEFAULT_AGENT_NAME:
            return self.hermes_home
        return self.hermes_home / 'profiles' / name

    @staticmethod
    def _format_ts(ts: Optional[float]) -> str:
        if not ts:
            return ''
        return datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S')

    def agent_exists(self, name: str) -> bool:
        agent_dir = self.get_agent_dir(name)
        if not agent_dir.is_dir():
            return False
        markers = ('profile.yaml', 'SOUL.md', 'config.yaml', 'state.db')
        return any((agent_dir / f).exists() for f in markers)

    def _check_agent_exists(self, name: str):
        if not self.agent_exists(name):
            raise AgentNotFoundError(f"智能体 {name} 不存在")

    def _validate_name(self, name: str):
        if not name or not PROFILE_NAME_PATTERN.match(name):
            raise HermesAgentError(f"智能体名称不合法：{name}（仅允许小写字母、数字、连字符）")
        if name == DEFAULT_AGENT_NAME:
            raise HermesAgentError("default 为保留名称，不可使用")

    @contextmanager
    def _with_agent_home(self, agent_dir: Path):
        """临时将 HERMES_HOME 指向智能体目录，使 hermes_cli 进程内调用读写其 config.yaml"""
        env_backup = os.environ.get('HERMES_HOME')
        os.environ['HERMES_HOME'] = str(agent_dir)
        try:
            yield
        finally:
            if env_backup is None:
                os.environ.pop('HERMES_HOME', None)
            else:
                os.environ['HERMES_HOME'] = env_backup

    def run_hermes(self, args: list, home: Optional[str] = None, timeout: int = 60) -> str:
        """执行 hermes CLI 命令"""
        env = os.environ.copy()
        env['HERMES_HOME'] = str(home or self.hermes_home)
        env['NO_COLOR'] = '1'
        env['TERM'] = 'dumb'
        try:
            result = subprocess.run(
                [self.hermes_bin] + args,
                env=env,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=timeout,
                cwd=str(self.hermes_home),
            )
        except FileNotFoundError:
            raise HermesAgentError(f"未找到 hermes CLI：{self.hermes_bin}（可在 config.yaml hermes.hermes_bin 配置）")
        except subprocess.TimeoutExpired:
            raise HermesAgentError(f"hermes 命令执行超时：{' '.join(args)}")

        if result.returncode != 0:
            stderr = (result.stderr or '').strip()
            raise HermesAgentError(f"hermes 命令执行失败：{stderr or result.stdout or '未知错误'}")
        return result.stdout or ''

    # ==================== 统计 ====================

    def _get_agent_stats(self, agent_dir: Path) -> dict:
        created_at = None
        updated_at = None
        skill_count = 0
        try:
            skip_dirs = {'logs', 'audio_cache', 'image_cache', 'sessions', '__pycache__'}
            for path in agent_dir.rglob('*'):
                if not path.is_file():
                    continue
                if any(part in skip_dirs for part in path.parts):
                    continue
                try:
                    st = path.stat()
                except OSError:
                    continue
                if updated_at is None or st.st_mtime > updated_at:
                    updated_at = st.st_mtime
                if created_at is None or st.st_ctime < created_at:
                    created_at = st.st_ctime
            skills_dir = agent_dir / 'skills'
            if skills_dir.is_dir():
                skill_count = sum(
                    1 for p in skills_dir.rglob('SKILL.md')
                    if '.hub' not in p.parts
                )
        except OSError:
            pass
        return {
            'created_at': self._format_ts(created_at),
            'updated_at': self._format_ts(updated_at),
            'skill_count': skill_count,
        }

    # ==================== 智能体 CRUD ====================

    def list_agents(self) -> list:
        """获取智能体列表

        优先使用 hermes_cli.profiles.list_profiles()，失败时降级目录扫描。
        """
        infos = None
        active_name = ''
        try:
            from hermes_cli import profiles as hermes_profiles
            with self._with_agent_home(self.hermes_home):
                active_name = hermes_profiles.get_active_profile() or ''
        except ImportError:
            pass
        except Exception as e:
            logger.warning("hermes_cli.profiles 调用失败：%s", e)
        # 以文件系统为权威来源，避免 CLI 注册表遗漏手动创建的 profile
        return self._list_agents_from_fs(active_name=active_name)

    def _list_agents_from_fs(self, active_name: str = '') -> list:
        agents = []
        if self.agent_exists(DEFAULT_AGENT_NAME):
            agents.append(self._build_agent_summary(DEFAULT_AGENT_NAME, is_active=(DEFAULT_AGENT_NAME == active_name or not active_name)))
        profiles_dir = self.hermes_home / 'profiles'
        if profiles_dir.is_dir():
            for child in sorted(profiles_dir.iterdir()):
                if child.is_dir() and not child.name.startswith('.'):
                    # 复用 agent_exists 的多标记判断，避免 profile.yaml 缺失导致智能体丢失
                    if any((child / f).exists() for f in ('profile.yaml', 'SOUL.md', 'config.yaml', 'state.db')):
                        agents.append(self._build_agent_summary(child.name, is_active=(child.name == active_name)))
        return agents

    def _build_agent_summary(self, name: str, is_active: bool = False) -> dict:
        agent_dir = self.get_agent_dir(name)
        meta = self._read_profile_meta(name)
        stats = self._get_agent_stats(agent_dir)
        return {
            'name': name,
            'is_default': name == DEFAULT_AGENT_NAME,
            'is_active': is_active,
            'description': meta.get('description', ''),
            'model': self._read_model(name),
            'avatar': self._read_avatar(name),
            'path': str(agent_dir),
            'created_at': stats['created_at'],
            'updated_at': stats['updated_at'],
            'skill_count': stats['skill_count'],
            'tool_count': self._get_tool_count(name),
        }

    def create_agent(self, name: str, description: str = '',
                     clone_from: Optional[str] = None) -> dict:
        """创建智能体，默认从 default 克隆"""
        self._validate_name(name)
        if self.agent_exists(name):
            raise HermesAgentError(f"智能体 {name} 已存在")
        source = clone_from or DEFAULT_AGENT_NAME
        self._check_agent_exists(source)
        args = ['profile', 'create', name, '--clone-from', source, '--no-alias']
        if description:
            args.extend(['--description', description])
        self.run_hermes(args)
        if not self.agent_exists(name):
            raise HermesAgentError(f"智能体 {name} 创建失败")
        return self.get_agent(name)

    def delete_agent(self, name: str) -> dict:
        if name == DEFAULT_AGENT_NAME:
            raise HermesAgentError("默认智能体 default 不允许删除")
        self._check_agent_exists(name)
        self.run_hermes(['profile', 'delete', name, '--yes'])
        return {'name': name, 'deleted': True}

    def rename_agent(self, name: str, new_name: str) -> dict:
        if name == DEFAULT_AGENT_NAME:
            raise HermesAgentError("默认智能体 default 不允许重命名")
        self._check_agent_exists(name)
        self._validate_name(new_name)
        if self.agent_exists(new_name):
            raise HermesAgentError(f"智能体 {new_name} 已存在")
        if name == new_name:
            return self.get_agent(name)
        self.run_hermes(['profile', 'rename', name, new_name])
        return self.get_agent(new_name)

    def update_agent(self, name: str, new_name: Optional[str] = None,
                     description: Optional[str] = None) -> dict:
        self._check_agent_exists(name)
        if description is not None:
            self.run_hermes(['profile', 'describe', name, '--text', description])
        if new_name and new_name != name:
            return self.rename_agent(name, new_name)
        return self.get_agent(name)

    def get_agent(self, name: str) -> dict:
        self._check_agent_exists(name)
        meta = self._read_profile_meta(name)
        agent_dir = self.get_agent_dir(name)
        stats = self._get_agent_stats(agent_dir)
        return {
            'name': name,
            'is_default': name == DEFAULT_AGENT_NAME,
            'path': str(agent_dir),
            'description': meta.get('description', ''),
            'model': self._read_model(name),
            'avatar': self._read_avatar(name),
            'soul': self._read_soul(name) or '',
            'memory': self._read_memory(name) or '',
            'user_profile': self._read_user(name) or '',
            'created_at': stats['created_at'],
            'updated_at': stats['updated_at'],
            'skill_count': stats['skill_count'],
            'tool_count': self._get_tool_count(name),
        }

    # ==================== 文件内容读写 ====================

    def _read_file(self, agent_dir: Path, relative: str) -> Optional[str]:
        path = agent_dir / relative
        if not path.is_file():
            return None
        try:
            return path.read_text(encoding='utf-8')
        except Exception:
            return None

    def _read_soul(self, name: str) -> Optional[str]:
        return self._read_file(self.get_agent_dir(name), 'SOUL.md')

    def _read_memory(self, name: str) -> Optional[str]:
        return self._read_file(self.get_agent_dir(name), 'memories/MEMORY.md')

    def _read_user(self, name: str) -> Optional[str]:
        return self._read_file(self.get_agent_dir(name), 'memories/USER.md')

    def read_file(self, name: str, file_type: str) -> str:
        self._check_agent_exists(name)
        readers = {'soul': self._read_soul, 'memory': self._read_memory, 'user': self._read_user}
        reader = readers.get(file_type)
        if not reader:
            raise HermesAgentError(f"不支持的文件类型：{file_type}")
        return reader(name) or ''

    def write_file(self, name: str, file_type: str, content: str) -> dict:
        self._check_agent_exists(name)
        paths = {
            'soul': 'SOUL.md',
            'memory': 'memories/MEMORY.md',
            'user': 'memories/USER.md',
        }
        relative = paths.get(file_type)
        if not relative:
            raise HermesAgentError(f"不支持的文件类型：{file_type}")
        target = self.get_agent_dir(name) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
        return {'name': name, 'file_type': file_type, 'size': len(content)}

    # ==================== 模型配置 ====================

    def _read_profile_meta(self, name: str) -> dict:
        content = self._read_file(self.get_agent_dir(name), 'profile.yaml')
        if not content:
            return {'description': '', 'description_auto': False}
        try:
            data = yaml.safe_load(content) or {}
        except Exception:
            data = {}
        if not isinstance(data, dict):
            data = {}
        return {
            'description': str(data.get('description') or '').strip(),
            'description_auto': bool(data.get('description_auto', False)),
        }

    def _read_model_config(self, name: str) -> dict:
        content = self._read_file(self.get_agent_dir(name), 'config.yaml')
        if not content:
            return {}
        try:
            data = yaml.safe_load(content) or {}
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}

    def _read_model_credentials(self, name: str):
        """读取 config.yaml 中的原始模型凭据（未脱敏）。

        ``get_model_config`` 会把 api_key 替换成 ``sk-xxx***`` 占位符供前端展示，
        任何真正要调用模型的路径都必须用本方法，否则模型侧会返回 401。
        """
        data = self._read_model_config(name)
        model_cfg = data.get('model')
        if isinstance(model_cfg, dict):
            model = str(model_cfg.get('default') or '')
            api_key = str(model_cfg.get('api_key') or '')
            url = str(model_cfg.get('base_url') or model_cfg.get('api_base') or '')
        else:
            model = str(model_cfg or '')
            api_key = ''
            url = str(data.get('base_url') or data.get('api_base') or '')
        return model, api_key, url

    def _read_model(self, name: str) -> str:
        data = self._read_model_config(name)
        if not data:
            return ''
        if isinstance(data.get('model'), dict):
            return str(data['model'].get('default') or '')
        return str(data.get('model') or '')

    def get_model_config(self, name: str) -> dict:
        self._check_agent_exists(name)
        data = self._read_model_config(name)
        model = data.get('model')
        if isinstance(model, dict):
            model_id = str(model.get('default') or '')
            api_key = str(model.get('api_key') or '')
            url = str(model.get('base_url') or model.get('api_base') or '')
        else:
            model_id = str(model or '')
            api_key = ''
            url = str(data.get('base_url') or data.get('api_base') or '')
        # API key 不回传到前端，仅占位
        masked = ''
        if api_key:
            masked = api_key[:6] + '***' if len(api_key) > 6 else '***'
        provider = str(data.get('provider') or '')
        if not provider and isinstance(model, dict):
            provider = str(model.get('provider') or '')
        return {
            'model': model_id,
            'api_key': masked,
            'url': url,
            'provider': provider or 'openai',
            'raw': data,
        }

    def model_reachable(self, name: str = DEFAULT_AGENT_NAME, timeout: float = 2.0,
                        model_override: dict = None) -> bool:
        """快速探测模型服务是否可达，避免演示环境长时间等待超时。

        传入 model_override 时按覆盖凭据（模型库默认文本模型）探测，
        与 chat_stream_gen 使用同一套配置，避免预检与实调不一致。
        """
        try:
            ov = model_override or {}
            cfg = self.get_model_config(name)
            url = str(ov.get('url') or '').strip() or cfg.get('url') or ''
            api_key = str(ov.get('api_key') or '').strip() or cfg.get('api_key') or ''
            if not url or not api_key:
                return False
            parsed = urlparse(url)
            host = parsed.hostname
            if not host:
                return False
            port = parsed.port or (443 if parsed.scheme == 'https' else 80)
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except Exception as exc:
            logger.debug('model reachability failed: %s', exc)
            return False

    def update_model_config(self, name: str, model: Optional[str] = None,
                            api_key: Optional[str] = None, url: Optional[str] = None,
                            provider: Optional[str] = None) -> dict:
        self._check_agent_exists(name)
        data = self._read_model_config(name)
        model_cfg = data.get('model')
        if not isinstance(model_cfg, dict):
            model_cfg = {'default': model_cfg} if model_cfg else {}
        # provider 统一放在 config.yaml 顶层，避免 model 节点里出现重复键
        model_cfg.pop('provider', None)
        if model is not None:
            model_cfg['default'] = model
        if api_key is not None:
            if not api_key:
                model_cfg.pop('api_key', None)
            elif '***' not in api_key:
                model_cfg['api_key'] = api_key
            # 前端回传的 'sk-xxx***' 是 GET 时的展示占位符：用户未改动密钥，
            # 此处必须保留 config.yaml 里的真实值，否则保存一次就会让模型 401。
        if url is not None:
            if url:
                model_cfg['base_url'] = url
                model_cfg.pop('api_base', None)
            else:
                model_cfg.pop('base_url', None)
                model_cfg.pop('api_base', None)
        data['model'] = model_cfg
        # 前端模型配置表单会提交 provider；未传时保留原值，缺省才回落 openai
        provider_value = str(provider or '').strip()
        if provider_value:
            data['provider'] = provider_value
        elif not str(data.get('provider') or '').strip():
            data['provider'] = 'openai'
        data.pop('api_base', None)

        target = self.get_agent_dir(name) / 'config.yaml'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                          encoding='utf-8')
        return self.get_model_config(name)

    # ==================== 头像 ====================

    def _read_avatar(self, name: str) -> str:
        agent_dir = self.get_agent_dir(name)
        for ext in AVATAR_TYPES:
            if (agent_dir / f"avatar{ext}").is_file():
                return f"avatar{ext}"
        return ''

    def get_avatar_path(self, name: str):
        self._check_agent_exists(name)
        relative = self._read_avatar(name)
        if not relative:
            return None, None
        path = self.get_agent_dir(name) / relative
        return path, AVATAR_TYPES[path.suffix.lower()]

    def save_avatar(self, name: str, filename: str, content: bytes) -> dict:
        self._check_agent_exists(name)
        ext = Path(filename).suffix.lower() if filename else ''
        if ext not in AVATAR_TYPES:
            raise HermesAgentError(
                f"不支持的头像格式：{ext or '未知'}（支持 {'/'.join(AVATAR_TYPES)}）")
        if len(content) > AVATAR_MAX_SIZE:
            raise HermesAgentError("头像文件大小不能超过 5MB")
        agent_dir = self.get_agent_dir(name)
        for old_ext in AVATAR_TYPES:
            old = agent_dir / f"avatar{old_ext}"
            if old.is_file() and old_ext != ext:
                old.unlink(missing_ok=True)
        target = agent_dir / f"avatar{ext}"
        target.write_bytes(content)
        return {'name': name, 'avatar': f"avatar{ext}", 'size': len(content)}

    def delete_avatar(self, name: str) -> dict:
        self._check_agent_exists(name)
        agent_dir = self.get_agent_dir(name)
        for ext in AVATAR_TYPES:
            (agent_dir / f"avatar{ext}").unlink(missing_ok=True)
        return {'name': name, 'avatar': ''}

    # ==================== 技能 ====================

    def list_skills(self, name: str) -> list:
        self._check_agent_exists(name)
        skills = []
        skills_dir = self.get_agent_dir(name) / 'skills'
        if not skills_dir.is_dir():
            return skills
        disabled = self._get_disabled_skills(name)
        for skill_md in sorted(skills_dir.rglob('SKILL.md')):
            if '.hub' in skill_md.parts:
                continue
            rel = skill_md.relative_to(skills_dir)
            if len(rel.parts) != 3:
                continue
            category, dir_name, _ = rel.parts
            meta = self._parse_skill_meta(skill_md)
            display_name = meta.get('name') or dir_name
            try:
                ctime = skill_md.stat().st_ctime
            except OSError:
                ctime = 0.0
            skills.append({
                'id': f"{category}/{dir_name}",
                'name': display_name,
                'dir_name': dir_name,
                'category': category,
                'description': meta.get('description', ''),
                'status': 'disabled' if display_name in disabled else 'enabled',
                'created_at': self._format_ts(ctime),
            })
        skills.sort(key=lambda s: (s.get('created_at') or '', s.get('name') or ''), reverse=True)
        return skills

    @staticmethod
    def _parse_skill_meta(skill_md: Path) -> dict:
        try:
            content = skill_md.read_text(encoding='utf-8', errors='replace')
        except OSError:
            return {}
        m = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
        if not m:
            return {}
        try:
            data = yaml.safe_load(m.group(1)) or {}
        except Exception:
            return {}
        if not isinstance(data, dict):
            return {}
        return {
            'name': str(data.get('name') or '').strip(),
            'description': str(data.get('description') or '').strip(),
        }

    @staticmethod
    def _normalize_skill_names(values) -> set:
        if values is None:
            return set()
        if isinstance(values, str):
            values = [values]
        try:
            return {str(v).strip() for v in values if str(v).strip()}
        except TypeError:
            return set()

    def _get_disabled_skills(self, name: str) -> set:
        data = self._read_model_config(name)
        skills_cfg = data.get('skills') or {}
        if not isinstance(skills_cfg, dict):
            return set()
        return self._normalize_skill_names(skills_cfg.get('disabled'))

    def get_skill_tree(self, name: str, category: str, skill_dir: str) -> list:
        """遍历技能目录，返回扁平节点列表（不含技能根目录本身）

        节点结构：{name, path, size?, type: 'file'|'dir'}
        ``path`` 为相对技能根目录的正斜杠路径，例如 ``SKILL.md``、
        ``knowledge/表单说明/字段说明.md``，可直接用于读写文件接口。
        排序：先目录后文件，同类按名称字母序。
        """
        skill_root = self.get_agent_dir(name) / 'skills' / category / skill_dir
        if not skill_root.is_dir():
            raise AgentNotFoundError(f"技能 {category}/{skill_dir} 不存在")

        nodes = []

        def _walk(folder: Path, prefix: str) -> None:
            entries = []
            for child in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
                if child.name.startswith('.'):
                    continue
                if child.is_dir():
                    entries.append((0, child))
                elif child.is_file():
                    entries.append((1, child))
            for _, child in sorted(entries, key=lambda x: (x[0], x[1].name.lower())):
                rel = f'{prefix}/{child.name}' if prefix else child.name
                if child.is_dir():
                    nodes.append({'name': child.name, 'path': rel, 'type': 'dir'})
                    _walk(child, rel)
                else:
                    try:
                        size = child.stat().st_size
                    except OSError:
                        size = 0
                    nodes.append({
                        'name': child.name,
                        'path': rel,
                        'size': size,
                        'type': 'file',
                    })

        _walk(skill_root, '')
        return nodes

    def read_skill_file(self, name: str, category: str, skill_dir: str, path: str) -> dict:
        """读取技能目录下的单个文件文本内容

        path 为相对技能根目录的路径，例如 'SKILL.md' 或 'scripts/run.py'。
        出于安全考虑，禁止任何路径穿越。
        """
        skill_root = self.get_agent_dir(name) / 'skills' / category / skill_dir
        if not skill_root.is_dir():
            raise AgentNotFoundError(f"技能 {category}/{skill_dir} 不存在")
        target = (skill_root / path).resolve()
        try:
            target.relative_to(skill_root.resolve())
        except ValueError:
            raise HermesAgentError(f"路径不合法：{path}")
        if not target.is_file():
            raise AgentNotFoundError(f"文件 {path} 不存在")
        try:
            content = target.read_text(encoding='utf-8', errors='replace')
        except UnicodeDecodeError:
            raise HermesAgentError(f"文件 {path} 为二进制，不支持预览")
        return {'path': path, 'content': content, 'size': target.stat().st_size}

    def write_skill_file(self, name: str, category: str, skill_dir: str,
                         path: str, content: str) -> dict:
        """写入技能目录下的单个文件（同样禁止路径穿越）"""
        skill_root = self.get_agent_dir(name) / 'skills' / category / skill_dir
        if not skill_root.is_dir():
            raise AgentNotFoundError(f"技能 {category}/{skill_dir} 不存在")
        target = (skill_root / path).resolve()
        try:
            target.relative_to(skill_root.resolve())
        except ValueError:
            raise HermesAgentError(f"路径不合法：{path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content or '', encoding='utf-8')
        return {'path': path, 'size': target.stat().st_size}

    def delete_skill_file(self, name: str, category: str, skill_dir: str,
                          path: str) -> dict:
        """删除技能目录下的单个文件（禁止删除 SKILL.md 与路径穿越）"""
        skill_root = self.get_agent_dir(name) / 'skills' / category / skill_dir
        if not skill_root.is_dir():
            raise AgentNotFoundError(f"技能 {category}/{skill_dir} 不存在")
        rel = (path or '').strip()
        if not rel:
            raise HermesAgentError("path 不能为空")
        target = (skill_root / rel).resolve()
        try:
            target.relative_to(skill_root.resolve())
        except ValueError:
            raise HermesAgentError(f"路径不合法：{path}")
        if not target.is_file():
            raise AgentNotFoundError(f"文件 {path} 不存在")
        if target.name == 'SKILL.md' and target.parent == skill_root:
            raise HermesAgentError("根目录的 SKILL.md 不可删除（属于技能元数据）")
        target.unlink()
        return {'path': path, 'deleted': True}

    def toggle_skill(self, name: str, category: str, skill_dir: str, enabled: bool) -> dict:
        self._check_agent_exists(name)
        skill_root = self.get_agent_dir(name) / 'skills' / category / skill_dir
        if not skill_root.is_dir():
            raise AgentNotFoundError(f"技能 {category}/{skill_dir} 不存在")
        meta = self._parse_skill_meta(skill_root / 'SKILL.md')
        display_name = meta.get('name') or skill_dir

        data = self._read_model_config(name)
        skills_cfg = data.setdefault('skills', {})
        if not isinstance(skills_cfg, dict):
            skills_cfg = {}
            data['skills'] = skills_cfg
        disabled = self._normalize_skill_names(skills_cfg.get('disabled'))
        if enabled:
            disabled.discard(display_name)
        else:
            disabled.add(display_name)
        skills_cfg['disabled'] = sorted(disabled)
        target = self.get_agent_dir(name) / 'config.yaml'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                          encoding='utf-8')
        return {'name': display_name, 'enabled': enabled}

    def create_skill(self, name: str, skill_dir: str, category: str = '',
                     description: str = '', content: str = '') -> dict:
        self._check_agent_exists(name)
        skill_dir = (skill_dir or '').strip()
        if not skill_dir:
            raise HermesAgentError("技能名称不能为空")
        if len(skill_dir) > 64:
            raise HermesAgentError("技能名称超过 64 个字符")
        if not SKILL_NAME_PATTERN.match(skill_dir):
            raise HermesAgentError(
                f"技能名称不合法：{skill_dir}（仅允许小写字母、数字、点、下划线、连字符，且以字母或数字开头）")
        category = (category or '').strip()
        if category:
            if '/' in category or '\\' in category:
                raise HermesAgentError("技能分类必须是单个目录名")
            if len(category) > 64 or not SKILL_NAME_PATTERN.match(category):
                raise HermesAgentError(f"技能分类不合法：{category}")
        skill_root = self.get_agent_dir(name) / 'skills' / (category or 'custom') / skill_dir
        if skill_root.exists():
            raise HermesAgentError(f"同名技能已存在：{(category or 'custom')}/{skill_dir}")

        description = (description or '').strip()
        body = (content or '').strip()
        if not body:
            body = f"# {skill_dir}\n\n{description or '在此编写技能的具体指令与流程。'}"
        fm = yaml.safe_dump({'name': skill_dir, 'description': description or skill_dir},
                            allow_unicode=True, sort_keys=False,
                            default_flow_style=False).rstrip()
        skill_md = f"---\n{fm}\n---\n\n{body}\n"
        skill_root.mkdir(parents=True, exist_ok=True)
        (skill_root / 'SKILL.md').write_text(skill_md, encoding='utf-8')
        return {
            'id': f"{category or 'custom'}/{skill_dir}",
            'name': skill_dir,
            'dir_name': skill_dir,
            'category': category or 'custom',
            'description': description,
            'status': 'enabled',
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        }

    def delete_skill(self, name: str, category: str, skill_dir: str) -> dict:
        self._check_agent_exists(name)
        skill_root = self.get_agent_dir(name) / 'skills' / category / skill_dir
        if not skill_root.is_dir():
            raise AgentNotFoundError(f"技能 {category}/{skill_dir} 不存在")
        meta = self._parse_skill_meta(skill_root / 'SKILL.md')
        display_name = meta.get('name') or skill_dir
        shutil.rmtree(skill_root)
        category_dir = skill_root.parent
        if (category_dir.parent.name == 'skills' and category_dir.exists()
                and not any(category_dir.iterdir())):
            category_dir.rmdir()
        data = self._read_model_config(name)
        skills_cfg = data.get('skills')
        if isinstance(skills_cfg, dict):
            disabled = self._normalize_skill_names(skills_cfg.get('disabled'))
            if display_name in disabled:
                disabled.discard(display_name)
                skills_cfg['disabled'] = sorted(disabled)
                target = self.get_agent_dir(name) / 'config.yaml'
                target.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                                  encoding='utf-8')
        return {'name': display_name, 'category': category, 'deleted': True}

    # ==================== 工具 ====================

    def list_tools(self, name: str) -> list:
        """获取工具集列表，优先 hermes_cli 进程内解析，失败时返回空列表

        返回字段（与 ai-center 字段对照）：
        - `name`     : 工具集名（= ai-center CONFIGURABLE_TOOLSETS 第 1 列）
        - `label`    : 中文标签
        - `enabled`  : 该工具集是否启用（与 ai-center toolsets[key]['enabled'] 一致）
        - `sub_tools`: 子工具 [{name, description}, ...]

        前端"已启用工具数" = sum(1 for t in tools if t['enabled']) = 24（与 ai-center
        默认 `tool_count` 一致）；"总工具数" = len(tools) = len(CONFIGURABLE_TOOLSETS)。
        """
        self._check_agent_exists(name)
        cached = self._tools_cache.get(name)
        if cached is not None:
            return cached
        try:
            from hermes_cli.tools_config import (
                CONFIGURABLE_TOOLSETS,
                _get_platform_tools,
            )
        except ImportError:
            logger.debug("hermes_cli.tools_config 不可用，跳过工具解析 agent=%s", name)
            return []
        tools = []
        try:
            with self._with_agent_home(self.get_agent_dir(name)):
                from hermes_cli.config import load_config
                from hermes_cli.plugins import discover_plugins
                from hermes_cli.plugins import get_plugin_toolsets
                try:
                    from hermes_cli.plugins import _clear_plugin_module_cache
                except ImportError:
                    _clear_plugin_module_cache = None
                try:
                    from tools.registry import discover_builtin_tools
                except ImportError:
                    discover_builtin_tools = None
                if discover_builtin_tools is not None:
                    discover_builtin_tools()
                if _clear_plugin_module_cache is not None:
                    _clear_plugin_module_cache()
                discover_plugins(force=True)
                cfg = load_config()
                enabled = _get_platform_tools(cfg, 'cli', include_default_mcp_servers=False)
                tool_label_map = {key: label for key, label, _ in CONFIGURABLE_TOOLSETS}
                reflect_cache: dict = {}
                for key, label, subs_ref in CONFIGURABLE_TOOLSETS:
                    tools.append({
                        'name': key,
                        'label': label,
                        'description': label,
                        'enabled': key in enabled,
                        'sub_tools': self._resolve_sub_tools(subs_ref, tool_label_map, reflect_cache),
                    })
                for ts_item in get_plugin_toolsets():
                    if not ts_item or not isinstance(ts_item, tuple) or len(ts_item) < 2:
                        continue
                    ts_key = ts_item[0]
                    meta = ts_item[1]
                    # 兼容两种形态：(key, (label, desc)) 或 (key, label, desc)
                    if isinstance(meta, tuple):
                        label = meta[0]
                        desc = meta[1] if len(meta) > 1 else ''
                    elif isinstance(meta, dict):
                        label = meta.get('label') or ts_key
                        desc = meta.get('description') or ''
                    else:
                        label = str(meta)
                        desc = ''
                    tools.append({
                        'name': ts_key,
                        'label': label,
                        'description': desc or label,
                        'enabled': ts_key in enabled,
                    })
                logger.debug("list_tools agent=%s 解析成功: %d 个工具, enabled=%s",
                             name, len(tools), enabled)
        except Exception as e:
            logger.warning("list_tools 进程内解析失败 agent=%s: %s", name, e, exc_info=True)
            return []
        # 解析成功才缓存，避免首次失败把 0 缓存住
        self._tools_cache[name] = tools
        return tools

    @staticmethod
    def _resolve_sub_tools(weak_subs, tool_label_map: dict,
                           reflect_cache: dict) -> list:
        """解析工具集引用的子工具为 {name, description} 列表

        CONFIGURABLE_TOOLSETS 第 3 列三种形式：
        - str（强引用逗号串）：如 "web_search, web_extract"，按 "," 拆为 list
        - list/tuple 强引用：[(tool_name, desc), ...]
        - 字符串弱引用（描述性文案）：整段直接当 desc 用

        同时尝试从 hermes 工具库反射出工具完整的 description（一次只反射一次，
        用 reflect_cache 缓存避免重复 import）。
        """
        # 工具描述反射缓存（agent 级别）从 tools.registry.registry 反射
        # ToolEntry 实例的 description 字段（register() 时每个 tool 填写的简介）。
        def _try_get_tool_desc(tname: str) -> str:
            if not tname:
                return ''
            if tname in reflect_cache:
                return reflect_cache[tname]
            desc = ''
            try:
                from tools import registry as _tools_registry
                entry = _tools_registry.registry.get_entry(tname)
                if entry is not None:
                    desc = (getattr(entry, 'description', '') or '').strip()
            except Exception:
                desc = ''
            reflect_cache[tname] = desc
            return desc

        # 归一化 weak_subs 为 list[tuple(str, desc)] items
        if isinstance(weak_subs, str):
            items = [s.strip() for s in weak_subs.split(',') if s.strip()]
        elif isinstance(weak_subs, (list, tuple)):
            items = list(weak_subs)
        else:
            items = [weak_subs] if weak_subs else []

        result = []
        for entry in items:
            if isinstance(entry, (list, tuple)):
                if not len(entry):
                    continue
                first = entry[0]
                second = entry[1] if len(entry) > 1 else None
                # 'list:' 前缀的工具集强引用
                if isinstance(first, str) and first.startswith('list:'):
                    tname = first[5:]
                    result.append({
                        'name': tname,
                        'description': _try_get_tool_desc(tname) or (second or '').strip(),
                    })
                # 工具集的强引用：是另一个已知 toolset 的 name
                elif isinstance(first, str) and first in tool_label_map:
                    result.append({
                        'name': first,
                        'description': _try_get_tool_desc(first) or (second or '').strip(),
                    })
                else:
                    name = first if isinstance(first, str) else str(first)
                    description = (
                        _try_get_tool_desc(name)
                        or (second if isinstance(second, str) else '').strip()
                    )
                    result.append({'name': name, 'description': description})
            else:
                # 纯字符串列表项：作为单个工具名处理，desc 走工具库反射
                candidate = str(entry).strip() if isinstance(entry, str) else str(entry)
                desc = _try_get_tool_desc(candidate)
                result.append({'name': candidate, 'description': desc})
        return result

    def _get_tool_count(self, name: str) -> int:
        """启用工具数 — 与 ai-center 字段语义对齐（按"已启用子工具"计）：
        - 默认智能体：enabled 子工具 ≈ len(CONFIGURABLE_TOOLSETS) ≈ 24
        - c2default 等自定义：≈ 47（子工具全启用），停用部分后自动减少
        - hermes_cli 不可解析时返回 0（前端显示 0，避免误显 24 / 48 等不一致值）
        """
        tools = self.list_tools(name)
        if not tools:
            return 0
        try:
            with self._with_agent_home(self.get_agent_dir(name)):
                from hermes_cli.config import load_config
                from hermes_cli.tools_config import _get_platform_tools
                cfg = load_config()
                enabled = set(_get_platform_tools(cfg, 'cli', include_default_mcp_servers=False))
        except Exception:
            # hermes_cli 不可解析：返回 0（前端显示 0，避免误显错误值）
            return 0
        count = 0
        for t in tools:
            if not t.get('enabled'):
                continue
            subs = t.get('sub_tools') or []
            if not subs:
                # 单个工具集就是一个工具（plugin toolset）：判断其自身 key 是否启用
                if t.get('name') in enabled:
                    count += 1
                continue
            for sub in subs:
                sub_name = sub.get('name') if isinstance(sub, dict) else str(sub)
                if sub_name in enabled:
                    count += 1
        return count

    def _get_media_dir(self) -> Path:
        """媒体文件存储目录（data_dir/hermes_media）"""
        d = project_config.data_dir() / 'hermes_media'
        d.mkdir(parents=True, exist_ok=True)
        return d

    def read_config_yaml(self, name: str) -> dict:
        """读取完整 config.yaml 内容"""
        self._check_agent_exists(name)
        content = self._read_file(self.get_agent_dir(name), 'config.yaml')
        if not content:
            return {}
        try:
            data = yaml.safe_load(content) or {}
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}

    def save_config_yaml(self, name: str, content: str,
                         label: str = '', note: str = '') -> dict:
        """保存 config.yaml 并记录版本历史

        Args:
            name:    智能体名称
            content: YAML 原文
            label:   版本标签（如 "v3" 或 "模型切换"）
            note:    备注说明
        """
        self._check_agent_exists(name)
        agent_dir = self.get_agent_dir(name)
        target = agent_dir / 'config.yaml'

        # 验证 YAML 格式
        try:
            yaml.safe_load(content)
        except yaml.YAMLError as e:
            raise HermesAgentError(f"YAML 格式错误：{e}")

        # 写入文件
        target.write_text(content, encoding='utf-8')

        # config.yaml 改了 tools.* 字段，工具数量需要重算
        self._invalidate_tools_cache()

        # 记录版本
        self._save_config_version(name, content, label, note)
        return {'name': name, 'version': len(self._list_config_versions(name))}

    def _save_config_version(self, name: str, content: str,
                             label: str = '', note: str = '') -> None:
        """将当前配置内容存入 DB"""
        import database
        from datetime import datetime as dt
        now = dt.now().strftime('%Y-%m-%d %H:%M:%S')
        with database.write_lock():
            conn = database.get_connection()
            with conn:
                conn.execute(
                    f"INSERT INTO agent_config_history (agent_name, version_label, note, content, created_at) "
                    f"VALUES (?, ?, ?, ?, ?)",
                    (name, label or f'v{self._get_config_version_count(name) + 1}',
                     note or '', content, now)
                )

    def _get_config_version_count(self, name: str) -> int:
        import database
        conn = database.get_connection()
        row = conn.execute(
            f"SELECT MAX(id) as max_id FROM agent_config_history WHERE agent_name = ?",
            (name,)
        ).fetchone()
        return row['max_id'] or 0 if row else 0

    def _list_config_versions(self, name: str) -> list:
        import database
        conn = database.get_connection()
        rows = conn.execute(
            f"SELECT id, version_label, note, content, created_at "
            f"FROM agent_config_history WHERE agent_name = ? ORDER BY id DESC",
            (name,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_config_history(self, name: str) -> list:
        """获取 config.yaml 的版本历史（倒序）"""
        self._check_agent_exists(name)
        versions = self._list_config_versions(name)
        history = []
        for i, v in enumerate(versions):
            history.append({
                'version_id': v['id'],
                'label': v['version_label'],
                'note': v['note'],
                'created_at': v['created_at'],
                'is_current': i == 0,
            })
        return history

    def get_config_version_content(self, name: str, version_id: int) -> str:
        """获取指定版本的 config.yaml 内容"""
        self._check_agent_exists(name)
        import database
        conn = database.get_connection()
        row = conn.execute(
            f"SELECT content FROM agent_config_history WHERE agent_name = ? AND id = ?",
            (name, version_id)
        ).fetchone()
        if not row:
            raise AgentNotFoundError(f"版本 {version_id} 不存在")
        return row['content']

    def rollback_config(self, name: str, version_id: int) -> dict:
        """回退 config.yaml 到指定版本"""
        self._check_agent_exists(name)
        content = self.get_config_version_content(name, version_id)
        # 回退本身也记录一个版本
        self.save_config_yaml(name, content, label='rollback', note=f'回退到版本 {version_id}')
        return self.read_config_yaml(name)

    def toggle_tool(self, name: str, tool_name: str, enabled: bool) -> dict:
        """启用/停用工具集 — 写入 config.yaml 的 platform_toolsets

        参考 ai-center hermes_agent.service 的 toggle_tool 实现：
        - 状态未变化时不写盘，直接返回 updated=False
        - 写盘后主动刷新 hermes_cli 全局缓存（_cache_refresh），
          避免缓存 key 按 HERMES_HOME 命中旧值
        """
        self._check_agent_exists(name)
        try:
            from hermes_cli.tools_config import (
                _get_effective_configurable_toolsets,
                _get_platform_tools,
                _save_platform_tools,
                _toolset_configuration_platform,
            )
        except ImportError as e:
            raise HermesAgentError(f"hermes CLI 模块不可用：{e}")
        valid = {ts_key for ts_key, _, _ in _get_effective_configurable_toolsets()}
        if tool_name not in valid:
            raise HermesAgentError(f"未知的工具集：{tool_name}")
        agent_dir = self.get_agent_dir(name)
        with self._with_agent_home(agent_dir):
            from hermes_cli.config import load_config
            data = load_config()
            platform = _toolset_configuration_platform(tool_name)
            enabled_set = set(
                _get_platform_tools(data, platform, include_default_mcp_servers=False)
            )
            changed = False
            if enabled:
                if tool_name not in enabled_set:
                    enabled_set.add(tool_name)
                    changed = True
            else:
                if tool_name in enabled_set:
                    enabled_set.discard(tool_name)
                    changed = True
            if not changed:
                # 状态未变化，不写盘
                return {
                    "name": tool_name,
                    "enabled": enabled,
                    "updated": False,
                    "platform": platform,
                }
            _save_platform_tools(data, platform, enabled_set)
            # 写盘成功后主动刷新一次全局缓存。这里必须再切回智能体目录外的
            # HERMES_HOME 读一次，原因是当前进程内 env 已被
            # _with_agent_home(agent_dir) 改写，CONFIGURE_REGISTRY 缓存 key
            # 用的是当前 HERMES_HOME（智能体目录）。若只更新智能体目录的文件
            # 而不处理默认路径的缓存，管理端、开放 API、各内核
            # 的"当前生效工具集"在主动刷新前仍然会读到旧值。
            # 这里 best-effort：失败不影响本次切换结果返回。
            try:
                self._cache_refresh()
            except Exception:
                pass
            return {
                "name": tool_name,
                "enabled": enabled,
                "updated": True,
                "platform": platform,
            }
        return {"name": tool_name, "enabled": enabled, "updated": bool(changed)}

    def _cache_refresh(self):
        """best-effort 刷新 hermes_cli 进程内配置缓存

        切回智能体主 hermes_home 读一次，让 HermesAgentService 主进程
        下次查询的"当前生效工具集"即可拿到最新值，无需等 TTL 过期。
        """
        with self._with_agent_home(self.hermes_home):
            try:
                from hermes_cli.tools_config import _get_effective_configurable_toolsets
                _get_effective_configurable_toolsets()
            except Exception as e:
                logger.debug("_cache_refresh 失败（不影响主流程）：%s", e)

    # ==================== 对话（Talk） ====================

    CONVERSATION_SOURCE = 'app'

    def _open_conversation_db(self, name: str):
        """打开智能体会话数据库（state.db，不存在时创建）"""
        from hermes_state import SessionDB
        db_path = self.get_agent_dir(name) / 'state.db'
        return SessionDB(db_path=db_path)

    def create_conversation(self, name: str, title: str = '',
                            user_id: str = '', role: str = '',
                            user_name: str = '', access_token: str = '',
                            file_ids: Optional[list] = None,
                            form_record_id: int = None,
                            skill_hint: str = '',
                            web_knowledgebase_ids: Optional[list] = None,
                            conversations: Optional[list] = None,
                            toolsets: Optional[list] = None,
                            optimal_mcp_servers: Optional[list] = None,
                            frontend_version: str = '',
                            provider: str = '', base_url: str = '',
                            api_key: str = '', api_mode: str = '',
                            model: str = '', user_id_extra: str = '',
                            hermes_source: str = '') -> dict:
        """创建对话会话，写入 state.db

        参考 ai-center hermes_agent.service.create_conversation
        """
        self._check_agent_exists(name)
        session_id = f"api_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        model = model or (self.get_model_config(name).get('model') or '')
        db = self._open_conversation_db(name)
        try:
            db.create_session(
                session_id=session_id,
                source=self.CONVERSATION_SOURCE,
                model=model or None,
                profile_name=name,
                cwd=str(self.get_agent_dir(name)),
            )
            final_title = ''
            if title:
                final_title = str(title).strip()[:80] or '新对话'
                try:
                    db.set_session_title(session_id, final_title)
                except Exception:
                    # Hermes state.db 要求 title 全局唯一；多会话使用同名标题时追加短后缀
                    final_title = f"{final_title[:70]} · {uuid.uuid4().hex[:6]}"
                    try:
                        db.set_session_title(session_id, final_title)
                    except Exception as e:
                        logger.warning('设置 Hermes 会话标题失败: %s', e)
                        final_title = title
        finally:
            db.close()
        return {
            'session_id': session_id,
            'title': final_title or title or '新对话',
            'model': model,
            'agent_name': name,
        }

    def list_conversations(self, name: str, limit: int = 20, offset: int = 0,
                           search: str = '') -> dict:
        """获取会话列表（按最近活跃时间倒序，含 preview / 消息数）"""
        self._check_agent_exists(name)
        db_path = self.get_agent_dir(name) / 'state.db'
        if not db_path.exists():
            return {'data': [], 'total': 0}
        db = self._open_conversation_db(name)
        try:
            sessions = db.list_sessions_rich(
                source=self.CONVERSATION_SOURCE,
                limit=limit, offset=offset,
                order_by_last_active=True,
                search_query=search or None,
                compact_rows=True,
            )
        finally:
            db.close()
        data = [
            {
                'session_id': item.get('id'),
                'title': item.get('title') or item.get('preview') or '新对话',
                'preview': item.get('preview') or '',
                'model': item.get('model') or '',
                'message_count': item.get('message_count') or 0,
                'started_at': item.get('started_at'),
                'last_active': item.get('last_active'),
            }
            for item in (sessions or [])
        ]
        return {'data': data, 'total': len(data)}

    def get_conversation(self, name: str, session_id: str) -> Optional[dict]:
        """获取会话详情"""
        self._check_agent_exists(name)
        db = self._open_conversation_db(name)
        try:
            resolved = db.resolve_session_id(session_id) or session_id
            return db.get_session(resolved)
        finally:
            db.close()

    def get_conversation_messages(self, name: str, session_id: str,
                                  limit: Optional[int] = None,
                                  offset: int = 0) -> dict:
        """获取会话历史消息（含 tool_calls 聚合）"""
        self._check_agent_exists(name)
        db_path = self.get_agent_dir(name) / 'state.db'
        if not db_path.exists():
            return {'data': [], 'total': 0}
        db = self._open_conversation_db(name)
        try:
            resolved = db.resolve_session_id(session_id) or session_id
            messages = db.get_messages(resolved, limit=limit, offset=offset)
        finally:
            db.close()

        # 聚合 tool_call 结果，回填到 assistant.tool_calls
        tool_result_by_id: dict = {}
        for msg in (messages or []):
            if msg.get('role') == 'tool':
                tcid = msg.get('tool_call_id') or ''
                if tcid:
                    tool_result_by_id[tcid] = msg.get('content') or ''

        data = []
        for msg in (messages or []):
            role = msg.get('role')
            if role not in ('user', 'assistant'):
                continue
            item = {
                'id': msg.get('id'),
                'role': role,
                'content': msg.get('content') or '',
                'timestamp': msg.get('timestamp'),
            }
            tcs = msg.get('tool_calls') or []
            if isinstance(tcs, list):
                enriched = []
                for tc in tcs:
                    if not isinstance(tc, dict):
                        continue
                    tcid = tc.get('id') or tc.get('tool_call_id') or ''
                    fn_name = tc.get('tool_name') or ''
                    fn_args = tc.get('tool_args') or ''
                    result = tool_result_by_id.get(tcid)
                    if not fn_name:
                        fn = tc.get('function') or {}
                        fn_name = fn.get('name') or tc.get('name') or ''
                        fn_args = fn.get('arguments') or fn.get('args') or ''
                    enriched.append({
                        'id': tcid,
                        'name': fn_name,
                        'arguments': fn_args,
                        'result': result,
                    })
                if enriched:
                    item['tool_calls'] = enriched
            data.append(item)
        return {'data': data, 'total': len(data)}

    def delete_conversation(self, name: str, session_id: str) -> dict:
        """删除会话"""
        self._check_agent_exists(name)
        db = self._open_conversation_db(name)
        try:
            resolved = db.resolve_session_id(session_id) or session_id
            deleted = db.delete_session(
                resolved, sessions_dir=self.get_agent_dir(name) / 'sessions'
            )
        finally:
            db.close()
        if not deleted:
            raise AgentNotFoundError(f"会话不存在：{session_id}")
        return {'session_id': session_id, 'deleted': True}

    def _resolve_agent_runtime(self, name: str, model_override: dict = None) -> dict:
        """解析智能体运行时（provider/base_url/api_key/api_mode）。

        model_override 由调用方（如智能填报）传入模型库默认文本模型，
        用于让单次对话使用模型库当前配置，而不依赖磁盘上的 config.yaml。
        格式为 {'model', 'api_key', 'url'}；字段不全时回退到原有读取逻辑。
        """
        from hermes_cli.runtime_provider import resolve_runtime_provider
        ov = model_override or {}
        ov_model = str(ov.get('model') or '').strip()
        ov_key = str(ov.get('api_key') or '').strip()
        ov_url = str(ov.get('url') or '').strip()
        if ov_model and ov_key and ov_url:
            model, api_key, url = ov_model, ov_key, ov_url
        else:
            model, api_key, url = self._read_model_credentials(name)
            # 子 profile 缺少凭据时继承 default
            if (not api_key or not url) and name != DEFAULT_AGENT_NAME:
                fb_model, fb_key, fb_url = self._read_model_credentials(DEFAULT_AGENT_NAME)
                api_key = api_key or fb_key
                url = url or fb_url
                model = model or fb_model
        if not url or not api_key:
            raise HermesAgentError(f"智能体 {name} 未配置模型凭据（api_key/base_url），请先完成模型配置")
        with self._with_agent_home(self.get_agent_dir(name)):
            runtime = resolve_runtime_provider(
                requested='custom',
                target_model=model or None,
                explicit_base_url=url,
                explicit_api_key=api_key,
            )
        return runtime

    def _get_platform_config(self, name: str) -> dict:
        """读取智能体平台配置（toolsets / fallback）"""
        from hermes_cli.config import load_config
        from hermes_cli.fallback_config import get_fallback_chain
        from hermes_cli.tools_config import _get_platform_tools
        with self._with_agent_home(self.get_agent_dir(name)):
            cfg = load_config()
            toolsets = sorted(_get_platform_tools(cfg, 'cli'))
            fallback = get_fallback_chain(cfg)
        return {'config': cfg, 'toolsets': toolsets, 'fallback': fallback}

    def chat_stream_gen(self, name: str, session_id: str, message: str,
                        user_id: str = '', user_role: str = '',
                        user_name: str = '', system_message: str = '',
                        model_override: dict = None):
        """流式对话 — yields (type, payload)

        type 包括 thinking / text / tool_start / tool_result / clarify。
        system_message 会作为 Hermes run_conversation 的 system prompt 注入。
        model_override 让单次对话改用指定模型凭据（模型库默认文本模型）。
        """
        self._check_agent_exists(name)
        if not message or not message.strip():
            raise HermesAgentError("消息内容不能为空")
        runtime = self._resolve_agent_runtime(name, model_override)
        ov = model_override or {}
        model = (str(ov.get('model') or '').strip()
                 or self.get_model_config(name).get('model') or '')
        platform_cfg = self._get_platform_config(name)
        agent_dir = self.get_agent_dir(name)

        import queue as _queue
        IDLE_TIMEOUT = 75  # 单帧最长等待（秒），超时切本地兜底答复
        chunk_queue: "_queue.Queue" = _queue.Queue()
        done_marker = object()
        error_box: list = []

        def _safe(jsonable):
            try:
                import json as _json
                _json.dumps(jsonable, ensure_ascii=False, default=str)
                return jsonable
            except Exception:
                return str(jsonable)

        with self._with_agent_home(agent_dir):
            from run_agent import AIAgent
            from hermes_cli.plugins import discover_plugins
            from tools.registry import discover_builtin_tools
            discover_builtin_tools()
            discover_plugins(force=True)

            db = self._open_conversation_db(name)
            resolved = db.resolve_session_id(session_id) or session_id
            history = db.get_messages_as_conversation(resolved, repair_alternation=True)

            # Hermes 把思考过程写在 <think>...</think> 中；这里拆成独立的
            # thinking 事件，前端可以流式打印「思考过程」。
            think_state = {'inside': False, 'buf': ''}

            def _flush_delta(kind: str, content: str):
                if content:
                    chunk_queue.put((kind, content))

            def _on_delta(text):
                if not text:
                    return
                buf = think_state['buf'] + text
                out_think = ''
                out_text = ''
                while buf:
                    if think_state['inside']:
                        idx = buf.find('</think>')
                        if idx >= 0:
                            out_think += buf[:idx]
                            buf = buf[idx + len('</think>'):]
                            think_state['inside'] = False
                        else:
                            # 保留尾部若干字符，防止标签被拆到两个 chunk
                            keep = len('</think>') - 1
                            if len(buf) > keep:
                                out_think += buf[:-keep]
                                buf = buf[-keep:]
                            break
                    else:
                        idx = buf.find('<think>')
                        if idx >= 0:
                            out_text += buf[:idx]
                            buf = buf[idx + len('<think>'):]
                            think_state['inside'] = True
                        else:
                            keep = len('<think>') - 1
                            if len(buf) > keep:
                                out_text += buf[:-keep]
                                buf = buf[-keep:]
                            break
                think_state['buf'] = buf
                _flush_delta('thinking', out_think)
                _flush_delta('text', out_text)

            def _on_delta_flush():
                rest = think_state.get('buf', '')
                think_state['buf'] = ''
                if rest:
                    _flush_delta('thinking' if think_state['inside'] else 'text', rest)

            def _on_clarify(question, choices=None):
                options = [str(c) for c in (choices or []) if c is not None]
                chunk_queue.put(('clarify', _safe({'question': question, 'options': options})))
                if options:
                    return (f"[交互模式：已向用户抛出澄清问题。用户可选 {options}。"
                            f"请在收到用户选择之前停止后续步骤，等待用户答复。]")
                return "[交互模式：已向用户抛出澄清问题。请等待用户答复后再继续。]"

            def _on_tool_start(tool_call_id, function_name, function_args):
                args_text = _stringify_tool_value(function_args)
                if len(args_text) > 1200:
                    args_text = args_text[:1200] + f"...（已截断 {len(args_text) - 1200} 字符）"
                chunk_queue.put(('tool_start', _safe({
                    'tool_call_id': tool_call_id,
                    'name': function_name,
                    'label': tool_label(function_name),
                    'arguments': args_text,
                })))

            def _on_tool_complete(tool_call_id, function_name, function_args, function_result):
                result_text = _stringify_tool_value(function_result)
                if len(result_text) > 4000:
                    result_text = result_text[:4000] + f"...（已截断 {len(result_text) - 4000} 字符）"
                args_text = _stringify_tool_value(function_args)
                if len(args_text) > 1200:
                    args_text = args_text[:1200] + f"...（已截断 {len(args_text) - 1200} 字符）"
                chunk_queue.put(('tool_result', _safe({
                    'tool_call_id': tool_call_id,
                    'name': function_name,
                    'label': tool_label(function_name),
                    'arguments': args_text,
                    'result': result_text,
                })))

            agent = AIAgent(
                api_key=runtime.get('api_key'),
                base_url=runtime.get('base_url'),
                provider=runtime.get('provider'),
                api_mode=runtime.get('api_mode'),
                model=model,
                enabled_toolsets=platform_cfg['toolsets'],
                quiet_mode=True,
                platform='cli',
                session_db=db,
                session_id=resolved,
                clarify_callback=_on_clarify,
                tool_start_callback=_on_tool_start,
                tool_complete_callback=_on_tool_complete,
            )
            logger.info(
                "chat_stream agent_start agent=%s session_id=%s toolsets=%s",
                name, resolved, platform_cfg['toolsets'],
            )
            agent.suppress_status_output = True
            agent.stream_delta_callback = None
            agent.tool_gen_callback = None

            def _worker():
                try:
                    result = agent.run_conversation(
                        user_message=message,
                        system_message=system_message or None,
                        conversation_history=history or None,
                        stream_callback=_on_delta,
                    )
                    if isinstance(result, dict) and result.get('failed'):
                        detail = (result.get('error')
                                  or result.get('failure_reason')
                                  or result.get('final_response')
                                  or '未知错误')
                        error_box.append(HermesAgentError(str(detail)))
                except Exception as exc:  # noqa: BLE001
                    error_box.append(exc)
                finally:
                    try:
                        _on_delta_flush()
                    except Exception:
                        pass
                    chunk_queue.put(done_marker)

            worker = threading.Thread(target=_worker, daemon=True)
            worker.start()

            try:
                while True:
                    try:
                        chunk = chunk_queue.get(timeout=IDLE_TIMEOUT)
                    except _queue.Empty:
                        # 模型长时间无输出：抛给上层切本地兜底，避免前端一直停在"思考中"
                        raise HermesAgentError(f'模型响应超时（{IDLE_TIMEOUT}s 无输出）') from None
                    if chunk is done_marker:
                        break
                    yield chunk
            finally:
                worker.join(timeout=5)
                try:
                    session_messages = getattr(agent, '_session_messages', None)
                    if isinstance(session_messages, list):
                        agent.shutdown_memory_provider(session_messages)
                    else:
                        agent.shutdown_memory_provider()
                except Exception:
                    pass
                try:
                    agent.close()
                except Exception:
                    pass
                db.close()

        if error_box:
            raise HermesAgentError(f"对话执行失败：{error_box[0]}")

    def chat_single_turn(self, name: str, session_id: str, message: str,
                         file_id: str = '', user_id: str = '',
                         save_console: bool = False,
                         persist_history: bool = True,
                         save_source: str = 'open_http',
                         hermes_source: str = 'app',
                         user_role: str = '', user_name: str = '',
                         system_message: str = '') -> tuple:
        """整轮对话：聚合 chat_stream_gen 的全部增量输出，返回纯文本 + metadata"""
        self._check_agent_exists(name)
        if not message or not message.strip():
            raise HermesAgentError("消息内容不能为空")
        acc = []
        try:
            for kind, payload in self.chat_stream_gen(
                name, session_id, message,
                user_id=user_id, user_role=user_role, user_name=user_name,
                system_message=system_message,
            ):
                if kind == 'text':
                    acc.append(payload)
        except Exception as exc:
            raise exc
        text = ''.join(acc).strip()
        # state.db 是真实完成的会话 id，前端拿到后回传可继续多轮
        resolved_session_id = session_id
        try:
            db = self._open_conversation_db(name)
            try:
                resolved_session_id = db.resolve_session_id(session_id) or session_id
            finally:
                db.close()
        except Exception:
            pass
        model = self.get_model_config(name).get('model') or ''
        metadata = {
            'session_id': resolved_session_id,
            'model': model,
            'user_id': user_id,
        }
        return text, metadata


# 单例（守护式懒加载）
_service: Optional[HermesAgentService] = None


def get_service() -> HermesAgentService:
    global _service
    if _service is None:
        import logging as _logging
        _logging.getLogger('agent_service.hermes').setLevel(
            _logging.INFO
        )
        _service = HermesAgentService()
    return _service
