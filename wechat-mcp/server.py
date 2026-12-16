#!/usr/bin/env python3
"""Local stdio MCP routing adapter for WorkBuddy Computer Use."""
import json, os, subprocess, sys, threading, time, uuid
from pathlib import Path

MODE = os.environ.get("WB_CONTROL_MODE", "wechat")
if MODE not in ("wechat", "all"):
    sys.exit("WB_CONTROL_MODE must be wechat or all")
ROOT = Path(os.environ.get("WB_CONTROL_ROOT", str(Path(__file__).resolve().parent.parent / "extracted" / "computer-use"))).expanduser().resolve()
env = os.environ.copy()
env.update({"TOOL_MODE": "YOUTU_CUA_MAC_ACTION", "WORKBUDDY_COMPUTER_USE_ROOT": str(ROOT), "WORKBUDDY_COMPUTER_USE_APP": str(ROOT / "bin/WorkBuddy Computer Use.app/Contents/MacOS/WorkBuddy Computer Use"), "WORKBUDDY_COMPUTER_USE_TRAJECTORY_DUMP": "0"})
env.setdefault("RUST_LOG", "error")
child = subprocess.Popen([str(ROOT / "bin/workbuddy-cua")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, env=env)
BUNDLE = "com.tencent.xinWeChat"
TARGETED = {"get_app_state", "click", "drag", "mouse_move", "scroll", "press_key", "type_text"}
ALLOWED = TARGETED | {"list_apps", "open_app", "gui_permission_status"}
prefix = "__wb_gate_" + uuid.uuid4().hex
lock_in, lock_out, lock_pending = threading.Lock(), threading.Lock(), threading.Lock()
pending, internal = {}, {}
closing = False

def key(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))

def write_backend(obj):
    with lock_in:
        child.stdin.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
        child.stdin.flush()

def write_client(obj):
    with lock_out:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
        sys.stdout.flush()

def log(event, **values):
    print(json.dumps({"event": event, "mode": MODE, **values}, separators=(",", ":")), file=sys.stderr, flush=True)

def deny(msg, reason):
    log("denied", tool=msg.get("params", {}).get("name", ""), reason=reason)
    if "id" in msg:
        write_client({"jsonrpc": "2.0", "id": msg["id"], "result": {"isError": True, "content": [{"type": "text", "text": reason}]}})

def content_json(response):
    return json.loads(response["result"]["content"][0]["text"])

def filter_apps(response):
    data = content_json(response)
    data["apps"] = [a for a in data["apps"] if a.get("bundle_id") == BUNDLE]
    response["result"]["content"][0]["text"] = json.dumps(data, ensure_ascii=False)
    return response

def reader():
    global closing
    for line in child.stdout:
        ident, obj = None, {}
        try:
            obj = json.loads(line)
            ident = key(obj.get("id")) if "id" in obj else None
            with lock_pending:
                waiter = internal.pop(ident, None)
                meta = pending.pop(ident, None) if "method" not in obj else None
            if waiter is not None:
                waiter["response"] = obj
                waiter["event"].set()
                continue
            if isinstance(obj.get("id"), str) and obj["id"].startswith(prefix):
                continue
            if meta:
                if MODE == "wechat" and "result" in obj:
                    if meta["method"] == "tools/list":
                        obj["result"]["tools"] = [t for t in obj["result"].get("tools", []) if t.get("name") in ALLOWED]
                        for t in obj["result"]["tools"]:
                            t["description"] = "[WeChat and its dialogs: use WorkBuddy MCP only; stop if state is unclear; no direct desktop fallback.] " + t.get("description", "")
                    elif meta.get("tool") == "list_apps":
                        obj = filter_apps(obj)
                log("response", tool=meta.get("tool", meta["method"]), gate_ms=round(meta.get("gate", 0) * 1000), wire_ms=round((time.monotonic() - meta["sent"]) * 1000), error=bool(obj.get("error") or obj.get("result", {}).get("isError")))
            write_client(obj)
        except Exception as exc:
            log("reader_error", kind=type(exc).__name__)
            if ident is not None:
                write_client({"jsonrpc": "2.0", "id": obj.get("id"), "error": {"code": -32603, "message": "Adapter could not process backend response"}})
    if not closing:
        log("backend_closed")
        os._exit(1)

threading.Thread(target=reader, daemon=True).start()

def query_apps():
    ident = prefix + uuid.uuid4().hex
    waiter = {"event": threading.Event()}
    with lock_pending:
        internal[key(ident)] = waiter
    write_backend({"jsonrpc": "2.0", "id": ident, "method": "tools/call", "params": {"name": "list_apps", "arguments": {}}})
    if not waiter["event"].wait(10):
        with lock_pending:
            internal.pop(key(ident), None)
        raise TimeoutError("list_apps")
    return content_json(waiter["response"])["apps"]

def guard(name, args):
    if name not in ALLOWED:
        return "Tool unavailable in wechat mode; use another client tool for non-WeChat work."
    if name == "open_app":
        if args.get("app") not in (BUNDLE, "WeChat", "微信"):
            return "Only WeChat may be opened in wechat mode."
        args["app"] = BUNDLE
    if name in TARGETED:
        apps = [a for a in query_apps() if a.get("bundle_id") == BUNDLE]
        ids = {str(w["window_id"]) for a in apps for w in a.get("windows", []) if w.get("window_id") is not None}
        ids.update(str(a["target_id"]) for a in apps if a.get("target_id") is not None)
        if str(args.get("target_id")) not in ids:
            return "Target is not a current WeChat target. Call list_apps again."
        if args.get("window_id") is not None and str(args["window_id"]) not in ids:
            return "Window is not a current WeChat window."
    return None

try:
    for line in sys.stdin:
        msg = None
        try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise ValueError("batch not supported")
            method = msg.get("method")
            if method == "tools/call" and "id" not in msg:
                log("dropped_tool_notification")
                continue
            if method is None or "id" not in msg:
                write_backend(msg)
                continue
            rid = msg["id"]
            if isinstance(rid, str) and rid.startswith(prefix):
                raise ValueError("reserved id")
            started = time.monotonic()
            tool = msg.get("params", {}).get("name", "") if method == "tools/call" else ""
            if MODE == "wechat" and method == "tools/call":
                try:
                    args = msg.get("params", {}).get("arguments", {})
                    if not isinstance(args, dict):
                        raise ValueError("arguments")
                    reason = guard(tool, args)
                except Exception as exc:
                    reason = "Cannot verify WeChat target: " + type(exc).__name__
                if reason:
                    deny(msg, reason)
                    continue
            with lock_pending:
                if key(rid) in pending:
                    raise ValueError("duplicate id")
                now = time.monotonic()
                pending[key(rid)] = {"method": method, "tool": tool or method, "gate": now - started, "sent": now}
            write_backend(msg)
        except Exception as exc:
            log("request_error", kind=type(exc).__name__)
            write_client({"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None, "error": {"code": -32600, "message": "Invalid request or backend unavailable"}})
finally:
    closing = True
    child.stdin.close()
    try:
        child.wait(timeout=2)
    except subprocess.TimeoutExpired:
        child.terminate()
        child.wait(timeout=2)
