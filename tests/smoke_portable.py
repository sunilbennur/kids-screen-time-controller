"""Run the actual packaged executable on Windows, without ever registering a timer."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error

def main():
    exe = Path(sys.argv[1]).resolve()
    if not exe.is_file():
        raise RuntimeError("Missing executable")
    with tempfile.TemporaryDirectory(prefix="kids-portable-smoke-") as temp:
        env = {**os.environ, "LOCALAPPDATA": temp}
        # Packaged binary must not depend on current directory being the repo checkout.
        def run(*args, input_text=None, expected=None):
            # Execute by absolute path; no shell.
            result = subprocess.run([str(exe), *args], cwd=temp, env=env,
                input=input_text, capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=90)
            if result.returncode != 0:
                raise RuntimeError(f"{args}: exit {result.returncode}: {result.stderr[:500]}")
            if expected and expected not in result.stdout:
                raise RuntimeError(f"{args}: missing expected output {expected!r}")
            return result.stdout
        run("--version", expected="2.1.1")
        run("--self-test", expected="Portable self-test passed")
        run("help", expected="kids hibernate")
        run("setup", expected="Portable configuration ready")
        home = Path(temp) / "KidsScreenTime" / "portable"
        token = json.loads((home / "bridge_config.json").read_text(encoding="utf-8"))["token"]
        assert len(token) >= 20 and token in (home / "extension" / "config.js").read_text(encoding="utf-8")
        run("setup")
        assert json.loads((home / "bridge_config.json").read_text(encoding="utf-8"))["token"] == token
        run(input_text="help\ns\nexit\n", expected="Timer INACTIVE")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def health():
            request = urllib.request.Request("http://127.0.0.1:47632/health", headers={"X-Kids-Token":token})
            with opener.open(request, timeout=2) as response:
                return json.load(response)
        # First process launches and exits; a fresh process must still reach the detached bridge.
        try:
            # Exercise the exact double-click console command path, not only argv.
            run(input_text="kids b start\nkids status\nexit\n", expected="Background monitor running")
            run("b", "s", expected="READY: Bridge connected")
            # A second worker must exit instead of stealing the same TCP port.
            duplicate = subprocess.run([str(exe), "--worker", "bridge"], cwd=temp, env=env,
                capture_output=True, timeout=30)
            if duplicate.returncode == 0:
                raise RuntimeError("Duplicate worker unexpectedly succeeded")
            assert health()["version"].startswith("2.1.1")
            run("b", "start", expected="Background monitor running")
            run("status", expected="Timer INACTIVE")
        finally:
            try:
                # Only stop the bridge if authenticated to our unique temporary token.
                health()
                run("b", "x", expected="Monitor stopping")
                # Allow the PyInstaller child to shut down and clean its own extraction directory.
                for _ in range(30):
                    time.sleep(.2)
                    try:
                        health()
                    except (OSError, urllib.error.URLError):
                        break
            except (OSError, urllib.error.URLError):
                pass
        print("Windows executable smoke test passed (version, resources, setup, console, aliases, detached bridge and duplicate worker rejection).")

if __name__ == "__main__":
    main()
