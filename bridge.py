"""Authenticated loopback Chrome bridge and background warning coordinator."""
import hmac
from http.server import BaseHTTPRequestHandler
import json
import math
import os
import threading
import time
from core import Controller, ControlError, PORT, VERSION, config, launch, log, STATE_DIR, json_read, ExclusiveLoopbackServer

control = Controller()

def native_ready(session, deadline, now):
    try:
        ready = json_read(STATE_DIR / "warning-ready.json", {})
        return ready.get("session") == session and abs(ready.get("deadline", 0) - deadline) < .01 and now - ready.get("seen", 0) < 3
    except (OSError, ValueError, TypeError):
        return False

def policy():
    with control.store.lock():
        state = control.store.read()
        now = control.clock()
        result = control.browser_policy(state, now)
        session = control.active(state, now)
        result["nativeWarning"] = bool(session and native_ready(session["id"], session["deadline"], now))
        return result

def monitor(stop):
    notified = set()
    key = None
    while not stop.wait(1):
        try:
            with control.store.lock():
                data = control.store.read()
                now = control.clock()
                session = control.active(data, now)
                settings = data["settings"]
                if session:
                    next_key = (session["id"], session["deadline"])
                    if next_key != key:
                        notified.clear(); key = next_key
                    remaining = session["deadline"] - now
                    if session["violation"]:
                        kind = "violation"
                    elif settings["warnings"]:
                        kind = "final" if remaining <= 10 else "minute" if remaining <= 60 else "five" if remaining <= 300 else None
                    else:
                        kind = None
                    if kind and kind not in notified:
                        notified.add(kind)
                        duration = remaining if kind in ("final", "violation") else min(remaining, 6)
                        launch("warning.py", session["id"], session["deadline"], kind, now+duration, settings["voice"])
                    needs_extension = session["allow_switches"] is not None or settings["allowlist_enabled"]
                    seen = data["extension_seen"] or 0
                    if needs_extension and now-max(session["started"], seen) >= 50 and "health" not in notified:
                        notified.add("health")
                        log("Extension heartbeat missing; scheduled hibernation remains active")
                        # Do not cover an imminent countdown.
                        if remaining > 10 and not session["violation"]:
                            launch("warning.py", session["id"], session["deadline"], "health", now+7, "off")
                    elif now-seen < 50:
                        notified.discard("health")
                else:
                    key = None; notified.clear()
        except Exception as exc:
            log(f"Monitor error: {type(exc).__name__}: {exc}")
            stop.wait(3)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def reply(self, status, payload):
        content = json.dumps(payload).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        try: self.wfile.write(content)
        except OSError: pass
    def allowed(self):
        return self.headers.get("Host") == f"127.0.0.1:{PORT}" and hmac.compare_digest(self.headers.get("X-Kids-Token", "").encode(), self.server.token.encode())
    def do_GET(self):
        if not self.allowed(): return self.reply(403, {"error":"Forbidden"})
        if self.path == "/health": return self.reply(200, {"version":VERSION})
        self.reply(404, {"error":"Not found"})
    def do_POST(self):
        if not self.allowed(): return self.reply(403, {"error":"Forbidden"})
        if self.path == "/stop":
            self.reply(200, {"stopping":True}); threading.Thread(target=self.server.shutdown, daemon=True).start(); return
        if self.path != "/observe": return self.reply(404, {"error":"Not found"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096: return self.reply(400, {"error":"Invalid payload"})
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict): return self.reply(400, {"error":"Invalid payload"})
            control.observe(body.get("active"), body.get("event"), body.get("observedAt"), body.get("eventAt"))
            self.reply(200, policy())
        except (ValueError, TypeError):
            self.reply(400, {"error":"Invalid payload"})
        except Exception as exc:
            log(f"Bridge observation: {type(exc).__name__}: {exc}")
            self.reply(503, {"error":"Monitor unavailable"})

def main():
    stop = threading.Event()
    try:
        # Lifetime lock shared by script and portable modes. Winsock exclusive
        # binding additionally protects against listeners outside our state folder.
        with control.store.lock(timeout=.5, name="bridge-instance.lock"):
            # Read config and initialize authentication before opening the listener.
            token = config()["token"]
            with ExclusiveLoopbackServer(("127.0.0.1", PORT), Handler, bind_and_activate=False) as server:
                server.token = token
                server.server_bind()
                server.server_activate()
                threading.Thread(target=monitor, args=(stop,), daemon=True).start()
                log(f"Bridge ready on 127.0.0.1:{PORT}, PID {os.getpid()}, version {VERSION}")
                server.serve_forever()
    except (OSError, ControlError) as exc:
        detail = f"Bridge startup failed on 127.0.0.1:{PORT}: {type(exc).__name__}: {exc}"
        log(detail)
        print(detail, flush=True)
        return 1
    finally:
        stop.set()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
