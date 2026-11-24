import urllib.request, json, sys, os
sys.path.insert(0, r'e:\project_git\chenzhou-demo\backend')
os.chdir(r'e:\project_git\chenzhou-demo\backend')
import yaml
from pathlib import Path

key = 'SO9bv4poWZFFmh8z54sm_RHqHUnTHK_zVdmzQYp58V0'

# Test GET agent detail
print("=== GET /api/agents/{name} ===")
for name in ['default', 'gov_test', 'test-dev']:
    req = urllib.request.Request(
        'http://localhost:8301/api/agents/' + name,
        headers={'X-API-Key': key}
    )
    try:
        resp = urllib.request.urlopen(req)
        data = json.loads(resp.read().decode())
        d = data.get('data', {})
        print(name + ': ' + str(resp.status) + ' keys=' + str(list(d.keys())[:10]))
    except urllib.error.HTTPError as e:
        print(name + ': ERROR ' + str(e.code) + ' ' + e.read().decode()[:300])

# Inspect agent config sections
print("\n=== config.yaml agent sections ===")
home = Path(r'F:\hermes_data')
for name, path in [('default', home), ('gov_test', home/'profiles/gov_test'), ('test-dev', home/'profiles/test-dev')]:
    cfg_file = path / 'config.yaml'
    if not cfg_file.exists():
        print(name + ': no config.yaml')
        continue
    cfg = yaml.safe_load(cfg_file.read_text(encoding='utf-8'))
    agent_cfg = cfg.get('agent', {})
    print(name + ':')
    for k, v in agent_cfg.items():
        if isinstance(v, list):
            print('  ' + k + ': [' + str(len(v)) + ' items]')
        else:
            print('  ' + k + ': ' + repr(v))
