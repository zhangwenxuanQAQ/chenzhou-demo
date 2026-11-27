import sys, os, logging
logging.basicConfig(level=logging.DEBUG)
os.chdir(r'e:\project_git\chenzhou-demo\backend')
sys.path.insert(0, r'e:\project_git\chenzhou-demo\backend')

import config  # project config
import services.agent_service as svc

s = svc.get_service()
for name in ['default', 'gov_test', 'test-dev']:
    tools = s.list_tools(name)
    print(f'{name}: {len(tools)} tools')
    if tools:
        print(f'  first 5: {[t["name"] for t in tools[:5]]}')
