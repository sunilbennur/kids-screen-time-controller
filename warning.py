"""Native, non-modal red countdown above the selected screen, no OK button."""
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
import math
import sys
import time
import uuid

from bridge import STATE, log, parse_deadline, read_json


def remaining_seconds(deadline, now=None):
    return max(0, math.ceil((deadline - (now or datetime.now(timezone.utc))).total_seconds()))


def active_monitor():
    """Take a snapshot of the monitor containing the foreground window."""
    user32 = ctypes.windll.user32
    try:
        user32.SetProcessDPIAware()
        class MonitorInfo(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.MonitorFromWindow.restype = wintypes.HANDLE
        monitor = user32.MonitorFromWindow(user32.GetForegroundWindow(), 2)
        info = MonitorInfo()
        info.cbSize = ctypes.sizeof(info)
        user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MonitorInfo)]
        if user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            r = info.rcMonitor
            return r.left, r.top, r.right, r.bottom
    except Exception as exc:
        log("Warning monitor selection fallback: " + str(exc))
    return None


def pin_window(root, x, y, width, height):
    """Keep overlay above normal/fullscreen browser windows without requesting focus."""
    try:
        user32 = ctypes.windll.user32
        user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user32.GetAncestor.restype = wintypes.HWND
        hwnd = user32.GetAncestor(root.winfo_id(), 2) or root.winfo_id()
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        # HWND_TOPMOST, SWP_NOACTIVATE | SWP_SHOWWINDOW
        user32.SetWindowPos(hwnd, wintypes.HWND(-1), x, y, width, height, 0x0010 | 0x0040)
    except Exception:
        root.lift()


def show_warning(session, deadline):
    import tkinter as tk
    session = str(uuid.UUID(session))
    ready = STATE / ("warning-" + session + ".json")
    bounds = active_monitor()
    root = tk.Tk()
    root.withdraw()
    root.title("Kids Screen Time Warning")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg="#101010")
    left, top, right, bottom = bounds or (0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
    width = max(300, min(850, int((right-left)*0.88)))
    height = 148
    x, y = left + ((right-left-width)//2), top + ((bottom-top-height)//2)
    root.geometry(f"{width}x{height}+0+0")
    canvas = tk.Canvas(root, width=width, height=height, bg="#101010", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    # Red rounded banner, matching the supplied example.
    d = 2
    r = 18
    points = [d+r,d,width-d-r,d,width-d,d,width-d,d+r,width-d,height-d-r,
              width-d,height-d,width-d-r,height-d,d+r,height-d,d,height-d,
              d,height-d-r,d,d+r,d,d,d+r,d]
    canvas.create_polygon(points, smooth=True, splinesteps=36, fill="#AD1919",
                          outline="#D14C42", width=1)
    canvas.create_text(width/2, 29, text="⚠  KIDS SCREEN TIME WARNING",
                       fill="#FFF5F5", font=("Segoe UI", 13, "bold"))
    canvas.create_text(width/2, 68, text="Video changed. Computer will hibernate in",
                       fill="#FFFFFF", font=("Segoe UI", 15), width=width-24)
    countdown = canvas.create_text(width/2, 112, text="", fill="#FFFFFF",
                                   font=("Segoe UI", 25, "bold"))
    last_ready = 0.0
    root.deiconify()
    root.update_idletasks()
    pin_window(root, x, y, width, height)

    def tick():
        nonlocal last_ready
        now = datetime.now(timezone.utc)
        seconds = remaining_seconds(deadline, now)
        state = read_json(STATE / "state.json")
        # Cancel or replace the session -> close this overlay.
        if not seconds or not (STATE / "state.json").exists() or (
            state and (state.get("session") != session or state.get("mode") != "noswitch")
        ):
            root.destroy()
            return
        canvas.itemconfigure(countdown, text=f"{seconds} {'second' if seconds == 1 else 'seconds'}")
        if time.monotonic() - last_ready >= 1:
            try:
                ready.write_text(json.dumps({"session": session, "timestamp": now.isoformat()}),
                                 encoding="utf-8")
            except OSError:
                pass
            last_ready = time.monotonic()
            pin_window(root, x, y, width, height)
        root.after(100, tick)

    try:
        tick()
        root.mainloop()
    finally:
        try:
            ready.unlink(missing_ok=True)
        except OSError:
            pass


if __name__ == "__main__":
    try:
        show_warning(sys.argv[1], parse_deadline(sys.argv[2]))
    except Exception as exc:
        # The browser warning remains available when Tkinter is unavailable.
        log("Native red warning unavailable: " + str(exc))
        raise SystemExit(1)
