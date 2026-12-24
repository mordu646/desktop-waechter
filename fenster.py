"""Fensterliste, Aktivieren und Fensterbilder über computer-use-linux. Es bekommt nur diese drei Aufrufe."""
import base64, json, os, select, subprocess, time

ERLAUBT = {"list_windows", "activate_window", "screenshot"}


class Fenster:
    def __init__(self, programm):
        env = {k: v for k, v in os.environ.items() if not k.startswith("COMPUTER_USE_LINUX_")} | {"COMPUTER_USE_LINUX_INDICATOR": "0"}
        self.p = subprocess.Popen([programm, "mcp"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL)
        self.buf, self.nr = b"", 0
        self._rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                 "clientInfo": {"name": "desktop-waechter", "version": "0"}})
        self._senden({"method": "notifications/initialized"})

    def _senden(self, d):
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", **d}).encode() + b"\n"); self.p.stdin.flush()

    def _rpc(self, m, p, sek=20):
        self.nr += 1; self._senden({"id": self.nr, "method": m, "params": p}); ende = time.monotonic() + sek
        while time.monotonic() < ende:
            while b"\n" in self.buf:
                z, self.buf = self.buf.split(b"\n", 1); d = json.loads(z)
                if d.get("id") == self.nr:
                    if "error" in d: raise RuntimeError(d["error"].get("message"))
                    return d["result"]
            if select.select([self.p.stdout], [], [], .2)[0]:
                s = os.read(self.p.stdout.fileno(), 1 << 20)
                if not s: raise RuntimeError("computer-use-linux wurde beendet")
                self.buf += s
        raise TimeoutError(m)

    def _tool(self, name, **a):
        if name not in ERLAUBT: raise PermissionError(name)
        r = self._rpc("tools/call", {"name": name, "arguments": a})
        if r.get("isError"): raise RuntimeError(" ".join(c.get("text", "") for c in r["content"])[:300])
        return r["content"]

    def liste(self): return json.loads(self._tool("list_windows")[0]["text"])["windows"]
    def aktivieren(self, wid): self._tool("activate_window", window_id=wid)

    def bild(self, wid):
        c = self._tool("screenshot", window_id=wid, max_width=1400, max_height=1000)
        return base64.b64decode(next(x["data"] for x in c if x["type"] == "image"))

    def beenden(self): self.p.kill()
