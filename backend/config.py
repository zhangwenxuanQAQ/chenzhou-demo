"""
Unified config loader for the platform.
Reads config.yaml from project root. Falls back to defaults if file is missing.
"""
import os

# Project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(PROJECT_ROOT, 'config.yaml')

# Defaults (used when config.yaml is missing or keys are absent)
DEFAULTS = {
    'backend': {
        'host': '0.0.0.0',
        'port': 8301,
    },
    'frontend': {
        'port': 8300,
    },
    'data': {
        'dir': './data',
    },
    'hermes': {
        'home': './hermes-home',
        'hermes_bin': '',
    },
    'auth': {
        'default_admin': {
            'username': 'admin',
            'password': '123456',
            'display_name': '系统管理员',
            'role': 'admin',
        },
    },
    'logging': {
        'level': 'INFO',
        'file': '',
    },
    'database': {
        'db_file': 'app.db',
    },
}


def _parse_simple_yaml(content: str) -> dict:
    """Very simple YAML parser: handles nested dicts with 2-space indent + flat scalars."""
    result = {}
    stack = [(-1, result)]  # (indent_level, dict)

    for raw_line in content.splitlines():
        # Strip comments (naive: only trailing after value)
        line = raw_line.rstrip()
        if not line or line.strip().startswith('#'):
            continue

        indent = len(line) - len(line.lstrip(' '))
        stripped = line.strip()
        if ':' not in stripped:
            continue

        key, _, value = stripped.partition(':')
        key = key.strip()
        value = value.strip()
        # Strip inline comment
        if value and value.startswith('#'):
            value = ''
        elif ' #' in value:
            value = value.split(' #')[0].strip()

        # Strip quotes
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]

        # Pop stack to find parent
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1] if stack else result

        if value == '':
            # Nested dict
            child = {}
            parent[key] = child
            stack.append((indent, child))
        else:
            # Try int
            try:
                value = int(value)
            except (ValueError, TypeError):
                pass
            except Exception:
                pass
            parent[key] = value

    return result


def _load_yaml(path: str) -> dict:
    """Load YAML; try PyYAML first, fall back to simple parser."""
    if not os.path.exists(path):
        return {}
    # Use PyYAML if available
    try:
        import yaml
        with open(path, encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        pass
    except Exception:
        pass
    # Fallback: manual parse
    with open(path, encoding='utf-8') as f:
        return _parse_simple_yaml(f.read())


def _deep_merge(base: dict, override: dict) -> dict:
    """Merge override into base (does not mutate base)."""
    result = dict(base)
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


_config_cache = None


def load_config() -> dict:
    """Load and cache config.yaml."""
    global _config_cache
    if _config_cache is not None:
        return _config_cache
    raw = _load_yaml(CONFIG_FILE)
    config = _deep_merge(DEFAULTS, raw)
    # Resolve relative paths to absolute
    data_dir = config.get('data', {}).get('dir', './data')
    if not os.path.isabs(data_dir):
        config['data']['dir'] = os.path.join(PROJECT_ROOT, data_dir)
    hermes_home = config.get('hermes', {}).get('home', './hermes-home')
    if not os.path.isabs(hermes_home):
        config['hermes']['home'] = os.path.join(PROJECT_ROOT, hermes_home)
    _config_cache = config
    return config


# ── Convenience accessors ─────────────────────────────

def backend_port() -> int:
    return int(load_config().get('backend', {}).get('port', 8301))

def backend_host() -> str:
    return str(load_config().get('backend', {}).get('host', '0.0.0.0'))

def frontend_port() -> int:
    return int(load_config().get('frontend', {}).get('port', 8300))

def data_dir() -> str:
    return str(load_config().get('data', {}).get('dir', './data'))

def db_path() -> str:
    dd = data_dir()
    db_file = load_config().get('database', {}).get('db_file', 'app.db')
    return os.path.join(dd, db_file)

def hermes_home() -> str:
    return str(load_config().get('hermes', {}).get('home', './hermes-home'))

def log_level() -> str:
    return str(load_config().get('logging', {}).get('level', 'INFO'))

def default_admin() -> dict:
    return load_config().get('auth', {}).get('default_admin', {})
