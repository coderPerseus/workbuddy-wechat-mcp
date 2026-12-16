import json, sys
from pathlib import Path
d = Path(__file__).resolve().parent
for mode in ("wechat", "all"):
    cfg = {"mcpServers": {"workbuddy-control": {"command": sys.executable, "args": [str(d / "server.py")], "env": {"WB_CONTROL_MODE": mode}}}}
    path = d / ("mcp." + mode + ".json")
    path.write_text(json.dumps(cfg, indent=2) + "\n")
    print(path)
