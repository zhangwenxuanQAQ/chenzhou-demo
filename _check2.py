import sys, os
os.chdir(r'e:\project_git\chenzhou-demo\backend')
sys.path.insert(0, r'e:\project_git\chenzhou-demo\backend')

# Test for default (HERMES_HOME = F:\hermes_data)
os.environ['HERMES_HOME'] = r'F:\hermes_data'
from hermes_cli.tools_config import CONFIGURABLE_TOOLSETS
from hermes_cli.config import load_config
from hermes_cli.plugins import discover_plugins, get_plugin_toolsets

discover_plugins(force=True)
cfg = load_config()
plugin_toolsets = get_plugin_toolsets()
builtin_keys = {t[0] for t in CONFIGURABLE_TOOLSETS}
extra = [t for t in plugin_toolsets if t[0] not in builtin_keys]
print('default (HERMES_HOME=F:/hermes_data):', len(builtin_keys) + len(extra))

# Test for test-dev (HERMES_HOME = F:\hermes_data\profiles\test-dev)
os.environ['HERMES_HOME'] = r'F:\hermes_data\profiles\test-dev'
# Need to clear module cache to re-scan
import hermes_cli.plugins as _p
# Reset _registered singletons list if exists
if hasattr(_p, '_plugin_tool_names'):
    _p._plugin_tool_names.clear()
if hasattr(_p, '_plugin_toolset_info'):
    _p._plugin_toolset_info.clear()
if hasattr(_p, '_registered'):
    _p._registered.clear()
discover_plugins(force=True)
cfg = load_config()
plugin_toolsets = get_plugin_toolsets()
extra = [t for t in plugin_toolsets if t[0] not in builtin_keys]
print('test-dev (HERMES_HOME=profile dir):', len(builtin_keys) + len(extra), plugin_toolsets)
