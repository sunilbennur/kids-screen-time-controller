KIDS SCREEN TIME - NO SWITCH MODE (v1.2.2 - centered banner and extension reload fix)
=================================
Prerequisites: Windows 11, existing working KidsScreenTime scheduled task
permissions, Chrome with Unhook, Python 3 available as "python" (Tkinter
recommended for the Windows overlay), C:\Scripts
on your user PATH.

UPGRADING AN EXISTING INSTALLATION
- Run kids c; extract all files to C:\Scripts, overwriting existing files.
- Restart Windows so the old background bridge stops.
- Open chrome://extensions and click Reload on Kids No Switch. Refresh ALL open YouTube tabs.
- Your existing bridge configuration and token are retained; no setup.bat rerun needed.

ONE-TIME SETUP
1. Run kids cancel using your old script.
2. Back up your old C:\Scripts\kids.bat and C:\Scripts\kids.ps1.
3. Extract all files from this ZIP directly into C:\Scripts, keeping the
   extension directory intact. Replace kids.bat and kids.ps1.
4. Run C:\Scripts\setup.bat once. This generates a random local bridge token
   and Chrome extension configuration; no packages need to be installed.
5. Open chrome://extensions in Chrome. Enable Developer mode, click
   Load unpacked, and choose C:\Scripts\extension.
6. Leave Unhook enabled. Reload the YouTube video tab.

DAILY USE
- Start one selected video in the existing Chrome profile.
- Run kids 20 no from CMD; return to the video.
- Run kids s after a few seconds; confirm No-switch: ARMED and the
  expected video ID. Until ARMED, the first detected active video becomes
  the baseline, so do not hand the device to your child before checking.
- You may close CMD. Normal timer will hibernate after 20 minutes.
- If a different video ID is opened/detected, a large topmost red countdown
  banner appears at the center of the video, including fullscreen mode. There is no
  modal OK dialog. If the Tkinter overlay cannot open, a matching banner in
  the current YouTube tab is the fallback.
  The existing timer is shortened to at most one minute, never extended.
  The red banner disappears when time expires, or kids c cancels the timer,
  or a new timer is started.
- kids 30          : normal timer, no monitoring
- kids 30 no : replace prior timer, use new baseline
- kids s      : show remaining minutes and whether monitoring is armed
- kids c           : cancel timer and disable monitoring
- Full commands kids status, kids cancel and kids 30 noswitch still work.
- kids             : default 30-minute normal timer

TEST WITH AN ADULT
Start a video, run kids 3 no, verify ARMED, then choose another
video while using YouTube fullscreen. Confirm the red countdown banner and
status show a shortened timer. Verify
hibernation and PIN/password on resume. Use kids cancel to abort a test.
If a warning is still missing, check %LOCALAPPDATA%\KidsScreenTime\bridge.log.
If normal scheduling fails with Access Denied, run CMD as Administrator
under the same Windows account, as for the previous script.

LIMITATIONS
This is a convenience feature, not tamper-proof parental control. It
monitors only Chrome profiles where the extension is installed and enabled.
Incognito, another profile/browser, closing Chrome, disabling the extension,
stopping the helper, or cancelling the task can bypass detection.
YouTube page variants not using recognizable video IDs may be missed.
Chrome periodic checks may be delayed if a tab is suspended or the browser
is closed; the original scheduled hibernation timer remains independent.
The timer uses the current interactive account; it is not configured to
wake a device for a missed trigger. No lock/hibernate execution test was
possible from the development machine. Test on your laptop first.

PRIVACY AND REVERSAL
Only YouTube video IDs (not titles or full URLs) are sent to a loopback-only
HTTP endpoint, protected by a per-installation random token. No network
services outside your PC are used by the monitor. A small Python bridge
remains idle in the background until sign-out; cancel disables monitoring.
To uninstall, run kids cancel, remove the extension from chrome://extensions,
restore the backed-up scripts and sign out/restart to stop the local bridge.
