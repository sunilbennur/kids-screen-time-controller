"""Parent command-line interface. All timer changes use the same controller."""
import datetime as dt
import getpass
import json
import re
import socket
import sys
import time
import urllib.request
import urllib.error
import core
from core import Controller, ControlError, PORT, DASHBOARD_PORT, VERSION, config, launch, secret_hash, verify_secret

HELP = f"""Kids Screen Time Controller {VERSION}
SHORT COMMAND                     FULL COMMAND / PURPOSE
kids                              kids start                 Default 30-minute timer
kids 20                           kids start 20              Start or replace timer
kids 20 no                        kids start 20 noswitch     No video switching
                                  (no-switch, no switch, 0 also accepted)
kids 30 2                         kids start 30 2            Allow two video changes
kids s                            kids status                Show timer status
kids c                            kids cancel                Cancel timer
kids +10 (or kids e 10)           kids extend 10             Add ten minutes
kids -5 (or kids r 5)            kids reduce 5              Subtract five minutes
kids h                            kids hibernate             Lock and hibernate in ~5 sec
kids lg                           kids log (or kids history) Usage history
kids l 60                         kids limit 60              Set daily limit
kids l off                        kids limit off             Disable daily limit
kids v en / kn / off              kids voice en / kn / off   Voice warnings
kids w on / off                   kids warnings on / off     Advance warnings
kids p s                          kids pin set               Set parent PIN
kids p off                        kids pin off               Disable parent PIN
kids a ls                         kids allow list            Show approved domains
kids a add example.com            kids allow add example.com Approve domain
kids a rm example.com             kids allow remove example.com Remove domain
kids a on / off                   kids allow on / off        Website restrictions
kids d pw                         kids dashboard password     Set dashboard passphrase
kids d                            kids dashboard start        Start private dashboard
kids d x                          kids dashboard stop         Stop private dashboard
kids t                            kids tray                   Launch optional tray
kids b start                      kids bridge start          Start monitor without a timer
kids b s                          kids bridge status         Check monitor health
kids diag                         kids doctor                Diagnose bridge startup
kids b x                          kids bridge stop            Stop monitor (timer stays)
kids ?                            kids help                   Show this help

Short/full forms can be mixed, e.g. kids allow rm example.com or kids a remove example.com.
Keywords are case-insensitive. Existing kids dashboard, kids -h, kids --help and kids /? still work.
"""

COMMAND_ALIASES = {
    "s": "status", "c": "cancel", "h": "hibernate",
    "lg": "log", "history": "log", "l": "limit", "v": "voice",
    "w": "warnings", "p": "pin", "a": "allow", "allowlist": "allow",
    "d": "dashboard", "t": "tray", "b": "bridge",
    "e": "extend", "r": "reduce", "diag": "doctor",
    "?": "help", "-h": "help", "--help": "help", "/?": "help",
}
SUBCOMMAND_ALIASES = {
    "allow": {"ls": "list", "rm": "remove"},
    "pin": {"s": "set"},
    "dashboard": {"pw": "password", "x": "stop"},
    "bridge": {"x": "stop", "s": "status"},
}
NO_SWITCH_ALIASES = {"no", "noswitch", "no-switch", "no switch", "--no-switch", "0"}


def normalize_args(argv):
    """Translate equivalent CLI spellings before dispatch or PIN authorization."""
    args = list(argv)
    if not args:
        return ["30"]
    cmd = args[0].lower()
    cmd = COMMAND_ALIASES.get(cmd, cmd)
    rest = args[1:]
    if cmd == "start":
        if not rest:
            return ["30"]
        cmd, rest = rest[0], rest[1:]
        if not re.fullmatch(r"[0-9]+", cmd):
            raise ControlError("Use kids start [minutes] [noswitch|allowed switches].")
    if re.fullmatch(r"[0-9]+", cmd):
        if len(rest) == 2 and [v.lower() for v in rest] == ["no", "switch"]:
            rest = ["0"]
        elif len(rest) == 1 and rest[0].lower() in NO_SWITCH_ALIASES:
            rest = ["0"]
        return [cmd, *rest]
    if cmd in ("extend", "reduce"):
        if len(rest) != 1 or not re.fullmatch(r"[0-9]+", rest[0]) or int(rest[0]) == 0:
            raise ControlError(f"Use kids {cmd} <positive minutes>.")
        return [("+" if cmd == "extend" else "-") + rest[0]]
    if rest and cmd in {"limit", "voice", "warnings", "pin", "allow", "dashboard", "bridge"}:
        sub = rest[0].lower()
        rest[0] = SUBCOMMAND_ALIASES.get(cmd, {}).get(sub, sub)
    if cmd == "dashboard" and rest == ["start"]:
        rest = []
    return [cmd, *rest]

def request_local(port, path, method="GET"):
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
        headers={"X-Kids-Token": config()["token"]})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=1.5) as response:
        return json.load(response)

EXISTING_BRIDGE_GRACE_SECONDS = 6

def bridge_probe():
    """Distinguish authenticated health, an unopened port, a pending response and a conflict."""
    try:
        health = request_local(PORT, "/health")
    except ControlError:
        raise
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return "conflict", "Port 47632 is occupied by a bridge with a different token. Stop the old installation using its own kids.bat bridge stop, or restart Windows."
        return "conflict", f"Port 47632 returned HTTP {exc.code}; an older bridge or another service may be running. Stop the old bridge or restart Windows."
    except (OSError, ValueError):
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=.5):
                pass
        except OSError:
            return "offline", "No bridge is responding on port 47632."
        return "unready", "Port 47632 accepts connections but has not returned valid bridge health yet."
    if isinstance(health, dict) and health.get("version") == VERSION:
        return "ready", f"Bridge connected ({VERSION})."
    if isinstance(health, dict) and isinstance(health.get("version"), str):
        return "conflict", "A different bridge version is running. Stop it using its existing installation, or restart Windows."
    return "conflict", "An incompatible service is answering on port 47632."

def bridge_diagnostics():
    print("Version:", VERSION)
    print("Mode:", "portable" if core.PORTABLE_MODE else "scripts")
    print("Configuration folder:", core.PORTABLE_HOME if core.PORTABLE_MODE else core.ROOT)
    print("Bridge: 127.0.0.1:47632")
    try:
        status, detail = bridge_probe()
        print(status.upper() + ":", detail)
    except (ControlError, OSError, ValueError) as exc:
        print("CONFIGURATION ERROR:", exc)
    print("Bridge log:", core.STATE_DIR / "bridge.log")
    print("Worker output:", core.worker_log_path("bridge.py"))
    print("Diagnostics do not start or cancel a timer.")
    return 0

def ensure_bridge():
    # Serialize check/launch/wait across CLI, console and tray invocations.
    # This is separate from the state and bridge-lifetime locks.
    with core.Store().lock(timeout=50, name="bridge-start.lock"):
        return _ensure_bridge_locked()

def _ensure_bridge_locked():
    status, detail = bridge_probe()
    if status == "ready":
        return
    if status == "conflict":
        raise ControlError(detail)
    if status == "unready":
        # A pre-existing worker may still be initializing. Never spawn a competing
        # process while the port is occupied, even if the health probe times out.
        end = time.monotonic() + EXISTING_BRIDGE_GRACE_SECONDS
        while time.monotonic() < end:
            time.sleep(.25)
            status, detail = bridge_probe()
            if status == "ready":
                return
            if status == "conflict":
                raise ControlError(detail)
        raise ControlError("Port 47632 did not return valid bridge health. Run kids doctor and check the listener. No new bridge was launched.")
    # Do not register a timer until the authenticated monitor is reachable.
    if core.PORTABLE_MODE:
        print("Starting background monitor (first start may take up to 45 seconds)...")
    try:
        process = launch("bridge.py")
    except OSError as exc:
        core.log(f"Bridge process launch failed: {type(exc).__name__}: {exc}")
        raise ControlError(f"Could not launch bridge process: {exc}. Run kids doctor.") from exc
    end = time.monotonic() + (45 if core.PORTABLE_MODE else 6)
    while time.monotonic() < end:
        time.sleep(.25)
        status, detail = bridge_probe()
        if status == "ready":
            return
        if status == "conflict":
            raise ControlError(detail)
        # Both offline and unready are transient while our own worker is alive.
        # TCP listen can precede HTTP readiness; keep waiting within the deadline.
        code = process.poll()
        if code is not None:
            error = f"Bridge worker exited with code {code}. Check {core.worker_log_path('bridge.py')} and bridge.log; run kids doctor."
            core.log(error)
            raise ControlError(error)
    error = f"Bridge startup timed out. Check {core.worker_log_path('bridge.py')} and bridge.log; run kids doctor. No new timer was scheduled."
    core.log(error)
    raise ControlError(error)

def authorize(control):
    encoded = control.settings()["pin_hash"]
    if encoded and not verify_secret(getpass.getpass("Parent PIN: "), encoded):
        raise ControlError("Incorrect parent PIN")

def new_secret(label, pattern, error):
    one = getpass.getpass(label + ": ")
    if not pattern(one):
        raise ControlError(error)
    if one != getpass.getpass("Confirm: "):
        raise ControlError("Values do not match")
    return secret_hash(one)

def format_time(value):
    return dt.datetime.fromtimestamp(value).strftime("%Y-%m-%d %H:%M:%S") if value else "-"

def print_status(s):
    print("Timer ACTIVE" if s["active"] else "Timer INACTIVE")
    if s["active"]:
        print("Hibernate at:", format_time(s["deadline"]))
        print("Remaining: {:.1f} minutes".format(s["remainingSeconds"] / 60))
        print("Video monitor:", s["mode"].upper())
        if s["allowedSwitches"] is not None:
            print(f"Switches: {s['switches']} / {s['allowedSwitches']} allowed")
    print("Extension:", s["extension"].upper())
    print(f"Today: {s['todayMinutes']:.1f} minutes" + (f" / {s['dailyLimit']} allowed" if s["dailyLimit"] else " (no limit)"))
    print(f"Voice: {s['voice']} | Advance warnings: {'on' if s['warnings'] else 'off'} | PIN: {'on' if s['pinEnabled'] else 'off'}")
    print("Website allowlist:", "ON (active timer only)" if s["allowlistEnabled"] else "OFF")

def print_history(s):
    print("Daily session usage (local time; not actual video playback):")
    for day in s["week"]:
        print(f"  {day['date']}  {day['minutes']:7.2f} min")
    print("Recent completed sessions (up to 15):")
    for item in s["history"]:
        print(f"  {format_time(item['started'])}  {max(0,item['deadline']-item['started'])/60:.1f} min  {item['reason']}  switches={item['switches']}")

def main(argv=None):
    try:
        args = normalize_args(sys.argv[1:] if argv is None else argv)
        cmd = args[0]
        if cmd == "help" and len(args) == 1:
            print(HELP); return 0
        if cmd == "doctor" and len(args) == 1:
            return bridge_diagnostics()
        if cmd == "bridge" and args[1:] == ["status"]:
            return bridge_diagnostics()
        control = Controller()
        if cmd == "status" and len(args) == 1:
            print_status(control.status())
            with control.store.lock():
                current = control.active(control.store.read(), control.clock())
                if current and current["baseline"]: print("Selected video ID:", current["baseline"])
            try:
                print("Windows task:", "scheduled" if control.scheduler.status()["active"] else "not scheduled")
            except Exception as exc:
                print("Windows task status unavailable:", exc)
            return 0
        if cmd == "log" and len(args) == 1:
            print_history(control.status()); return 0
        if cmd == "allow" and args[1:] == ["list"]:
            s = control.status()
            print("Allowlist:", "on" if s["allowlistEnabled"] else "off")
            print("\n".join(s["allowedDomains"]) or "(empty)"); return 0
        if cmd == "tray" and len(args) == 1:
            import importlib.util
            if not importlib.util.find_spec("pystray") or not importlib.util.find_spec("PIL"):
                raise ControlError("Install optional packages: python -m pip install -r requirements-tray.txt")
            ensure_bridge(); launch("tray.py"); print("Tray launched."); return 0
        authorize(control)
        if re.fullmatch(r"\d+", cmd) and len(args) <= 2:
            switches = None
            if len(args) == 2: switches = args[1]
            ensure_bridge(); result = control.start(cmd, switches)
        elif re.fullmatch(r"[+-]\d+", cmd) and len(args) == 1:
            ensure_bridge(); result = control.adjust(cmd.replace("+", ""))
        elif cmd == "cancel" and len(args) == 1:
            result = control.cancel()
        elif cmd == "hibernate" and len(args) == 1:
            ensure_bridge(); result = control.hibernate()
        elif cmd == "limit" and len(args) == 2:
            result = control.setting("daily_limit", 0 if args[1] == "off" else args[1])
        elif cmd == "voice" and len(args) == 2:
            result = control.setting("voice", args[1].lower())
        elif cmd == "warnings" and len(args) == 2 and args[1] in ("on", "off"):
            result = control.setting("warnings", args[1] == "on")
        elif cmd == "pin" and args[1:] in (["set"], ["off"]):
            encoded = new_secret("New parent PIN", lambda x: bool(re.fullmatch(r"[0-9]{6,12}", x)), "Use 6–12 digits") if args[1] == "set" else None
            result = control.setting("pin_hash", encoded)
        elif cmd == "allow" and ((len(args) == 2 and args[1] in ("on", "off")) or (len(args) == 3 and args[1] in ("add", "remove"))):
            result = control.allow(args[1], args[2] if len(args) == 3 else None)
        elif cmd == "dashboard" and args[1:] == ["password"]:
            encoded = new_secret("Dashboard passphrase", lambda x: 12 <= len(x) <= 128, "Use a unique passphrase of 12–128 characters")
            result = control.setting("dashboard_hash", encoded)
        elif cmd == "dashboard" and args[1:] == ["stop"]:
            request_local(DASHBOARD_PORT, "/stop", "POST"); print("Dashboard stopping."); return 0
        elif cmd == "dashboard" and len(args) == 1:
            if not control.settings()["dashboard_hash"]: raise ControlError("Run kids dashboard password first")
            ensure_bridge()
            try:
                running = request_local(DASHBOARD_PORT, "/health").get("version") == VERSION
            except Exception: running = False
            if not running:
                launch("dashboard.py")
                for _ in range(80 if core.PORTABLE_MODE else 12):
                    time.sleep(.25)
                    try:
                        if request_local(DASHBOARD_PORT, "/health").get("version") == VERSION: running = True; break
                    except Exception: pass
            if not running: raise ControlError("Dashboard failed to start. Check bridge.log.")
            print("Dashboard: http://127.0.0.1:47633 (username parent)")
            print("For private phone access: tailscale serve --bg http://127.0.0.1:47633")
            return 0
        elif cmd == "bridge" and args[1:] == ["start"]:
            ensure_bridge(); print("Background monitor running."); return 0
        elif cmd == "bridge" and args[1:] == ["stop"]:
            request_local(PORT, "/stop", "POST"); print("Monitor stopping; existing Windows task stays scheduled."); return 0
        else:
            raise ControlError("Unknown command. Run kids help.")
        print_status(result)
        return 0
    except (ControlError, OSError, ValueError, EOFError, KeyboardInterrupt) as exc:
        print("Error:", str(exc) or "Cancelled", file=sys.stderr); return 1

if __name__ == "__main__":
    sys.exit(main())
