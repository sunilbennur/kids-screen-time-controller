# Kids Screen Time Controller

**v2.1.1 portable preview (revision 2)** · Windows 11 · Chrome · Python 3.10+ · PowerShell

A local-first screen-time helper for parents. Select a YouTube video, start a timer, and optionally limit video switching. The computer locks and hibernates when the timer expires. The Unhook extension complements this tool by hiding distracting recommendations.

> **Preview, not a production release.** The previous v2 preview has been merged into [main](https://github.com/sunilbennur/kids-screen-time-controller/tree/main). Complete the Windows acceptance checklist before relying on it. This is a supervised-use convenience tool, not a tamper-proof parental-control system.

## What's new

| Feature | Behaviour |
|---|---|
| Advance warnings | Center-screen reminders as the timer reaches five minutes, one minute and ten seconds. Final countdown remains visible until the deadline. |
| Voice reminders | Optional English or Kannada speech through installed Windows System.Speech voices. Kannada falls back to English if no accessible Kannada voice is installed. |
| Video switch allowance | Permit zero, one, two or more observed changes before the one-minute hibernation penalty. |
| Daily budget | Limit total elapsed timer minutes per local calendar day. Off by default. |
| Usage history | Seven-day totals and the latest 15 completed sessions, without video titles or browsing history. |
| Parent PIN | Optional 6–12 digit PIN prompts for local timer/settings changes. Off by default. |
| Website allowlist | Optional Chrome top-level HTTP(S) navigation restriction while a timer is active. |
| Extension health | Status shows heartbeat connection; a missing heartbeat generates a warning during monitored sessions. |
| Tray utility | Optional Windows system tray menu for timer control. |
| Mobile dashboard | Optional password-protected loopback dashboard; private phone access via Tailscale Serve. |

The original commands still work. Starting a timer replaces the previous timer. No additional script must be run by hand during ordinary use.

## Portable Windows executable (v2.1 preview)

The new portable mode uses one Windows x64 executable, `kids.exe`. It bundles Python, Tkinter, tray dependencies, the scheduler helper and static Chrome extension files. It does **not** require Python, a Python package installation, an application installer or a PATH change on the target PC. Windows PowerShell, Task Scheduler and working Hibernate remain required.

### Download and start

After the Windows portable build workflow passes, download the **kids-portable-windows-x64** artifact on the [Actions page](https://github.com/sunilbennur/kids-screen-time-controller/actions/workflows/portable-build.yml). The artifact ZIP contains `kids.exe` and `kids.exe.sha256`. Extract both to any normal user-writable folder and verify the checksum if desired:

```powershell
Get-FileHash .\kids.exe -Algorithm SHA256
Get-Content .\kids.exe.sha256
```

The hashes should match. The executable is not code-signed; Windows may display a reputation prompt. Use only your own trusted repository build, review the source/checksum, and do not disable Windows security settings.

Double-click `kids.exe` as your normal Windows user. On the first run it generates a local random token and extracts the Chrome extension to:

```text
%LOCALAPPDATA%\KidsScreenTime\portable\extension
```

Open `chrome://extensions`, enable Developer mode, select **Load unpacked** and choose that folder. Keep Unhook enabled and refresh existing YouTube tabs. Type `setup` in the console or run `kids.exe setup` to show the exact path again. Chrome still requires manual extension installation; it cannot be silently installed by the executable.

At the prompt, type commands with or without the `kids` prefix:

```text
kids> 30 no
kids> s
kids> +10
kids> cancel
kids> help
kids> exit
```

No system shell is executed by the interactive prompt. `exit` closes the console only; the background process and scheduled hibernation task remain active until the usual cancellation/expiry rules.

Use the same commands from CMD or PowerShell:

```cmd
kids.exe 30 no
kids.exe status
kids.exe +10
kids.exe cancel
kids.exe help
kids.exe setup
```

When not in the executable's directory, use the full path or optionally add its folder to your user PATH. If an older kids.bat is on PATH, explicitly use `kids.exe` to avoid ambiguity. Bare `kids.exe` opens the console; `kids.exe start` schedules the default 30-minute session. Bare `kids` in the existing script-based installation still schedules 30 minutes. All other documented aliases are unchanged. For PowerShell in the executable's directory, use `.\kids.exe` if it is not on PATH.

### Moving from the script installation

1. Run `kids c` in the old installation. If its dashboard is running, run `kids dashboard stop`, exit the old tray, and run `kids bridge stop`. For v1.2.2, cancel the timer and restart Windows instead.
2. Disable the old Kids No Switch Chrome extension (the portable build uses its own stable extension folder and token). Do not load both copies at once.
3. Double-click the new executable, run `setup` if needed, and load the portable extension folder above. Confirm `s` (status), then perform the Windows checklist below.
4. The portable build preserves the existing current-user schema-2 controller state, including daily history, PIN and settings. It uses a separate per-user bridge token, and shares the same scheduled task and ports. **Do not run script mode and portable mode concurrently.** To roll back, cancel and stop portable monitoring/dashboard/tray, disable the portable extension, then reload the old extension and use the original scripts.

Portable means no installer or Python dependency; it does save user-specific state locally. The executable can be moved after all portable workers have exited, but do not move/delete it while they are running. It is not a self-contained USB profile; each Windows account has its own token/state. The ordinary task uses Windows scheduler independently even if the launcher closes.

### Build on your Windows PC (developer option)

From the repository root using a Windows PowerShell terminal:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build-portable.ps1
```

The developer machine needs Python 3.12 x64 and Internet access to install the explicitly pinned packaging dependencies. This process runs tests, builds a one-file executable, runs the executable smoke tests with a temporary isolated LOCALAPPDATA directory, and writes `dist\kids.exe` plus `dist\kids.exe.sha256`. No hibernation is scheduled by the smoke tests. Building on Linux does not produce a Windows executable.

The GitHub workflow `.github/workflows/portable-build.yml` builds on a Windows runner for PRs and relevant pushes; it uploads the two files as a workflow artifact. An explicit push of a release tag matching `v2.1.*` creates a **draft** release with the tested binary and checksum. Publish the draft only after real Windows hibernation, fullscreen warning, browser extension, dashboard, tray and voice acceptance testing. The initial executable is x64 and unsigned; native ARM64/32-bit Windows builds and automatic updates are not included.

The existing source installation remains available below.

## Requirements

- Windows 11 (including Home) with Hibernate enabled and supported; `powercfg /a` should list Hibernate.
- Python 3.10+ with Tkinter; check `python --version` and `python -m tkinter`.
- Google Chrome with Developer mode for loading an unpacked extension. The extension is not distributed through the Chrome Web Store.
- Windows PowerShell and permission to register the interactive user's scheduled task.
- Optional: Unhook, Tailscale on the parent phone and PC, and Python tray packages.

## Upgrade from v1.2.2

1. With your existing installation, run `kids c`. Confirm the timer is inactive.
2. Back up the entire existing `C:\Scripts` project folder, including its configuration and extension folder.
3. Download the [repository](https://github.com/sunilbennur/kids-screen-time-controller/tree/main) using **Code → Download ZIP**, or clone into a separate staging directory:

   ```cmd
   git clone https://github.com/sunilbennur/kids-screen-time-controller.git
   ```

4. Copy its project files into your existing `C:\Scripts` folder (retain the original folder path for the Chrome extension). Keep `bridge_config.json`; never commit or share it.
5. From CMD, run `C:\Scripts\setup.bat`. This preserves the existing token, updates the Python executable path and writes `extension\config.js`.
6. **Restart Windows** to stop the old v1.2.2 background bridge. Do not start the new timer until after restarting.
7. Open `chrome://extensions`, reload Kids No Switch, accept the new declarative network request permission if prompted, and check that version **2.0.0** appears. Refresh all already-open YouTube tabs. Keep Unhook enabled.
8. Run `kids help` and `kids s`. Perform the adult-only test below before using the preview with children.

The new version stores its own schema-2 state in `%LOCALAPPDATA%\KidsScreenTime\controller.json`. Old v1 timers/history are not migrated; cancel the old timer first. No new package dependencies are needed for normal use.

### Updating an existing v2 installation

If you are already using v2 and only installing this command-alias update, back up and replace `C:\Scripts\controller.py` with the updated file. The bridge, scheduler and Chrome extension are unchanged, so setup, restart and extension reload are not required for this update. Run `kids help` to confirm the new aliases.

## First-time installation

Extract the repository into `C:\Scripts` with the extension and tests directories intact. Open CMD:

```cmd
C:\Scripts\setup.bat
powercfg /a
```

If Hibernate is supported but disabled, use an elevated CMD to run `powercfg /hibernate on`. Configure Windows sign-in options to require a password or PIN when the PC wakes. Test this explicitly; the controller does not change Windows password settings.

Add `C:\Scripts` to your **user Path**: Start → Edit environment variables for your account → Path → Edit → New → enter `C:\Scripts` → OK. Open a new CMD.

In `chrome://extensions`, turn on Developer mode, choose Load unpacked, and select `C:\Scripts\extension`. Reload YouTube. For PowerShell, `kids.bat` is the recommended explicit command if your policy blocks unsigned `kids.ps1`. Do not weaken machine-wide PowerShell execution policy; the batch file runs a process-scoped invocation.

## Daily usage

Start the selected YouTube video, then:

```cmd
kids 20 no
kids s
```

Wait until the video monitor says **ARMED** and confirms the intended video ID. A first active YouTube video is captured as baseline, not a video selected earlier in another tab. You can close CMD afterward.

If the child switches to another observed YouTube video, a centered red countdown appears (typically 60 seconds). The deadline becomes the earlier of the initial deadline and one minute after detection. If a video change occurs with 15 seconds remaining, the timer stays at 15 seconds. The Windows task remains independently scheduled.

## Commands

Every shortcut and its full command are interchangeable. Existing syntax continues to work. Command keywords and subcommands are case-insensitive.

### Timer management

| Shortcut | Full command | Description |
|---|---|---|
| `kids` | `kids start` | Normal 30-minute session |
| `kids 20` | `kids start 20` | Start or replace a normal 20-minute timer |
| `kids 20 no` | `kids start 20 noswitch` | No video switches |
| `kids 30 2` | `kids start 30 2` | Allow two observed video changes in 30 minutes |
| `kids s` | `kids status` | Remaining time, deadline, monitoring and daily usage |
| `kids c` | `kids cancel` | Cancel the active timer |
| `kids +10` or `kids e 10` | `kids extend 10` | Add ten minutes (subject to daily limit) |
| `kids -5` or `kids r 5` | `kids reduce 5` | Subtract five minutes |
| `kids h` | `kids hibernate` | Schedule lock and hibernate in roughly five seconds |

For no switching, `kids 20 no`, `kids 20 noswitch`, `kids 20 no-switch`, `kids 20 --no-switch`, `kids 20 no switch` and `kids 20 0` are all equivalent. The same modes are accepted after `kids start 20`.

### Settings and usage

| Shortcut | Full command | Description |
|---|---|---|
| `kids lg` | `kids log` or `kids history` | Print the last seven daily totals and recent sessions |
| `kids l 60` | `kids limit 60` | Set daily budget to 60 elapsed session minutes |
| `kids l off` | `kids limit off` | Disable daily budget |
| `kids v en` | `kids voice en` | Enable English spoken reminders |
| `kids v kn` | `kids voice kn` | Prefer Kannada spoken reminders |
| `kids v off` | `kids voice off` | Disable speech |
| `kids w on` | `kids warnings on` | Enable ordinary advance warnings |
| `kids w off` | `kids warnings off` | Disable ordinary advance warnings (not violation warnings) |
| `kids p s` | `kids pin set` | Set parent PIN with secure prompt |
| `kids p off` | `kids pin off` | Disable parent PIN after authorization |
| `kids a ls` | `kids allow list` | Show allowed domains |
| `kids a add example.com` | `kids allow add example.com` | Approve domain and its subdomains |
| `kids a rm example.com` | `kids allow remove example.com` | Remove an approved domain |
| `kids a on` | `kids allow on` | Enable active-session website rules |
| `kids a off` | `kids allow off` | Disable website rules |

### Dashboard, tray and help

| Shortcut | Full command | Description |
|---|---|---|
| `kids d pw` | `kids dashboard password` | Set separate dashboard passphrase |
| `kids d` | `kids dashboard start` or `kids dashboard` | Start private dashboard |
| `kids d x` | `kids dashboard stop` | Stop dashboard |
| `kids t` | `kids tray` | Launch optional tray utility |
| `kids b start` | `kids bridge start` | Start background monitoring without a timer |
| `kids b s` | `kids bridge status` | Check authenticated bridge health |
| `kids diag` | `kids doctor` | Diagnose configuration and bridge startup without changing timer |
| `kids b x` | `kids bridge stop` | Stop background monitoring (task remains scheduled) |
| `kids ?` | `kids help` | Command reference |

You can mix short and long keywords, such as `kids a remove example.com` or `kids allow rm example.com`. The full name `allowlist` also works in place of `allow`. Help also accepts `kids -h`, `kids --help`, or `kids /?`; bare `kids h` means hibernate, not help.

Timer duration: 1–1440 minutes; allowed changes: 0–100. A reduction that would reach zero uses a short grace period for Task Scheduler. A video-switch penalty cannot be extended; cancel or start a fresh session as parent. Commands in PowerShell can use `kids.bat` in place of `kids`.

### Daily limit and history

```cmd
kids limit 60
kids 20 no
kids log
```

If 50 minutes have already elapsed on timers today, a requested 20-minute session is clamped to the remaining 10 minutes. A start is rejected when insufficient budget remains. Changing the limit can shorten an active session; with a limit enabled, sessions cannot exceed local midnight. Use `kids limit off` to disable the cap. A cancelled or replaced session counts only its elapsed time.

This is **wall-clock scheduled session usage**, not actual YouTube playback or Windows activity. Pausing video, leaving the computer idle, closing Chrome or sleeping during an active interval does not stop the accounting clock. The history retains approximately 365 days when sessions are finalized, with no video IDs in completed session records. An expired timer is finalized into history when a timer is replaced/cancelled; the daily total includes the elapsed current record.

### Video changes and warnings

The extension recognizes standard YouTube watch, Shorts, live, embed and youtu.be video ID URLs. Viewed/observed changes are counted, not raw clicks. Repeated reports of the same video are deduplicated. Returning to an earlier video can count again; new background video navigation may count. The monitor is not intended to permit arbitrary browsing while strictly distinguishing every playback transition.

A Tkinter overlay appears centered on the primary monitor, with red countdown on violation and a YouTube page fallback when the native overlay cannot report readiness. Ordinary reminders are brief at the five- and one-minute thresholds and continuous during the last ten seconds. A short session may start inside a threshold. A switch violation continues its countdown regardless of the normal warning setting. Voice is optional, and uses only accessible installed Windows desktop speech voices (SAPI/System.Speech); some modern Windows voices are not exposed through this API. Check spoken language on your PC.

### PIN and approved websites

```cmd
kids pin set
kids allow add khanacademy.org
kids allow list
kids allow on
```

Default approved domains are youtube.com and youtu.be. When enabled and the timer is active, the extension installs Chrome session-scoped Declarative Net Request rules to block other HTTP(S) top-level navigations and allow approved domains and subdomains. It does not filter individual videos, page content, existing open page content, embedded subresources, local files, browser settings, other Chrome profiles or other browsers. Unhook remains useful. Rules are cleared when the extension observes cancellation/expiration or the local bridge becomes unavailable. Rules may remain briefly until Chrome wakes its worker; this is deliberately fail-open on loss of the bridge.

The local PIN is salted and hashed using PBKDF2-HMAC-SHA256, not stored as plaintext. It protects commands and tray mutations, not underlying OS files, task scheduler, or the local bridge from a user sharing the parent account. Keep a separate restricted Windows account for a stronger boundary. The dashboard uses its own passphrase, independently of the optional local PIN.

### Tray utility (optional)

From the installation directory:

```cmd
cd /d C:\Scripts
python -m pip install -r requirements-tray.txt
kids tray
```

The tray menu shows remaining minutes and offers a 30-minute timer, 30-minute no-switch timer, +/- time, cancel, hibernate and exit. The parent PIN is requested for changes when enabled. Exit tray does not stop the timer. This is optional; the base controller has no external Python package dependencies. The tray does not auto-start at Windows login.

### Private phone dashboard (optional)

1. Run `kids dashboard password`. Choose a unique 12–128 character passphrase when prompted.
2. Run `kids dashboard`. On the PC open `http://127.0.0.1:47633` and sign in with username `parent` and the separate passphrase.
3. To use a phone, connect both devices to your own Tailscale tailnet. On the PC run:

   ```cmd
   tailscale serve --bg http://127.0.0.1:47633
   tailscale serve status
   ```

4. Open the HTTPS URL shown by Tailscale on the phone. You may need to enable HTTPS certificates in your tailnet. Limit tailnet access to trusted parent devices/users. **Do not use Tailscale Funnel, port forwarding, public tunnels or plain HTTP on a network.**
5. The dashboard supports status, start/replace, switch allowances, +10/−5 minutes, cancel, hibernate, daily usage and recent sessions. Refresh to update the status; it is not a continuously updating screen.
6. When finished:

   ```cmd
   kids dashboard stop
   tailscale serve reset
   ```

   If the PC already hosts other Tailscale Serve endpoints, remove only this endpoint using the appropriate Serve CLI options; `reset` clears its entire Serve configuration.

The dashboard is opt-in, listens on 127.0.0.1 only, uses HTTP Basic authentication, a generated CSRF form token and POST-only mutations. Use HTTPS via Tailscale Serve for remote access. Passwords are salted-hashed; no arbitrary commands or file browsing are supported. The local bridge itself must never be exposed over Tailscale or the internet. Remote operation is available only while the PC is awake/logged in and the dashboard process is running. Hibernation makes the dashboard unreachable until the PC resumes; it cannot wake the PC remotely. Re-run the dashboard after Windows restarts. See [Tailscale Serve docs](https://tailscale.com/kb/1312/serve) for platform-specific setup.

## Architecture

```mermaid
flowchart TD
    A[CMD or PowerShell] --> B[Shared Python controller]
    T[Optional tray] --> B
    D[Optional dashboard: 47633] --> B
    C[Chrome extension] -->|Authenticated loopback: 47632| M[Bridge and monitor]
    M --> B
    B --> S[Local state and history]
    B --> W[Windows Task Scheduler]
    M --> N[Centered warning and optional voice]
    W --> H[Lock and hibernate]
    P[Parent phone] -->|Private HTTPS via Tailscale Serve| D
```

| File | Purpose |
|---|---|
| kids.bat / kids.ps1 | Source command entry points |
| portable.py | Single-executable console and worker dispatcher |
| build-portable.ps1 / requirements-build.txt | Windows packaging and smoke tests |
| .github/workflows/portable-build.yml | Windows build, artifact and optional draft release |
| controller.py / core.py | CLI, validation, shared state, timer/budget rules |
| scheduler.ps1 | Register/replace/query/cancel the named interactive Windows task |
| bridge.py | Token-protected loopback endpoint and warning monitor |
| warning.py | Native Tkinter warning and optional speech |
| dashboard.py | Private authenticated web control interface |
| tray.py / requirements-tray.txt | Optional tray utility |
| setup.bat / setup.py | Local token and Python setup |
| extension/ | Chrome Manifest V3 service worker and heartbeat/fallback |
| tests/ | Automated controller and HTTP security tests |

The task is named `KidsScreenTime`. It is registered with a one-time trigger for the interactive account and invokes LockWorkStation followed by `shutdown.exe /h`. After successful scheduling, CLI may close without interrupting the Windows task. The bridge has a secondary monitoring role.

## Local data and privacy

| Path | Contents |
|---|---|
| C:\Scripts\bridge_config.json | Local token and Python path (ignored by Git) |
| C:\Scripts\extension\config.js | Token for source-mode local browser requests (ignored by Git) |
| %LOCALAPPDATA%\KidsScreenTime\portable\ | Portable token and extracted extension; not bundled or committed |
| %LOCALAPPDATA%\KidsScreenTime\controller.json | Settings, salted secret hashes, session timestamps, recent video baseline/change IDs while active, usage history |
| %LOCALAPPDATA%\KidsScreenTime\controller.lock | Cross-process synchronization |
| %LOCALAPPDATA%\KidsScreenTime\bridge.log | Local diagnostic messages |
| %LOCALAPPDATA%\KidsScreenTime\warning-ready.json | Short-lived native-warning readiness marker |

Chrome reports only recognized YouTube video IDs to the authenticated loopback bridge rather than general browser history or titles. Completed session records retain counts and times, not IDs. State is local to the current user, not a cloud service. The dashboard returns summaries rather than stored hashes or video IDs. Back up or remove state only when the timer is cancelled and background processes have stopped. Never share token, hashes or personal logs.

## Validation

Automated tests (fake scheduler, NOT real hibernation):

```cmd
python -m unittest discover -s tests -v
python -m py_compile core.py controller.py bridge.py warning.py dashboard.py tray.py setup.py
```

Optional Node syntax checks:

```cmd
node --check extension\background.js
node --check extension\heartbeat.js
```

**Manual Windows checklist — test with an adult and save open work first:**

- [ ] Confirm `kids 3`, `kids s` and `kids c` work and scheduled task exists.
- [ ] Start chosen video, run `kids 3 no`, verify ARMED and selected ID, change video in fullscreen. Check centered red warning, live countdown, deadline and actual hibernation.
- [ ] Resume and verify Windows asks for password/PIN.
- [ ] Check `kids 6` advances through reminder thresholds and `kids voice en`/ `kn` speak correctly.
- [ ] Check `kids 5 2` counts two changes and triggers on the third.
- [ ] Check timer replacement, +10/−5, cancellation, daily limit/history.
- [ ] Test correct and incorrect parent PIN; test allowlist on/off in Chrome and confirm unblocked after cancellation.
- [ ] Disable extension during a monitored timer, check disconnect warning/status after about 50 seconds; re-enable/reload and verify recovery.
- [ ] Install optional tray support and check menu and PIN.
- [ ] Authenticate dashboard on localhost and then via private Tailscale HTTPS; test controls and incorrect passphrase.
- [ ] For portable mode, test on Windows without Python installed. Double-click the executable, load the extracted extension, verify short/full commands in the console and CMD, close the console while a timer is active, then open it again and confirm status. Test actual full-screen warning/hibernation, voice, tray and dashboard. Cancel and stop all workers before moving the executable.

Development verification covers Python logic, authenticated HTTP routes and JS syntax checks. Actual Windows task scheduling, speech voices, Chrome DNR enforcement, fullscreen/monitor placement, tray and Tailscale must be validated on the target PC.

## Troubleshooting

### Portable bridge fails to start

If a timer reports a bridge startup error, the controller deliberately does not create a new timer until its authenticated monitor is ready. The Chrome extension itself is not required to start a normal bridge. In the portable console run:

```text
kids> diag
kids> b start
kids> b s
```

`READY` means the authenticated monitor is connected. `OFFLINE` means it is not running. `CONFLICT` means another service, an older bridge, or a bridge with a different token is replying on port 47632. Do not kill an unknown process. If you still have the old v2 script installation, exit its tray, stop its optional dashboard, and use its own `C:\Scripts\kids.bat bridge stop` in CMD (it has the matching token). If you are migrating from v1.2.2 or cannot identify the old process, save your work and restart Windows. Keep only one copy of the extension enabled. For a portable patch upgrade, cancel any old timer, stop its bridge/dashboard/tray, close the console, then replace kids.exe; the portable token and extracted extension folder stay the same.

In a separate CMD window (not the kids> prompt), inspect the listener and logs:

```cmd
netstat -ano | findstr ":47632"
type "%LOCALAPPDATA%\KidsScreenTime\bridge.log"
type "%LOCALAPPDATA%\KidsScreenTime\worker-bridge.log"
```

To identify a listening PID, use `tasklist /FI "PID eq 1234"` with the actual PID from netstat; do not terminate unfamiliar processes. A worker exit code, access-denied error, or a port binding error helps narrow the cause. Multiple LISTENING PIDs for 127.0.0.1:47632 indicate competing bridge instances from older builds. Save work and restart Windows to clear them before running the patched executable; TIME_WAIT entries with PID 0 are normal and do not need to be killed. The v2.1.1 fix uses Windows exclusive socket binding, an instance-lifetime lock, and a launch lock to prevent competing listeners. The portable app waits up to 45 seconds for the worker and captures bootloader/import output in worker-bridge.log. A listener that has opened its socket but not yet returned authenticated HTTP health is reported as UNREADY, not an immediate conflict. While the newly launched worker is alive, startup retries within the 45-second window; if a pre-existing listener is unready, the controller briefly waits without launching another worker. On Windows an exclusive socket may temporarily remain unavailable after a stop; ordinarily use kids cancel instead of stopping the bridge, and if a restart reports an address-in-use error wait and retry or restart Windows. If a Windows security product blocks execution, review the security notification and verify the trusted artifact rather than disabling protections. Extract the ZIP before double-clicking kids.exe. The diagnostic log paths are shown by `kids doctor`; redact personal paths and never share bridge_config.json or extension/config.js tokens.


- **PowerShell policy error:** use `kids.bat s` from PowerShell or `kids s` from CMD. Review local scripts before running.
- **Bridge failed to start:** run setup again if token/config is missing. Restart Windows after upgrading from v1.2.2. Check the log with `Get-Content "$env:LOCALAPPDATA\KidsScreenTime\bridge.log" -Tail 30` in PowerShell. Don't terminate unknown processes if a port is occupied.
- **Extension waiting/disconnected:** reload the extension, refresh all YouTube tabs, use the monitored profile, and verify version 2.0.0.
- **No hibernate:** check `powercfg /a`; inspect the `KidsScreenTime` task and verify Windows permissions and power settings. The task is not configured to wake a sleeping PC for a missed trigger.
- **No voice:** check Windows installed desktop speech voices, volume, audio routing, and Tkinter. Kannada falls back to English if a Kannada SAPI voice is missing.
- **No tray icon:** install optional packages using the same Python executable referenced by setup and check the hidden icons area. Inspect the diagnostic log.
- **Daily limit prevents timer:** inspect `kids log`; usage measures elapsed timer time. `kids limit off` is a parent override.
- **Dashboard offline:** ensure PC awake, `kids dashboard` started, passphrase set and Tailscale Serve URL correct. Do not expose the bridge.

## Rollback and uninstall

Cancel timer, stop dashboard and bridge, exit tray, and remove/reload the extension. Restore your backed-up v1.2.2 files in the original directory, then restart Windows. The v2 state can be retained for a future preview or removed after backing it up. If uninstalling entirely, remove Chrome extension and user Path entry; check the scheduled task was cancelled. Remove dashboard-specific Tailscale Serve configuration if enabled.

## Known limits

This tool is for supervised parental use, **not a tamper-proof OS-wide security boundary**. A user sharing the same Windows account can change files, stop processes, bypass the local PIN, disable the extension or scheduled task, use another browser/profile, and change the system clock. Disconnected browser monitoring alerts the parent locally but intentionally does not impose a separate forced hibernation penalty. Power loss, sleep, shutdown, task permission changes and missed triggers can affect enforcement. No cloud service or system-wide website filter is installed.

## Contributing

Open a GitHub issue describing Windows/Python/Chrome versions, the command used, and the observed behavior. Include sanitized logs, never secrets. Before releasing v2, complete the manual Windows checklist and keep the existing CodeQL workflow unchanged.
