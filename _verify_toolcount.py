"""Check tool_count for c2default — verify it equals 47 (sub-tool count) not 24 (toolset count)"""
import os, sys, json

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ['HERMES_HOME'] = 'F:/hermes_data'

import backend.config as cfg
cfg.ensure_dirs()
from services.agent_service import get_service
svc = get_service()

players = [a['name'] for a in svc.list_agents()]
print(f"agents: {players}")
for name in players:
    try:
        tools = svc.list_tools(name)
        enabled_ts = sum(1 for t in tools if t.get('enabled'))
        enabled_st = sum(1 for t in tools if t.get('enabled')
                         for s in (t.get('sub_tools') or []) if s.get('name'))
        try:
            count = svc._get_tool_count(name)
        except Exception as e:
            count = f"ERR: {e}"
        print(f"  {name:12} toolsets={enabled_ts:2}  sub_tools={enabled_st:2}  count={count}")
    except Exception as e:
        print(f"  {name:12} list_tools ERR: {e}")
