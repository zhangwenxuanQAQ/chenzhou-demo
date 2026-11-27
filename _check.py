import urllib.request, json

key = 'SO9bv4poWZFFmh8z54sm_RHqHUnTHK_zVdmzQYp58V0'

def get(p):
    req = urllib.request.Request('http://localhost:8301' + p, headers={'X-API-Key': key})
    return json.loads(urllib.request.urlopen(req).read().decode())

# list agents - check tool_count
data = get('/api/agents/')
print('=== agent list (name + tool_count) ===')
for a in data.get('data', []):
    print(f"  {a['name']}: tool_count={a.get('tool_count')}")

# per-agent detail
print()
print('=== agent detail (tool_count) ===')
for name in ['default', 'gov_test', 'test-dev']:
    d = get(f'/api/agents/{name}')
    print(f"  {name}: tool_count={d.get('data', {}).get('tool_count')}")

# list_tools
print()
print('=== list_tools ===')
for name in ['default', 'gov_test', 'test-dev']:
    d = get(f'/api/agents/{name}/tools')
    tools = d.get('data', [])
    print(f"  {name}: {len(tools)} tools -> {[t['name'] for t in tools[:5]]}...")
