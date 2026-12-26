"""Portable entry point for the single-file Windows build.

The console and all independent workers use the same executable and controller.
Only generated configuration and Chrome extension files live in a stable per-user folder.
"""
from __future__ import annotations

import json
from pathlib import Path
import secrets
import sys
import uuid

import core
import controller

ASSET_NAMES = ("manifest.json", "background.js", "heartbeat.js")
WORKER_NAMES = frozenset(core.WORKER_ROLES.values())

def write_if_changed(path, content):
    path = Path(path)
    if path.is_file() and path.read_bytes() == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_bytes(content)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def prepare_portable(home=None, resources=None, store=None):
    """Preserve the installation token; copy only known extension assets."""
    home = Path(home or core.PORTABLE_HOME)
    resources = Path(resources or core.ROOT)
    store = store or core.Store()
    with store.lock():
        config_path = home / "bridge_config.json"
        data = core.json_read(config_path, None)
        if data is None:
            data = {"token": secrets.token_urlsafe(32)}
            core.write_json(config_path, data)
        if not isinstance(data, dict) or not isinstance(data.get("token"), str) or len(data["token"]) < 20:
            raise core.ControlError("Portable bridge configuration is invalid. Back it up and repair before continuing.")
        for name in ASSET_NAMES:
            write_if_changed(home / "extension" / name, (resources / "extension" / name).read_bytes())
        write_if_changed(home / "extension" / "config.js",
            ("const BRIDGE_TOKEN = " + json.dumps(data["token"]) + ";\n").encode("utf-8"))
    return home / "extension"

def print_setup(extension):
    print("Portable configuration ready.")
    print("Chrome extension folder:", extension)
    print("First time: chrome://extensions > Developer mode > Load unpacked.")
    print("Choose the folder above, keep Unhook enabled and refresh YouTube tabs.")
    print("If upgrading from scripts, stop the old bridge and disable its old extension first.")

def worker(role, args):
    # Imports are explicit so PyInstaller includes these modules, not arbitrary scripts.
    if role not in WORKER_NAMES or (role == "warning" and len(args) != 5) or (role != "warning" and args):
        print("Invalid background worker arguments.", file=sys.stderr)
        return 1
    try:
        core.config()
        if role == "bridge":
            import bridge
            return bridge.main()
        if role == "dashboard":
            import dashboard
            return dashboard.main()
        if role == "warning":
            import warning
            warning.main(args)
        elif role == "tray":
            import tray
            tray.main()
        return 0
    except Exception as exc:
        message = f"Portable {role} worker failed: {type(exc).__name__}: {exc}"
        core.log(message)
        print(message, file=sys.stderr, flush=True)
        return 1

def self_test():
    """Packaging smoke test; no scheduler actions or background workers."""
    import tkinter
    import pystray
    from PIL import Image
    for name in ASSET_NAMES:
        if not (core.ROOT / "extension" / name).is_file():
            raise core.ControlError(f"Missing bundled extension asset: {name}")
    if not (core.ROOT / "scheduler.ps1").is_file():
        raise core.ControlError("Missing bundled scheduler.ps1")
    # Import worker modules to validate frozen imports. No main() is called.
    import bridge
    import dashboard
    import tray
    import warning
    # Validate Tkinter resources without displaying a window.
    interpreter = tkinter.Tcl()
    interpreter.eval("info patchlevel")
    Image.new("RGB", (1, 1))
    print("Portable self-test passed.")
    return 0

def parse_console_line(line):
    # All controller arguments are simple keywords, domains or numbers, not file paths.
    # shlex supports quotes; do not execute the line as a system shell command.
    import shlex
    args = shlex.split(line, posix=True)
    if args and args[0].lower() in ("kids", "kids.exe"):
        args.pop(0)
    return args

def command(args):
    if args and args[0].lower() == "setup" and len(args) == 1:
        print_setup(prepare_portable())
        return 0
    return controller.main(args)

def console():
    first_run = not (core.PORTABLE_HOME / "bridge_config.json").is_file()
    extension = prepare_portable()
    print(f"Kids Screen Time Controller {core.VERSION} - Portable")
    if first_run:
        print_setup(extension)
    print("Type help or ? for commands, setup for the Chrome extension path, exit to close.")
    print("Closing this console does not cancel a timer or stop its background monitor.")
    print("Chrome extension:", extension)
    while True:
        try:
            line = input("kids> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line.strip():
            continue
        try:
            args = parse_console_line(line)
            if args and args[0].lower() in ("exit", "quit") and len(args) == 1:
                return 0
            # Blank input is ignored; an explicit 'kids' or 'start' starts default 30 minutes.
            command(args)
        except (ValueError, OSError, core.ControlError) as exc:
            print("Error:", exc, file=sys.stderr)

def main(argv=None):
    core.PORTABLE_MODE = True
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if args == ["--version"]:
            print(core.VERSION)
            return 0
        if args == ["--self-test"]:
            return self_test()
        if len(args) >= 2 and args[0] == "--worker":
            return worker(args[1], args[2:])
        if not args or args == ["--console"]:
            return console()
        # Help is read-only and should not create files.
        if controller.normalize_args(args) == ["help"]:
            print("Portable: bare kids.exe opens the console; kids.exe start starts 30 minutes.")
            print("kids.exe setup shows the stable Chrome extension folder. Type exit in the console to close.")
            return controller.main(args)
        if args == ["setup"]:
            return command(args)
        prepare_portable()
        return command(args)
    except (core.ControlError, OSError, ValueError, ImportError) as exc:
        print("Error:", exc, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
