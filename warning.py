"""Non-modal centered native warning; closes when its timer changes."""
import math
import subprocess
import sys
import time
import tkinter as tk
from core import Store, STATE_DIR, write_json, log, powershell_path, external_program_environment

MESSAGES = {
    "five": ("SCREEN TIME REMINDER", "Screen time is ending soon.", "#B66A10"),
    "minute": ("SCREEN TIME REMINDER", "Screen time is ending soon.", "#B66A10"),
    "final": ("SCREEN TIME ENDING", "Computer will hibernate in", "#AD1919"),
    "violation": ("KIDS SCREEN TIME WARNING", "Video changed. Computer will hibernate in", "#AD1919"),
    "health": ("VIDEO MONITOR DISCONNECTED", "Chrome monitoring is unavailable. The timer is still active.", "#805421"),
}
VOICE = {
    "en": {"five":"Screen time is ending soon.", "minute":"Screen time will end soon.", "final":"Ten seconds remaining.", "violation":"Video changed. The computer will hibernate soon."},
    "kn": {"five":"ಪರದೆಯ ಸಮಯ ಶೀಘ್ರದಲ್ಲೇ ಮುಗಿಯುತ್ತದೆ.", "minute":"ಪರದೆಯ ಸಮಯ ಮುಗಿಯಲಿದೆ.", "final":"ಹತ್ತು ಸೆಕೆಂಡುಗಳು ಉಳಿದಿವೆ.", "violation":"ವೀಡಿಯೊ ಬದಲಾಯಿಸಲಾಗಿದೆ. ಕಂಪ್ಯೂಟರ್ ಶೀಘ್ರದಲ್ಲೇ ಹೈಬರ್ನೇಟ್ ಆಗುತ್ತದೆ."},
}

def speak(language, kind):
    if language not in VOICE or kind not in VOICE[language]:
        return None
    # Static messages passed as UTF-16LE encoded PowerShell, without interpolating user input.
    import base64
    msg = VOICE[language][kind].replace("'", "''")
    fallback = VOICE["en"][kind].replace("'", "''")
    code = "Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    if language == "kn":
        code += "$v=$s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -like 'kn*'} | Select-Object -First 1; "
        code += f"if($v){{$s.SelectVoice($v.VoiceInfo.Name);$s.Speak('{msg}')}}else{{$s.Speak('{fallback}')}}"
    else:
        code += f"$v=$s.GetInstalledVoices() | Where-Object {{$_.Enabled -and $_.VoiceInfo.Culture.Name -like 'en*'}} | Select-Object -First 1; if($v){{$s.SelectVoice($v.VoiceInfo.Name)}}; $s.Speak('{msg}')"
    with external_program_environment() as env:
        return subprocess.Popen([powershell_path(),"-NoProfile","-EncodedCommand",base64.b64encode(code.encode("utf-16le")).decode()],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))

def main(argv=None):
    session, deadline, kind, until, voice = sys.argv[1:] if argv is None else argv
    deadline, until = float(deadline), float(until)
    title, message, color = MESSAGES[kind]
    store = Store()
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg=color)
    width = min(850, int(root.winfo_screenwidth()*.85))
    height = 160 if kind != "health" else 120
    root.geometry(f"{width}x{height}+{(root.winfo_screenwidth()-width)//2}+{(root.winfo_screenheight()-height)//2}")
    tk.Label(root, text="⚠  "+title, bg=color, fg="white", font=("Segoe UI",16,"bold")).pack(pady=(13,7))
    tk.Label(root, text=message, bg=color, fg="white", font=("Segoe UI",14), wraplength=width-35).pack()
    counter = tk.Label(root,bg=color,fg="white",font=("Segoe UI",25,"bold"))
    if kind != "health": counter.pack(pady=(4,0))
    audio = None
    try: audio = speak(voice, kind)
    except OSError as exc: log(f"Voice unavailable: {exc}")
    def update():
        try:
            now = time.time()
            with store.lock(timeout=1):
                current = store.read()["session"]
            if now >= until or not current or current["id"] != session or abs(current["deadline"]-deadline) > .01:
                root.destroy(); return
            counter.configure(text=f"{max(0,math.ceil(deadline-now))} seconds")
            if kind == "violation":
                write_json(STATE_DIR / "warning-ready.json", {"session":session,"deadline":deadline,"seen":now})
            root.lift()
            root.after(500, update)
        except Exception:
            root.destroy()
    root.after(0, update)
    try: root.mainloop()
    finally:
        if audio and audio.poll() is None:
            audio.terminate()

if __name__ == "__main__":
    try: main()
    except Exception as exc: log(f"Native warning failed: {exc}")
