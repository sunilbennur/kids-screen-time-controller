"""Loopback-only bridge for the optional no-switch mode."""
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import hmac
import json
import math
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STATE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "KidsScreenTime"
CONFIG = ROOT / "bridge_config.json"
PORT = 47632
VALID_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")

def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}

def valid_id(value):
    return value if isinstance(value, str) and VALID_ID.fullmatch(value) else None

# Only needed if PowerShell reports that the task was shortened but couldn't
# save the new state. Keep the confirmed deadline for this session.
FALLBACK = {}

def log(message):
    try:
        with (STATE / "bridge.log").open("a", encoding="utf-8") as out:
            out.write(datetime.now().isoformat(timespec="seconds") + " " + str(message) + "\n")
    except OSError:
        pass

def parse_deadline(raw):
    raw = raw.replace("Z", "+00:00")
    raw = re.sub(r"(\.\d{6})\d+(?=[+-])", r"\1", raw)
    return datetime.fromisoformat(raw).astimezone(timezone.utc)

def native_warning_active(session, clock, state_dir):
    if not isinstance(session, str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", session):
        return False
    info = read_json(state_dir / ("warning-" + session + ".json"))
    try:
        age = (clock - parse_deadline(info["timestamp"])).total_seconds()
        return info.get("session") == session and -1 <= age < 4
    except (ValueError, TypeError, KeyError, AttributeError):
        return False

def violation_response(deadline, now, session=None, state_dir=STATE):
    seconds = max(0, math.ceil((deadline - now).total_seconds()))
    if not seconds:
        return {"mode": "off"}
    return {"mode": "violation", "remainingSeconds": seconds,
            "nativeWarning": native_warning_active(session, now, state_dir)}

def warn(session, deadline):
    # A separate GUI process keeps the warning visible over the browser
    # without blocking the monitoring service or using a modal dialog.
    try:
        subprocess.Popen(
            [sys.executable, str(ROOT / "warning.py"), session, deadline.isoformat()],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        log("Could not launch native red warning: " + str(exc))

def monitor(data, *, now=None, state_dir=STATE, trip=None):
    state = read_json(state_dir / "state.json")
    if state.get("mode") != "noswitch":
        return {"mode": "off"}
    clock = now or datetime.now(timezone.utc)
    try:
        deadline = parse_deadline(state["deadlineUtc"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"mode": "off"}
    if clock >= deadline:
        return {"mode": "off"}
    session = state.get("session")
    if state.get("violation"):
        return violation_response(deadline, clock, session, state_dir)
    if FALLBACK.get("session") == session and FALLBACK.get("deadline"):
        return violation_response(FALLBACK["deadline"], clock, session, state_dir)
    saved = read_json(state_dir / "baseline.json")
    baseline = valid_id(saved.get("video")) if saved.get("session") == session else None
    active = valid_id(data.get("active"))
    attempted = valid_id(data.get("event"))
    if not baseline:
        if not active:
            return {"mode": "waiting"}
        temporary = state_dir / "baseline.tmp"
        temporary.write_text(json.dumps({"session": session, "video": active}), encoding="utf-8")
        os.replace(temporary, state_dir / "baseline.json")
        baseline = active
    if any(candidate and candidate != baseline for candidate in (active, attempted)):
        confirmed = (trip or trigger_violation)(session)
        if confirmed:
            # Normal path re-reads persisted state. If that write failed,
            # the scheduler's confirmed deadline still drives the warning.
            updated = read_json(state_dir / "state.json")
            if updated.get("session") != session:
                return {"mode": "off"}
            if updated.get("violation"):
                try:
                    return violation_response(parse_deadline(updated["deadlineUtc"]), now or datetime.now(timezone.utc), session, state_dir)
                except (ValueError, KeyError, TypeError, AttributeError):
                    pass
            shortened = confirmed if isinstance(confirmed, datetime) else min(deadline, clock + timedelta(minutes=1))
            FALLBACK.clear()
            FALLBACK.update(session=session, deadline=shortened)
            return violation_response(shortened, now or datetime.now(timezone.utc), session, state_dir)
        return {"mode": "armed"}  # a replaced/cancelled session is rechecked next request
    return {"mode": "armed"}

def trigger_violation(session):
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             str(ROOT / "kids.ps1"), "violation", session],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            capture_output=True, timeout=20
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        log("PowerShell violation call failed: " + str(exc))
        return False
    output = result.stdout.decode(errors="replace")
    if result.returncode != 0:
        log("PowerShell violation exit " + str(result.returncode) + ": " + output.strip() + " " + result.stderr.decode(errors="replace").strip())
    for line in output.splitlines():
        if line.startswith("KIDS_VIOLATION_DEADLINE="):
            try:
                confirmed = parse_deadline(line.split("=", 1)[1])
            except ValueError:
                continue
            log("Video-change hibernation deadline confirmed: " + confirmed.isoformat())
            warn(session, confirmed)
            return confirmed
    # No marker means the task deadline was not confirmed by PowerShell.
    return False

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        expected = read_json(CONFIG).get("token", "")
        supplied = self.headers.get("X-Kids-Token", "")
        if (self.headers.get("Host") != f"127.0.0.1:{PORT}" or
                not expected or not hmac.compare_digest(expected, supplied)):
            return self.reply(403, {"error": "forbidden"})
        if self.path not in ("/health", "/observe"):
            return self.reply(404, {"error": "not found"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.reply(400, {"error": "bad length"})
        if not 0 <= size <= 4096:
            return self.reply(400, {"error": "bad length"})
        self.connection.settimeout(5)
        try:
            raw = self.rfile.read(size)
            if self.path == "/health":
                return self.reply(200, {"ok": True})
            data = json.loads(raw)
            if not isinstance(data, dict):
                return self.reply(400, {"error": "bad payload"})
            return self.reply(200, monitor(data))
        except (OSError, ValueError):
            return self.reply(400, {"error": "bad request"})

if __name__ == "__main__":
    STATE.mkdir(parents=True, exist_ok=True)
    if not read_json(CONFIG).get("token"):
        raise SystemExit("Run setup.bat first")
    with HTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.serve_forever()
