import json, os, select, subprocess, time
from pathlib import Path
A = Path(__file__).resolve().parent.parent
class Client:
    def __init__(self):
        self.p = subprocess.Popen(["python3", A / "mcp_server.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); self.n = 0
        self.rpc("initialize", {"protocolVersion": "2025-03-26"})
    def rpc(self, m, p):
        self.n += 1; self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": m, "params": p}) + "\n"); self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())["result"]
    def __call__(self, name, **a):
        r = self.rpc("tools/call", {"name": name, "arguments": a}); c = r["content"]
        return not r.get("isError"), (c[0].get("text") or c[0].get("data"))
    def zu(self): self.p.stdin.close(); self.p.wait(5)
