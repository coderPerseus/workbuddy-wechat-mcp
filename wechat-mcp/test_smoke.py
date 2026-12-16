import json, os, queue, subprocess, sys, threading
from pathlib import Path
script = str(Path(__file__).with_name("server.py"))

def check(mode):
    env = dict(os.environ, WB_CONTROL_MODE=mode)
    p = subprocess.Popen([sys.executable, script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1, env=env)
    q = queue.Queue()
    threading.Thread(target=lambda: [q.put(line) for line in p.stdout], daemon=True).start()
    threading.Thread(target=lambda: [None for line in p.stderr], daemon=True).start()
    def send(obj):
        p.stdin.write(json.dumps(obj) + "\n")
        p.stdin.flush()
    def call(i, method, params):
        send({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
        while True:
            result = json.loads(q.get(timeout=20))
            if result.get("id") == i:
                return result
    try:
        assert "result" in call(1, "initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "smoke", "version": "1"}})
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools = {x["name"] for x in call(2, "tools/list", {})["result"]["tools"]}
        assert "list_apps" in tools and "get_app_state" in tools
        assert ("open_app_url" in tools) == (mode == "all")
        apps = json.loads(call(3, "tools/call", {"name": "list_apps", "arguments": {}})["result"]["content"][0]["text"])["apps"]
        if mode == "wechat":
            assert all(x.get("bundle_id") == "com.tencent.xinWeChat" for x in apps)
            denied = call(4, "tools/call", {"name": "open_app", "arguments": {"app": "com.apple.finder"}})
            assert denied["result"]["isError"]
            denied = call(5, "tools/call", {"name": "get_app_state", "arguments": {"target_id": "999999999"}})
            assert denied["result"]["isError"]
            if apps and os.environ.get("WB_TEST_WECHAT_STATE") == "1":
                state = call(6, "tools/call", {"name": "get_app_state", "arguments": {"target_id": apps[0]["target_id"]}})
                assert not state.get("error") and not state.get("result", {}).get("isError")
        print(mode, "PASS", "tools", len(tools), "wechat_state", (bool(apps) and os.environ.get("WB_TEST_WECHAT_STATE") == "1") if mode == "wechat" else "not tested", flush=True)
    finally:
        p.stdin.close()
        p.wait(timeout=8)

check("wechat")
check("all")
