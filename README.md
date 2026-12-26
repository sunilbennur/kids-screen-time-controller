# Kids Screen Time Controller

**Current preview: v2.1.1-preview.2** · Windows 11 · Google Chrome

A local-first parental screen-time controller. Start a timer, optionally limit YouTube video switching, and automatically lock and hibernate the PC when the time expires.

- Portable Windows executable — no Python installation required.
- Short and full commands, background timer, centered warnings and optional English/Kannada speech.
- Daily time budget, usage history, parent PIN and website allowlist.
- Optional system tray and private phone dashboard through Tailscale.

> This is a supervised-use convenience tool, not a tamper-proof parental-control or content-filtering system. Test on your PC before relying on it.

## Quick start (recommended)

### 1. Download

Open [Windows portable build](https://github.com/sunilbennur/kids-screen-time-controller/actions/workflows/portable-build.yml), select the latest successful run for the version you want, and download the **kids-portable-windows-x64** artifact.

Extract the ZIP to a normal user-writable folder. It contains `kids.exe` and `kids.exe.sha256`. The portable build targets Windows x64 and is unsigned. Verify the checksum against `kids.exe.sha256` and use only a trusted repository build; do not disable Windows security.

```powershell
Get-FileHash .\kids.exe -Algorithm SHA256
Get-Content .\kids.exe.sha256
```

### 2. Configure Windows and Chrome

- Check that Windows supports Hibernate using `powercfg /a`. If supported but disabled, run `powercfg /hibernate on` from an elevated CMD. Configure Windows to require a password/PIN on resume.
- Double-click `kids.exe` as your normal Windows user. It creates a local token and extracts the Chrome extension automatically.
- Open `chrome://extensions`, enable **Developer mode**, select **Load unpacked**, and choose:

```text
%LOCALAPPDATA%\KidsScreenTime\portable\extension
```

The extension is named **Kids No Switch** (version **2.0.0**). Type `setup` in the portable console to show the exact folder again. Refresh open YouTube tabs. Unhook is optional and can hide recommendations.

### 3. Start a timer

Select the YouTube video first, then type the following in the portable `kids>` console:

```text
20 no
s
```

Confirm the timer is active, the extension is connected, and the video monitor is **ARMED** with the intended video ID.

The background monitor and Windows scheduled task continue after closing the console. Type `c` to cancel a timer or `exit` to close only the console.

From CMD, use `kids.exe 20 no` or `kids.exe status`; from PowerShell in the executable's directory, use `.\kids.exe status`. Bare `kids.exe` opens the interactive console; `kids.exe start` schedules the default 30 minutes.

## Updating or switching installations

Before replacing the executable, cancel the timer (`c`), stop the bridge (`b x`), stop the dashboard if enabled (`d x`), exit the tray if running, and close the console. Replace `kids.exe` with the updated build. The portable token, settings and Chrome extension folder remain in place.

If switching from the script installation, cancel its timer and stop its workers using its own commands. For an older installation that cannot stop the bridge, save your work and restart Windows. Disable the old Chrome extension and load the portable extension instead. **Do not run the script and portable versions together**: they share the scheduled task, usage state and network ports.

## Command reference

Enter the shortcut or full command below at the `kids>` prompt. The prefix `kids` is optional inside that console. For CMD, prefix the command with `kids.exe` (portable) or `kids` (script mode). All command keywords are case-insensitive.

### Timer and history

| Shortcut | Full command | Action |
|---|---|---|
| `start` | `start` | Start default 30-minute timer |
| `20` | `start 20` | Start or replace a 20-minute timer |
| `20 no` | `start 20 noswitch` | No video switching |
| `30 2` | `start 30 2` | Allow two video changes |
| `s` | `status` | Timer, remaining minutes and monitoring status |
| `c` | `cancel` | Cancel timer |
| `+10` / `e 10` | `extend 10` | Add minutes |
| `-5` / `r 5` | `reduce 5` | Subtract minutes |
| `h` | `hibernate` | Schedule hibernation in roughly five seconds |
| `lg` | `log` / `history` | Usage history |

### Settings

| Shortcut | Full command | Action |
|---|---|---|
| `l 60` | `limit 60` | Set daily budget to 60 minutes |
| `l off` | `limit off` | Disable daily budget |
| `v en` / `v kn` / `v off` | `voice en` / `voice kn` / `voice off` | Voice language or off |
| `w on` / `w off` | `warnings on` / `warnings off` | Advance warnings |
| `p s` / `p off` | `pin set` / `pin off` | Configure parent PIN |
| `a ls` | `allow list` | List approved domains |
| `a add example.com` | `allow add example.com` | Approve a domain |
| `a rm example.com` | `allow remove example.com` | Remove a domain |
| `a on` / `a off` | `allow on` / `allow off` | Website allowlist |

### Dashboard, tray and diagnostics

| Shortcut | Full command | Action |
|---|---|---|
| `d pw` | `dashboard password` | Set dashboard passphrase |
| `d` | `dashboard start` / `dashboard` | Start dashboard |
| `d x` | `dashboard stop` | Stop dashboard |
| `t` | `tray` | Launch tray |
| `b start` | `bridge start` | Start monitor without a timer |
| `b s` | `bridge status` | Check bridge health |
| `diag` | `doctor` | Diagnose bridge and configuration |
| `b x` | `bridge stop` | Stop bridge (timer stays scheduled) |
| `?` | `help` | Show all commands |
| `setup` | `setup` | Show extension folder (portable only) |
| `exit` | `quit` | Close interactive console (portable only) |

For no switching, `no`, `noswitch`, `no-switch`, `no switch`, `--no-switch`, and `0` are equivalent. Timer range: 1–1,440 minutes; allowed changes: 0–100. The daily limit can restrict extensions. Help also accepts `-h`, `--help`, and `/?`; bare `h` means hibernate.

## How monitoring works

- The first observed active YouTube video becomes the baseline. Subsequent observed video changes count toward the allowance (repeated reports of the same video are deduplicated; returning to an earlier video or navigating in another tab may count).
- Exceeding the switch allowance triggers the red countdown and shortens the deadline to **at most one minute** — never later than the original deadline. A violation timer cannot be extended.
- Ordinary warning thresholds are 5 minutes, 1 minute and 10 seconds. Kannada speech requires an accessible Windows desktop speech voice; otherwise it falls back to English.
- Daily limits measure **elapsed scheduled session time**, not actual playback or activity. Cancellation records elapsed time; with a limit enabled, a session cannot exceed local midnight. `log` reports seven day totals and recent sessions.
- The extension health indicator checks browser heartbeat. During monitored sessions, a missing heartbeat produces a local warning; scheduled hibernation remains independent.
- The allowlist applies only to top-level HTTP(S) navigation in the monitored Chrome profile during an active timer. Default approved domains are youtube.com and youtu.be. It does not filter individual videos, existing page content or other browsers, and fails open when the bridge is unavailable.
- The optional 6–12 digit parent PIN protects local commands and tray changes. A user with the same Windows account can still edit files, disable the extension or cancel the scheduled task; it is not an OS security boundary.

## Optional controls

### System tray

Run `tray` to open the tray menu. The portable executable already includes the required packages. In script mode, install them first from the source folder with `python -m pip install -r requirements-tray.txt`. The tray can start, adjust and cancel timers, request hibernation, and exit without canceling the timer.

### Private phone dashboard

1. Run `dashboard password` and choose a unique 12–128 character passphrase.
2. Run `dashboard`. Open `http://127.0.0.1:47633` on the PC and sign in as `parent`.
3. For phone access, connect both devices to your private Tailscale tailnet and run on the PC:

   ```cmd
   tailscale serve --bg http://127.0.0.1:47633
   tailscale serve status
   ```

4. Open the HTTPS URL shown by Tailscale on the phone. Restrict access to trusted devices and users. Refresh the dashboard to update status.

When finished, run `dashboard stop` and remove the dashboard's Serve endpoint. If you use `tailscale serve reset`, note that it clears all Serve configuration.

**Do not use Funnel, public tunnels, port forwarding or plain HTTP over a network.** The dashboard is loopback-only, uses a separate passphrase and authenticated POST actions with CSRF protection. Never expose the bridge on port 47632. The dashboard is inaccessible while the PC is hibernating and cannot wake it. See [Tailscale Serve documentation](https://tailscale.com/kb/1312/serve).

## Troubleshooting

| Issue | Solution |
|---|---|
| Bridge fails to start | Run `diag`, then `b start` and `b s`. The first start can take up to 45 seconds. Check the logs below if it fails. |
| Port 47632 conflict / older bridge | Stop the old installation's workers, or save your work and **restart** Windows. Never terminate an unidentified process. Only one listening PID is expected. |
| Extension disconnected | Check the correct extension folder/profile, reload the extension, and refresh YouTube. Confirm `b s` reports READY. |
| No hibernation | Check `powercfg /a`, the `KidsScreenTime` scheduled task and Windows sign-in/power settings. |
| No speech | Check Windows desktop speech voices, audio output and the selected language. |
| No tray icon | Check the hidden system tray icons and logs; in script mode install tray dependencies. |
| Daily limit prevents start | Check `log` and `limit off` if you intend to disable the cap. |
| Dashboard unreachable | Check that the PC is awake, dashboard is running, and the private HTTPS URL is correct. |

In a separate CMD window, check the listener and logs:

```cmd
netstat -ano | findstr ":47632" | findstr "LISTENING"
type "%LOCALAPPDATA%\KidsScreenTime\bridge.log"
type "%LOCALAPPDATA%\KidsScreenTime\worker-bridge.log"
```

If Windows temporarily retains an exclusive socket after stopping the bridge, wait and retry or restart. For ordinary use, cancel the timer instead of stopping the bridge.

## Source installation / development

For users who prefer the script version, install Python 3.10+ with Tkinter. Extract or clone the repository to `C:\Scripts`, then run:

```cmd
C:\Scripts\setup.bat
```

Load `C:\Scripts\extension` in Chrome (instead of the portable extension). Add `C:\Scripts` to the user PATH if you want to run `kids` from any directory. If PowerShell blocks the unsigned script, use `kids.bat` instead of weakening the machine-wide policy. Bare `kids` in script mode starts a 30-minute timer.

### Build and test

On Windows with Python 3.12 x64:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build-portable.ps1
```

The script runs automated tests and the packaged smoke test, then produces `dist/kids.exe` and its SHA-256 checksum. The [Windows build workflow](https://github.com/sunilbennur/kids-screen-time-controller/actions/workflows/portable-build.yml) uploads the executable artifact; pushing a `v2.1.*` tag creates a draft release.

Run unit tests separately:

```cmd
python -m unittest discover -s tests -v
```

Before publishing, test on Windows with an adult: save open work, verify timer start/cancel and actual hibernation/password on resume, fullscreen switch warning and allowances, daily budget, voice, PIN, allowlist, tray, extension disconnection and private dashboard. Automated tests simulate the scheduler; executable smoke tests do not hibernate the runner.

## Local data and privacy

User settings, token, state, logs and history are stored locally under `%LOCALAPPDATA%\KidsScreenTime`. The portable extension and token are in its `portable` subfolder. In source mode, `bridge_config.json` and `extension/config.js` are generated beside the scripts.

The extension sends recognized YouTube video IDs to the local authenticated bridge, not general browsing history or titles. Completed sessions record times and switch counts, not video IDs. PINs and dashboard passphrases are salted and hashed. Never commit token files or share credentials in diagnostic logs.

Hibernation depends on Windows permissions and power settings. The task does not wake a sleeping PC, and the tool cannot prevent another browser/profile, a disabled extension or changes by a user sharing the same account.

To uninstall, cancel the timer, stop workers, remove the Chrome extension and PATH entry if added, and remove the executable or source files. Back up local data before deleting it; remove the dashboard's Tailscale Serve configuration if enabled.

Report issues with Windows/Chrome versions, the command used, and sanitized logs.
