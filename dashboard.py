"""Opt-in, loopback-only dashboard. Publish privately with Tailscale Serve (HTTPS)."""
import base64
import datetime as dt
import hmac
import html
from http.server import BaseHTTPRequestHandler
import secrets
import threading
from urllib.parse import parse_qs
from core import Controller, ControlError, DASHBOARD_PORT, VERSION, config, verify_secret, log, ExclusiveLoopbackServer

control = Controller()
csrf = secrets.token_urlsafe(32)

def esc(value): return html.escape(str(value), quote=True)
def timestamp(value): return dt.datetime.fromtimestamp(value).strftime("%d %b %H:%M") if value else "Not scheduled"
def render(s, message=""):
    limit = f" / {s['dailyLimit']}" if s["dailyLimit"] else ""
    status = "Active" if s["active"] else "Inactive"
    fields = f'<input type="hidden" name="csrf" value="{esc(csrf)}">'
    form = lambda action, label, color="": f'<form method="post">{fields}<button class="{color}" name="action" value="{action}">{label}</button></form>'
    rows = "".join(f"<tr><td>{esc(x['date'])}</td><td>{x['minutes']:.1f} min</td></tr>" for x in s["week"])
    history = "".join(f"<tr><td>{esc(timestamp(x['started']))}</td><td>{max(0,x['deadline']-x['started'])/60:.1f} min</td><td>{esc(x['reason'])}</td></tr>" for x in s["history"])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kids Screen Time</title><style>
*{{box-sizing:border-box}}body{{font:16px system-ui,sans-serif;background:#101820;color:#f1f5f9;margin:0}}main{{max-width:700px;margin:auto;padding:24px 16px}}h1{{font-size:26px;margin:0 0 20px}}h2{{font-size:18px;margin:0 0 12px}}section{{background:#1c2936;border:1px solid #334155;border-radius:14px;padding:18px;margin:14px 0}}.muted{{color:#b7c5d5}}.big{{font-size:44px;font-weight:700;margin:2px 0 8px}}.actions{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}button,input,select{{font:inherit;padding:12px;border:1px solid #526479;border-radius:8px;width:100%;color:#f8fafc;background:#26384b}}button{{cursor:pointer;background:#176b57;font-weight:600}}button.danger{{background:#9f2b31}}label{{display:block;margin-bottom:10px}}label input,label select{{margin-top:4px}}table{{width:100%;border-collapse:collapse}}td,th{{padding:8px 4px;text-align:left;border-bottom:1px solid #415263}}a{{color:#9dd8ff}}.msg{{background:#26384b;padding:12px;border-radius:8px}}footer{{font-size:13px;color:#b7c5d5}}
</style><main><h1>Kids Screen Time</h1>
{f'<p role="status" class="msg">{esc(message)}</p>' if message else ''}
<section><h2>{status} · {esc(s['mode'])}</h2><div class="big">{s['remainingSeconds']/60:.1f} min</div>
<div class="muted">Hibernate: {esc(timestamp(s['deadline']))}<br>Extension: {esc(s['extension'])}<br>Switches: {s['switches']} / {s['allowedSwitches'] if s['allowedSwitches'] is not None else 'unlimited'}</div>
<p>Today: {s['todayMinutes']:.1f}{limit} min</p><a href="/">Refresh status</a></section>
<section><h2>Start or replace timer</h2><form method="post">{fields}
<label>Minutes<input name="minutes" type="number" min="1" max="1440" value="30" required></label>
<label>Video switches<select name="switches"><option value="unlimited">Unlimited</option><option value="0">No switching</option><option value="1">1 allowed</option><option value="2">2 allowed</option><option value="3">3 allowed</option><option value="5">5 allowed</option></select></label><button name="action" value="start">Start timer</button></form></section>
<section><h2>Manage timer</h2><div class="actions">{form("extend","+10 minutes")}{form("reduce","−5 minutes")}{form("cancel","Cancel timer","danger")}{form("hibernate","Hibernate now","danger")}</div></section>
<section><h2>Last seven days</h2><table>{rows}</table></section>
<section><h2>Recent sessions</h2><table>{history or '<tr><td>No completed sessions</td></tr>'}</table></section>
<footer>Elapsed scheduled session time, not measured playback. Controls require the dashboard passphrase. Use HTTPS via private Tailscale Serve when connecting remotely.</footer></main></html>"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def send(self, status, body, content_type="text/html; charset=utf-8", headers=None):
        body = body.encode()
        self.send_response(status)
        for k,v in {"Content-Type":content_type,"Content-Length":str(len(body)),"Cache-Control":"no-store",
                    "X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer",
                    "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",**(headers or {})}.items():
            self.send_header(k,v)
        self.end_headers()
        try: self.wfile.write(body)
        except OSError: pass
    def internal(self):
        return self.headers.get("Host") == f"127.0.0.1:{DASHBOARD_PORT}" and hmac.compare_digest(self.headers.get("X-Kids-Token","").encode(), self.server.token.encode())
    def auth(self):
        try:
            raw = self.headers.get("Authorization","")
            if not raw.startswith("Basic ") or len(raw)>2048: raise ValueError()
            user,pw = base64.b64decode(raw[6:],validate=True).decode().split(":",1)
            if user=="parent" and verify_secret(pw,control.settings()["dashboard_hash"]): return True
        except (ValueError, UnicodeError, ControlError): pass
        self.send(401,"Authentication required.","text/plain",{"WWW-Authenticate":'Basic realm="Kids Screen Time", charset="UTF-8"'})
        return False
    def do_GET(self):
        if self.path=="/health" and self.internal(): return self.send(200,'{"version":"'+VERSION+'"}',"application/json")
        if not self.auth(): return
        if self.path!="/": return self.send(404,"Not found","text/plain")
        self.send(200,render(control.status()))
    def do_POST(self):
        if self.path=="/stop" and self.internal():
            self.send(200,'{"stopping":true}',"application/json")
            threading.Thread(target=self.server.shutdown,daemon=True).start(); return
        if not self.auth(): return
        if self.path!="/": return self.send(404,"Not found","text/plain")
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=4096: raise ValueError()
            if not self.headers.get("Content-Type","").startswith("application/x-www-form-urlencoded"): raise ValueError()
            params=parse_qs(self.rfile.read(size).decode(),max_num_fields=10)
            get=lambda name: params.get(name,[""])[0]
            if not hmac.compare_digest(get("csrf"),csrf): return self.send(403,"Invalid form token. Reload dashboard.","text/plain")
            action=get("action")
            if action=="start": control.start(get("minutes"), None if get("switches")=="unlimited" else get("switches"))
            elif action=="extend": control.adjust(10)
            elif action=="reduce": control.adjust(-5)
            elif action=="cancel": control.cancel()
            elif action=="hibernate": control.hibernate()
            else: raise ValueError()
            # Redirect prevents accidental repost on refresh.
            self.send(303,"Timer updated.","text/plain",{"Location":"/"})
        except (ValueError, ControlError) as exc:
            self.send(400,render(control.status(),str(exc) or "Invalid request"))
        except Exception as exc:
            log(f"Dashboard action failed: {exc}"); self.send(503,"Controller unavailable.","text/plain")

def main():
    try:
        if not control.settings()["dashboard_hash"]: raise ControlError("Configure dashboard passphrase first")
        with control.store.lock(timeout=.5, name="dashboard-instance.lock"):
            with ExclusiveLoopbackServer(("127.0.0.1",DASHBOARD_PORT), Handler) as server:
                server.token=config()["token"]
                server.serve_forever()
    except (OSError,ControlError) as exc: log(f"Dashboard: {exc}"); return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
