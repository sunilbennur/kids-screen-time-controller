"""Local state, timer rules and Windows scheduler adapter; UI-independent."""
from __future__ import annotations
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
from http.server import ThreadingHTTPServer
import subprocess
import sys
import time
import threading
import uuid

ROOT = Path(__file__).resolve().parent
STATE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "KidsScreenTime"
VERSION = "2.1.1-preview.2"
FROZEN = bool(getattr(sys, "frozen", False))
PORTABLE_MODE = FROZEN
PORTABLE_HOME = STATE_DIR / "portable"
_external_lock = threading.RLock()
WORKER_ROLES = {"bridge.py": "bridge", "dashboard.py": "dashboard", "warning.py": "warning", "tray.py": "tray"}
PORT = 47632
DASHBOARD_PORT = 47633
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
DOMAIN = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
DEFAULT_SETTINGS = {
    "daily_limit": 0, "voice": "off", "warnings": True,
    "allowlist_enabled": False, "allowed_domains": ["youtube.com", "youtu.be"],
    "pin_hash": None, "dashboard_hash": None,
}

class ControlError(Exception):
    pass

def integer(value, minimum, maximum, label):
    if isinstance(value, bool) or not re.fullmatch(r"-?\d+", str(value)):
        raise ControlError(f"{label} must be a whole number")
    n = int(value)
    if not minimum <= n <= maximum:
        raise ControlError(f"{label} must be {minimum}–{maximum}")
    return n

def domain_name(value):
    host = str(value).strip().lower().rstrip(".")
    if not DOMAIN.fullmatch(host):
        raise ControlError("Enter a domain such as youtube.com, without a URL, wildcard or port")
    return host

def secret_hash(secret):
    salt = secrets.token_bytes(16)
    rounds = 600_000
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, rounds)
    return {"salt": salt.hex(), "digest": digest.hex(), "rounds": rounds}

def verify_secret(secret, encoded):
    if not encoded or not isinstance(secret, str) or len(secret) > 1024:
        return False
    try:
        actual = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"),
                                     bytes.fromhex(encoded["salt"]), int(encoded["rounds"]))
        return hmac.compare_digest(actual, bytes.fromhex(encoded["digest"]))
    except (ValueError, KeyError, TypeError):
        return False

def json_read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return default

def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for attempt in range(8):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 7:
                    raise
                time.sleep(.05)
    finally:
        tmp.unlink(missing_ok=True)

def day_bounds(now, days_offset=0):
    # mktime uses the system's local time zone, including DST at each midnight.
    date = dt.datetime.fromtimestamp(now).date() + dt.timedelta(days=days_offset)
    tomorrow = date + dt.timedelta(days=1)
    return time.mktime(date.timetuple()), time.mktime(tomorrow.timetuple())

def overlap(record, start, end, now):
    return max(0.0, min(record["deadline"], end, now) - max(record["started"], start))

def fresh_data():
    return {"schema": 2, "settings": dict(DEFAULT_SETTINGS, allowed_domains=list(DEFAULT_SETTINGS["allowed_domains"])),
            "session": None, "history": [], "extension_seen": None}

class Store:
    def __init__(self, root=STATE_DIR):
        self.root = Path(root)
        self.path = self.root / "controller.json"
        self.root.mkdir(parents=True, exist_ok=True)

    @contextlib.contextmanager
    def lock(self, timeout=30, name="controller.lock"):
        lock_path = self.root / name
        with lock_path.open("a+b") as lock:
            if lock.seek(0, 2) == 0:
                lock.write(b"\0")
                lock.flush()
            end = time.monotonic() + timeout
            while True:
                try:
                    lock.seek(0)
                    if os.name == "nt":
                        import msvcrt
                        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except (BlockingIOError, OSError):
                    if time.monotonic() >= end:
                        raise ControlError("Controller is busy. Try again.")
                    time.sleep(.05)
            try:
                yield
            finally:
                lock.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    def read(self):
        data = json_read(self.path, None)
        if data is None:
            return fresh_data()
        if not isinstance(data, dict) or data.get("schema") != 2:
            raise ControlError("Controller state is invalid; back it up before repairing it")
        return data

    def save(self, data):
        write_json(self.path, data)

class ExclusiveLoopbackServer(ThreadingHTTPServer):
    """Prevent competing live listeners, especially with Winsock SO_REUSEADDR."""
    allow_reuse_address = os.name != "nt"
    allow_reuse_port = False

    def server_bind(self):
        if os.name == "nt":
            # Unlike Unix, Windows SO_REUSEADDR can allow multiple active listeners
            # on the same port. Exclusive use must be set BEFORE bind().
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class WindowsScheduler:
    def execute(self, action, deadline=None):
        if os.name != "nt":
            raise ControlError("The Windows scheduler is only available on Windows")
        cmd = [powershell_path(), "-NoProfile", "-ExecutionPolicy", "Bypass",
               "-File", str(ROOT / "scheduler.ps1"), "-Action", action]
        if deadline is not None:
            cmd += ["-DeadlineUtc", dt.datetime.fromtimestamp(deadline, dt.timezone.utc).isoformat()]
        try:
            with external_program_environment() as env:
                result = subprocess.run(cmd, capture_output=True, text=True,
                                        encoding="utf-8", errors="replace", timeout=25, env=env,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ControlError("Windows Task Scheduler could not be reached") from exc
        if result.returncode:
            raise ControlError((result.stderr or result.stdout or "Task Scheduler failed").strip()[:500])
        return result.stdout.strip()

    def set(self, deadline):
        self.execute("Set", deadline)

    def cancel(self):
        self.execute("Cancel")

    def status(self):
        return json.loads(self.execute("Status"))

class Controller:
    def __init__(self, store=None, scheduler=None, clock=time.time):
        self.store = store or Store()
        self.scheduler = scheduler or WindowsScheduler()
        self.clock = clock

    @staticmethod
    def active(data, now):
        session = data.get("session")
        return session if session and session["deadline"] > now else None

    @staticmethod
    def records(data):
        return data["history"] + ([data["session"]] if data.get("session") else [])

    def minutes_used(self, data, now, offset=0):
        start, end = day_bounds(now, offset)
        return sum(overlap(x, start, end, now) for x in self.records(data)) / 60

    def limit_deadline(self, data, now, desired):
        limit = data["settings"]["daily_limit"]
        if not limit:
            return desired
        remaining = max(0, limit * 60 - self.minutes_used(data, now) * 60)
        _, midnight = day_bounds(now)
        return min(desired, now + remaining, midnight)

    @staticmethod
    def finish(data, now, reason):
        session = data.get("session")
        if session:
            data["history"].append({"id": session["id"], "started": session["started"],
                "deadline": min(session["deadline"], now),
                "switches": session["switches"], "allow_switches": session["allow_switches"],
                "reason": reason if now < session["deadline"] else "expired"})
            # Retain up to 365 days of session records.
            data["history"] = [x for x in data["history"] if x["deadline"] >= now - 366 * 86400]
            data["session"] = None

    def start(self, minutes, allowed_switches=None):
        minutes = integer(minutes, 1, 1440, "Minutes")
        if allowed_switches is not None:
            allowed_switches = integer(allowed_switches, 0, 100, "Allowed switches")
        with self.store.lock():
            now = self.clock()
            data = self.store.read()
            deadline = self.limit_deadline(data, now, now + minutes * 60)
            if deadline - now < 5:
                raise ControlError("Daily screen-time limit reached. No new timer started.")
            self.scheduler.set(deadline)
            self.finish(data, now, "replaced")
            data["session"] = {"id": uuid.uuid4().hex, "started": now, "deadline": deadline,
                "allow_switches": allowed_switches, "switches": 0, "baseline": None,
                "last_active": None, "last_counted": None, "violation": False}
            self.store.save(data)
            return self.snapshot(data, now)

    def adjust(self, delta):
        delta = integer(delta, -1440, 1440, "Adjustment")
        if not delta:
            raise ControlError("Adjustment cannot be zero")
        with self.store.lock():
            now = self.clock()
            data = self.store.read()
            session = self.active(data, now)
            if not session:
                raise ControlError("No active timer")
            if delta > 0 and session["violation"]:
                raise ControlError("A video-switch warning cannot be extended; start a new session.")
            desired = session["deadline"] + delta * 60
            deadline = self.limit_deadline(data, now, desired)
            if delta > 0 and deadline <= session["deadline"]:
                raise ControlError("The daily screen-time limit prevents an extension.")
            # Reductions keep a short grace period so the task can be registered,
            # but never extend an existing earlier deadline.
            deadline = min(session["deadline"], max(now + 5, deadline)) if delta < 0 else deadline
            if deadline <= now + 2:
                raise ControlError("Timer is about to expire")
            self.scheduler.set(deadline)
            session["deadline"] = deadline
            self.store.save(data)
            return self.snapshot(data, now)

    def cancel(self):
        with self.store.lock():
            data = self.store.read()
            self.scheduler.cancel()
            self.finish(data, self.clock(), "cancelled")
            self.store.save(data)
            return self.snapshot(data, self.clock())

    def hibernate(self):
        with self.store.lock():
            data = self.store.read()
            now = self.clock()
            old = self.active(data, now)
            deadline = min(now + 5, old["deadline"]) if old else now + 5
            if deadline <= now + 2:
                return self.snapshot(data, now)
            self.scheduler.set(deadline)
            if old:
                old["deadline"] = deadline
            else:
                self.finish(data, now, "expired")
                data["session"] = {"id": uuid.uuid4().hex, "started": now, "deadline": deadline,
                    "allow_switches": None, "switches": 0, "baseline": None, "last_active": None,
                    "last_counted": None, "violation": False}
            self.store.save(data)
            return self.snapshot(data, now)

    def setting(self, key, value):
        if key not in DEFAULT_SETTINGS:
            raise ControlError("Unknown setting")
        if key == "daily_limit":
            value = integer(value, 0, 1440, "Daily limit")
        if key == "voice" and value not in ("off", "en", "kn"):
            raise ControlError("Choose voice off, en or kn")
        if key in ("warnings", "allowlist_enabled") and not isinstance(value, bool):
            raise ControlError("Expected on or off")
        with self.store.lock():
            data = self.store.read()
            now = self.clock()
            data["settings"][key] = value
            if key == "daily_limit" and value:
                session = self.active(data, now)
                if session:
                    target = max(now + 5, self.limit_deadline(data, now, session["deadline"]))
                    if target < session["deadline"]:
                        self.scheduler.set(target)
                        session["deadline"] = target
            self.store.save(data)
            return self.snapshot(data, now)

    def allow(self, operation, value=None):
        with self.store.lock():
            data = self.store.read()
            domains = data["settings"]["allowed_domains"]
            if operation == "add":
                host = domain_name(value)
                if host not in domains:
                    if len(domains) >= 100:
                        raise ControlError("Maximum of 100 allowed domains")
                    domains.append(host)
            elif operation == "remove":
                host = domain_name(value)
                if host in domains:
                    if len(domains) == 1 and data["settings"]["allowlist_enabled"]:
                        raise ControlError("Disable the allowlist before removing its last domain")
                    domains.remove(host)
            elif operation in ("on", "off"):
                if operation == "on" and not domains:
                    raise ControlError("Add at least one approved domain first")
                data["settings"]["allowlist_enabled"] = operation == "on"
            else:
                raise ControlError("Use allow add, remove, on or off")
            self.store.save(data)
            return self.snapshot(data, self.clock())

    def observe(self, active, event, observed_at=None, event_at=None):
        # IDs only. Do not record general browsing history.
        active = active if isinstance(active, str) and VIDEO_ID.fullmatch(active) else None
        event = event if isinstance(event, str) and VIDEO_ID.fullmatch(event) else None
        with self.store.lock():
            now = self.clock()
            data = self.store.read()
            dirty = data["extension_seen"] is None or now - data["extension_seen"] >= 3
            if dirty:
                data["extension_seen"] = now
            session = self.active(data, now)
            if session and session["allow_switches"] is not None and not session["violation"]:
                if isinstance(observed_at, (int,float)) and observed_at < session["started"]:
                    active = None
                if isinstance(event_at, (int,float)) and event_at < session["started"]:
                    event = None
                if not session["baseline"] and active:
                    session.update(baseline=active, last_active=active, last_counted=active)
                    dirty = True
                if session["baseline"]:
                    candidates = []
                    previous_active = session["last_active"]
                    if active and active != previous_active:
                        candidates.append(active)
                        session["last_active"] = active
                        dirty = True
                    if event and event not in candidates:
                        # A background navigation can count; repeated reports of
                        # the same video and an unchanged active tab do not.
                        candidates.append(event)
                    for candidate in candidates:
                        if candidate == session["last_counted"]:
                            continue
                        session["switches"] += 1
                        session["last_counted"] = candidate
                        dirty = True
                        if session["switches"] > session["allow_switches"]:
                            deadline = min(session["deadline"], now + 60)
                            if deadline - now > 5 and deadline < session["deadline"]:
                                self.scheduler.set(deadline)
                            else:
                                deadline = session["deadline"]
                            session.update(violation=True, deadline=deadline)
                            break
            if dirty:
                self.store.save(data)
            return self.browser_policy(data, now)

    def browser_policy(self, data, now):
        session = self.active(data, now)
        enabled = bool(session and data["settings"]["allowlist_enabled"])
        mode = "off"
        if session and session["allow_switches"] is not None:
            mode = "violation" if session["violation"] else "armed" if session["baseline"] else "waiting"
        return {"mode": mode, "remainingSeconds": max(0, math.ceil(session["deadline"] - now)) if session else 0,
            "session": session["id"] if session else None,
            "allowlist": list(data["settings"]["allowed_domains"]) if enabled else [],
            "switches": session["switches"] if session else 0,
            "allowedSwitches": session["allow_switches"] if session else None}

    def snapshot(self, data, now):
        session = self.active(data, now)
        settings = data["settings"]
        used = self.minutes_used(data, now)
        seen = data["extension_seen"]
        healthy = seen is not None and now - seen < 50
        # Only present sanitized data to clients, never hashes/token/browsing IDs.
        return {"active": bool(session), "deadline": session["deadline"] if session else None,
            "remainingSeconds": max(0, math.ceil(session["deadline"] - now)) if session else 0,
            "mode": self.browser_policy(data, now)["mode"],
            "switches": session["switches"] if session else 0,
            "allowedSwitches": session["allow_switches"] if session else None,
            "extension": "connected" if healthy else "waiting" if session and now-session["started"] < 50 else "disconnected",
            "todayMinutes": round(used, 2), "dailyLimit": settings["daily_limit"],
            "dailyRemaining": round(max(0, settings["daily_limit"]-used), 2) if settings["daily_limit"] else None,
            "voice": settings["voice"], "warnings": settings["warnings"],
            "pinEnabled": bool(settings["pin_hash"]), "dashboardConfigured": bool(settings["dashboard_hash"]),
            "allowlistEnabled": settings["allowlist_enabled"], "allowedDomains": list(settings["allowed_domains"]),
            "week": [{"date": dt.datetime.fromtimestamp(day_bounds(now, -i)[0]).date().isoformat(),
                      "minutes": round(self.minutes_used(data, now, -i), 2)} for i in reversed(range(7))],
            "history": [{k:x[k] for k in ("started","deadline","switches","allow_switches","reason")}
                        for x in reversed(data["history"][-15:])]}

    def status(self):
        with self.store.lock():
            return self.snapshot(self.store.read(), self.clock())

    def settings(self):
        with self.store.lock():
            return self.store.read()["settings"]

def config():
    path = (PORTABLE_HOME if PORTABLE_MODE else ROOT) / "bridge_config.json"
    data = json_read(path, {})
    if not isinstance(data, dict) or not isinstance(data.get("token"), str) or not data["token"]:
        raise ControlError("Run kids.exe setup for portable mode, or setup.bat for script mode.")
    return data

def powershell_path():
    # Prefer the actual system executable, not a similarly named file beside the portable app.
    if os.name == "nt":
        return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) /
                   "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe")
    return "powershell.exe"

@contextlib.contextmanager
def external_program_environment():
    """Undo the frozen application's DLL search changes for Windows system programs."""
    env = os.environ.copy()
    if not FROZEN or os.name != "nt":
        yield env
        return
    import ctypes
    bundle = str(getattr(sys, "_MEIPASS", ROOT))
    env["PATH"] = os.pathsep.join(
        p for p in env.get("PATH", "").split(os.pathsep)
        if not p or not os.path.normcase(os.path.abspath(p)).startswith(os.path.normcase(bundle) + os.sep)
        and os.path.normcase(os.path.abspath(p)) != os.path.normcase(bundle))
    # SetDllDirectory is process-global. Serialize calls in a dashboard/bridge worker.
    with _external_lock:
        ctypes.windll.kernel32.SetDllDirectoryW(None)
        try:
            yield env
        finally:
            ctypes.windll.kernel32.SetDllDirectoryW(bundle)


def log(message):
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with (STATE_DIR / "bridge.log").open("a", encoding="utf-8") as stream:
            stream.write(dt.datetime.now().isoformat(timespec="seconds") + " " + str(message)[:500] + "\n")
    except OSError:
        pass

def worker_log_path(script):
    if script not in WORKER_ROLES:
        raise ControlError("Unknown background worker")
    return STATE_DIR / ("worker-" + WORKER_ROLES[script] + ".log")

def launch(script, *args):
    if script not in WORKER_ROLES:
        raise ControlError("Unknown background worker")
    if PORTABLE_MODE:
        prefix = [sys.executable] if FROZEN else [sys.executable, str(ROOT / "portable.py")]
        command = [*prefix, "--worker", WORKER_ROLES[script], *map(str, args)]
        env = os.environ.copy()
        # A one-file child may outlive its launcher. Give it its own extraction lifetime.
        if FROZEN:
            env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        cwd = str(PORTABLE_HOME)
    else:
        command = [sys.executable, str(ROOT / script), *map(str, args)]
        env = None
        cwd = str(ROOT)
    # Keep bootloader/import failures as well as application diagnostics. Never pass
    # credentials on the command line or print them into this log.
    path = worker_log_path(script)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as output:
        output.write((dt.datetime.now().isoformat(timespec="seconds") +
                      " starting " + WORKER_ROLES[script] + " " + VERSION + "\n").encode("utf-8"))
        output.flush()
        process = subprocess.Popen(command, cwd=cwd, env=env,
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    log(f"Started {WORKER_ROLES[script]} worker PID {process.pid}")
    return process
