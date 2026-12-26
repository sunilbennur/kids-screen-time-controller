"""Optional system tray utility. Each mutation asks for the parent PIN if enabled."""
import queue
import threading
import tkinter as tk
from tkinter import simpledialog, messagebox
from core import Controller, ControlError, verify_secret, log

def main():
    import pystray
    from PIL import Image, ImageDraw
    c=Controller()
    jobs=queue.Queue()
    root=tk.Tk(); root.withdraw()
    image=Image.new("RGBA",(64,64),(0,0,0,0)); draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((4,4,60,60),radius=16,fill="#176b57")
    draw.ellipse((15,15,49,49),outline="white",width=4); draw.line((32,20,32,32,41,37),fill="white",width=4)
    def queue_job(action): return lambda icon,item: jobs.put(action)
    def status_label(item):
        try:
            s=c.status()
            return f"{s['remainingSeconds']/60:.1f} min remaining" if s["active"] else "No active timer"
        except Exception: return "Status unavailable"
    menu=pystray.Menu(pystray.MenuItem(status_label,lambda *_:None,enabled=False),
        pystray.MenuItem("Start 30 minutes",queue_job("start")),
        pystray.MenuItem("Start 30 min / no switch",queue_job("no")),
        pystray.MenuItem("Add 10 minutes",queue_job("extend")),
        pystray.MenuItem("Reduce 5 minutes",queue_job("reduce")),
        pystray.MenuItem("Cancel timer",queue_job("cancel")),
        pystray.MenuItem("Hibernate now",queue_job("hibernate")),
        pystray.MenuItem("Exit tray (timer stays active)",queue_job("exit")))
    icon=pystray.Icon("kids-screen-time",image,"Kids Screen Time",menu)
    icon.run_detached()
    def poll():
        try:
            action=jobs.get_nowait()
        except queue.Empty:
            action=None
        if action=="exit":
            icon.stop(); root.destroy(); return
        if action:
            try:
                encoded=c.settings()["pin_hash"]
                if encoded:
                    pin=simpledialog.askstring("Parent PIN","Enter parent PIN",show="*",parent=root)
                    if pin is None: return root.after(250,poll)
                    if not verify_secret(pin,encoded): raise ControlError("Incorrect parent PIN")
                if action=="start": c.start(30)
                elif action=="no": c.start(30,0)
                elif action=="extend": c.adjust(10)
                elif action=="reduce": c.adjust(-5)
                elif action=="cancel": c.cancel()
                elif action=="hibernate": c.hibernate()
            except Exception as exc:
                messagebox.showerror("Kids Screen Time",str(exc),parent=root)
            icon.update_menu()
        root.after(250,poll)
    root.after(250,poll); root.mainloop()

if __name__=="__main__":
    try: main()
    except Exception as exc: log(f"Tray unavailable: {exc}")
