import json, subprocess, sys
cmd = sys.argv[1:]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr, text=True)
nid = 0
def call(method, params=None, notify=False):
    global nid
    msg = {"jsonrpc": "2.0", "method": method}
    if params is not None: msg["params"] = params
    if not notify: nid += 1; msg["id"] = nid
    p.stdin.write(json.dumps(msg) + "\n"); p.stdin.flush()
    if notify: return None
    while True:
        r = json.loads(p.stdout.readline())
        if r.get("id") == nid: return r
fails = 0
def tool(n, a, expect=None):
    global fails
    res = call("tools/call", {"name": n, "arguments": a})["result"]
    txt = res["content"][0]["text"]
    ok = not res.get("isError") and (expect is None or expect(json.loads(txt)))
    fails += 0 if ok else 1
    print(f"{'PASS' if ok else 'FAIL'} {n} {json.dumps(a)}\n  {txt[:500]}\n", flush=True)
    return json.loads(txt) if not res.get("isError") else None
r = call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "check", "version": "1"}})
print("server", r["result"]["serverInfo"])
call("notifications/initialized", notify=True)
print("tools", [t["name"] for t in call("tools/list")["result"]["tools"]])
s = tool("list_sources", {}, lambda d: d["lists"] > 30)
tool("screen_name", {"name": "Vladimir Putin"}, lambda d: d["candidatesFound"] > 0)
tool("screen_name", {"name": "Ramzan Kadyrov", "entityType": "INDIVIDUAL", "dateOfBirth": "1976-10-05", "country": "RU"}, lambda d: d["candidatesFound"] > 0)
hit = tool("screen_name", {"name": "Islamic Revolutionary Guard Corps"}, lambda d: d["candidatesFound"] > 0)
tool("screen_name", {"name": "Qwerty Zxcvbn Plokijuh"}, lambda d: d["candidatesFound"] == 0)
tool("screen_names", {"items": [{"name": "Viktor Bout"}, {"name": "Jane Doe Testperson"}]}, lambda d: d["screened"] == 2)
tool("screen_wallet", {"address": "0x098B716B8Aaf21512996dC57EB0615e2383E2f96"})
if hit and hit["candidates"]:
    k = hit["candidates"][0]["key"]
    tool("get_entity", {"key": k}, lambda d: d["key"] == k)
    tool("get_associations", {"key": k}, lambda d: "links" in d)
tool("recent_changes", {}, lambda d: len(d["nights"]) > 0)
tool("search_enforcement", {"authority": "OFAC"}, lambda d: d["actionsFound"] > 0)
p.terminate()
print("FAILURES", fails)
sys.exit(1 if fails else 0)
