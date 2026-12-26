# Kids Screen Time Controller

**Stable version: v1.2.2** | Windows 11 | Google Chrome | PowerShell | Python 3

A lightweight, local-first screen-time controller for Windows. Parents can start a timed session from Command Prompt or PowerShell, automatically lock and hibernate the computer when the time expires, and optionally monitor a selected YouTube video to discourage switching between videos.

The controller works alongside the Unhook browser extension. Unhook hides distracting YouTube recommendations; Kids No Switch detects a different video and shortens the active session. No subscription or cloud server is required.

> This is a convenience tool for supervised screen time, **not a tamper-proof parental-control or content-filtering system**. Use it on your own devices and with appropriate parental consent. Test it on your Windows computer before relying on it.

## Table of contents

- [Features](#features)
- [Quick start](#quick-start)
- [Requirements](#requirements)
- [Installation](#installation)
- [Command reference](#command-reference)
- [How No-Switch Mode works](#how-no-switch-mode-works)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Configuration and local data](#configuration-and-local-data)
- [Security and privacy](#security-and-privacy)
- [Testing and validation](#testing-and-validation)
- [Troubleshooting](#troubleshooting)
- [Upgrading and uninstalling](#upgrading-and-uninstalling)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Release history](#release-history)
- [Contributing](#contributing)

## Features

| Feature | Description |
| --- | --- |
| Timed screen time | Choose a duration from 1 to 1,440 minutes; default is 30 minutes. |
| Background scheduling | Windows Task Scheduler manages hibernation independently of the CMD window. |
| Replace timer | A new command replaces the existing named scheduled task and starts a fresh session. |
| Cancel and status | Check the deadline, remaining minutes and monitoring state; cancel at any time. |
| No-Switch Mode | Captures the first observed active YouTube video and detects a different video ID in the monitored Chrome profile. |
| Violation countdown | Shortens the deadline to the earlier of the existing deadline or one minute after detection. |
| Fullscreen warning | A red, non-modal countdown banner at the centre of the screen, with a Chrome-page fallback. |
| Lock and hibernate | Locks the Windows session, then hibernates the computer using Windows' built-in command. |
| Local-only monitoring | The Python bridge listens on loopback and uses a locally generated token. |
| No third-party Python dependencies | Uses the Python standard library; Tkinter provides the native warning. |

## Quick start

After setting up the files, PATH and extension, start a YouTube video, then run:

```cmd
kids 20 no
kids s
```

Wait until the status reports `No-switch: ARMED` and confirm the video ID is the intended video. The session will hibernate the computer after 20 minutes, or sooner if a different video is detected.

For a normal timer with no video monitoring:

```cmd
kids 30
```

To cancel:

```cmd
kids c
```

## Requirements

| Component | Requirement |
| --- | --- |
| Operating system | Windows 11 with hibernation supported and enabled. The initial working installation used Windows 11 Home; Assigned Access/Kiosk Mode is not required. Other Windows editions need independent testing. |
| Shell | Command Prompt and Windows PowerShell 5.1 available as `powershell.exe`. PowerShell users can explicitly execute `kids.bat`. |
| Python | Python 3.10 or newer recommended, available as `python`; standard-library Tkinter recommended for native warnings. |
| Browser | Google Chrome with support for Manifest V3 extensions and Developer mode. |
| Optional extension | [Unhook](https://chromewebstore.google.com/detail/unhook-remove-youtube-rec/khncfooichmfjbepaaaebmommgaepoid) to hide suggested videos, Shorts and related distractions. |
| Permissions | Permission to create and replace the current user's scheduled task, lock the workstation and hibernate. |
| Windows sign-in | A password/PIN and sign-in protection after resume. Do not share the parent's credentials with the child. |

Run these checks first:

```cmd
python --version
powercfg /a
```

The power-state output should list **Hibernate** as available. This controller uses hibernation rather than Modern Standby because it suspends audio and video playback while preserving the Windows session.

To check the native warning GUI, run `python -m tkinter` and close the test window. If Tkinter is unavailable, the Chrome warning is the fallback.

## Installation

### 1. Obtain the project

Download a ZIP of the repository or clone it using Git:

```powershell
git clone https://github.com/sunilbennur/kids-screen-time-controller.git C:\Scripts\kids-source
```

Use the **contents** of the source folder for the following steps, not an extra nested folder. The recommended installation path is `C:\Scripts`.

If an older Kids Screen Time Controller installation is present, run `kids c` and back up its files before replacing them.

### 2. Copy the required files

Create the destination if it does not exist:

```powershell
New-Item -ItemType Directory -Path 'C:\Scripts' -Force
```

If you downloaded the repository as a ZIP, extract it to a temporary folder, then copy the repository contents into `C:\Scripts` so that `kids.bat`, `kids.ps1`, and the `extension` folder are directly inside it. If you cloned into the example `kids-source` directory, copy the source files from that folder instead. Do not copy `.git` or generated files from another computer.

### 3. Generate local configuration

Run once:

```cmd
C:\Scripts\setup.bat
```

The setup creates:

- `C:\Scripts\bridge_config.json`: the local Python executable path and a randomly generated bridge token.
- `C:\Scripts\extension\config.js`: the matching token used by the Chrome extension.

These files are intentionally excluded from Git. Do not copy them into a shared repository.

### 4. Add the command to PATH

Open **Windows + R**, enter `sysdm.cpl`, choose **Advanced → Environment Variables**, edit your **user Path**, and add:

```text
C:\Scripts
```

Do not replace or delete any existing PATH entries. Close and reopen the terminal, then verify:

```cmd
where kids
```

Expected result includes `C:\Scripts\kids.bat`.

### 5. Install the Chrome extension

1. Open `chrome://extensions`.
2. Turn on **Developer mode**.
3. Click **Load unpacked**.
4. Select `C:\Scripts\extension` (the folder containing `manifest.json`).
5. Confirm **Kids No Switch** is enabled and displays **1.2.2**.
6. Refresh all open YouTube tabs.

The extension is unpacked locally, not published to the Chrome Web Store. Install it in each Chrome profile you plan to monitor. Keep Unhook enabled if you use it.

### 6. Configure sign-in protection

Open Windows **Settings → Accounts → Sign-in options** and configure Windows to require sign-in when waking, where available. Test the lock screen with **Windows + L**.

### 7. Test a short timer

Save important work, then run:

```cmd
kids 1
```

After approximately one minute, verify that Windows locks and hibernates. Press the power button to resume and confirm that the sign-in screen is password/PIN protected. Cancel a test with `kids c`.

## Command reference

All commands work through the batch entry point. The commands below are available in v1.2.2.

| Command | Action |
| --- | --- |
| `kids` | Start a normal 30-minute timer. |
| `kids 20` | Hibernate after 20 minutes, without monitoring videos. |
| `kids 30 no` | Start a 30-minute session with No-Switch Mode. |
| `kids 30 noswitch` | Long form of No-Switch Mode. |
| `kids s` | Display current timer status and remaining minutes. |
| `kids status` | Long form of status. |
| `kids c` | Cancel the scheduled task and clear monitoring state. |
| `kids cancel` | Long form of cancellation. |

A new duration command replaces the existing timer; it does not add time to it. For example, running `kids 15` schedules hibernation 15 minutes from now, even if the previous timer had 10 minutes remaining.

### PowerShell compatibility

PowerShell may resolve `kids` to the PowerShell script instead of the batch file. If it reports that the script is not digitally signed, use the explicit batch entry point:

```powershell
kids.bat 20 no
kids.bat s
kids.bat c
```

The batch file invokes a child Windows PowerShell process with a process-scoped execution-policy override; it does not change the computer-wide execution policy.

If you have reviewed and trust your copy of the script, and your effective execution policy is RemoteSigned, you can unblock only this file:

```powershell
Get-ExecutionPolicy -List
Unblock-File -LiteralPath 'C:\Scripts\kids.ps1'
```

Do not weaken a managed or organization-wide policy. If the script remains blocked, consult the device administrator.

### Example status

```text
Timer ACTIVE
Hibernate at: 12/26/2026 06:30:00 PM
Remaining: 18.62 minutes
No-switch: ARMED (video <selected-video-id>)
```

Status uses the scheduled task's next run time and expresses the remaining duration in minutes, with two decimal places. The warning banner displays seconds for clarity.

| Monitoring state | Meaning |
| --- | --- |
| OFF | Normal timer; video-change monitoring is inactive. |
| WAITING | No-Switch Mode started, but a valid active video has not yet been captured. |
| ARMED | The selected video ID is recorded for the current session. |
| WARNING | A different video has been detected and the hibernation deadline was shortened or is already less than a minute away. |

## How No-Switch Mode works

1. The parent opens the selected YouTube video.
2. The parent runs `kids 20 no`. A new scheduled task and a session identifier are created.
3. The extension reports the active YouTube video ID to the local bridge.
4. The first valid observed active video ID becomes the baseline. The parent confirms the correct ID with `kids s` before handing over the device.
5. Subsequent events are compared with that baseline. Changes to the video ID in the monitored profile can trigger a violation even if another tab was opened.
6. On the first detected violation, the task deadline becomes the earlier of the existing deadline and the current time plus 60 seconds.
7. The red warning is shown with a live countdown to that deadline. Repeated detections cannot extend the deadline.
8. When the task executes, Windows is locked and hibernated.

The extension does not intercept or block YouTube navigation. It detects a changed ID and applies the shorter screen-time deadline.

### Warning example

```text
-------------------------------------------
          KIDS SCREEN TIME WARNING

  Video changed. Computer will hibernate in

                 59 seconds
-------------------------------------------
```

The native warning is a centred, always-on-top red Tkinter window without an OK button. A matching in-page banner is used when the native overlay is not reporting ready. The warning is tied to the session and disappears when the deadline expires or the session is cancelled or replaced; the browser fallback is refreshed through extension events and heartbeat checks.

## Architecture

```mermaid
flowchart TD
    A["Parent: kids 20 no"] --> B["kids.bat / kids.ps1"]
    B --> C["Windows Task Scheduler"]
    B --> D["Local session state"]
    B --> E["Python bridge: 127.0.0.1:47632"]
    F["Chrome extension"] -->|"Active and changed video IDs"| E
    E --> D
    E --> G{"Different video ID?"}
    G -->|"No"| F
    G -->|"Yes"| B
    B -->|"Earlier deadline"| C
    E --> H["Centred warning.py overlay"]
    E --> I["Chrome fallback warning"]
    C --> J["Lock workstation and hibernate"]
```

### Component responsibilities

| Component | Responsibility |
| --- | --- |
| `kids.bat` | Command-line entry point for CMD and PowerShell; forwards arguments. |
| `kids.ps1` | Validates commands, manages the `KidsScreenTime` task, serializes changes with a named mutex, and writes session state. |
| `setup.bat` / `setup.py` | Generate installation-specific configuration and the shared bridge token. |
| `bridge.py` | Runs the local HTTP service, validates requests, establishes the video baseline, and triggers violation processing. |
| `warning.py` | Shows the native, centred red countdown overlay based on the actual deadline; closes for cancelled or replaced sessions. |
| `extension/manifest.json` | Manifest V3 extension metadata and targeted host permissions. |
| `extension/background.js` | Observes relevant tab URL/activation and window-focus events; communicates with the local bridge. |
| `extension/heartbeat.js` | Periodic YouTube-page heartbeat and browser warning fallback; stops obsolete timers after extension reloads. |

### Timer execution

A single named task, `KidsScreenTime`, is registered with a one-time trigger and the signed-in user's interactive logon context, using limited run level. Settings permit operation on battery.

At the scheduled time it runs the equivalent of:

```powershell
rundll32.exe user32.dll,LockWorkStation
Start-Sleep -Milliseconds 500
shutdown.exe /h
```

Task Scheduler maintains the deadline even after CMD is closed. The task is not configured to wake an already sleeping computer or reliably recover missed execution. Hibernation preserves the session, but applications are suspended while hibernated.

### Browser communication

The Python service listens only on `127.0.0.1:47632`.

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/health` | POST | Verify the bridge is running with the correct token. |
| `/observe` | POST | Report active and event video IDs; return monitoring state and violation countdown. |

Requests require the installation-specific `X-Kids-Token` header. The bridge validates video ID format, limits request length, and uses a local session identifier to prevent outdated violation requests from replacing a new session.

These endpoints are internal implementation details, not a general remote-control API.

## Project structure

```text
kids-screen-time-controller/
├── README.md
├── README.txt
├── .gitignore
├── kids.bat
├── kids.ps1
├── setup.bat
├── setup.py
├── bridge.py
├── warning.py
└── extension/
    ├── manifest.json
    ├── background.js
    └── heartbeat.js
```

Generated after local installation:

```text
C:\Scripts\bridge_config.json
C:\Scripts\extension\config.js
%LOCALAPPDATA%\KidsScreenTime\state.json
%LOCALAPPDATA%\KidsScreenTime\baseline.json
%LOCALAPPDATA%\KidsScreenTime\bridge.log
%LOCALAPPDATA%\KidsScreenTime\warning-<session>.json
```

## Configuration and local data

| Setting | Current value |
| --- | --- |
| Default duration | 30 minutes |
| Allowed duration | 1–1,440 whole minutes |
| Violation grace period | At most 60 seconds |
| Bridge host | 127.0.0.1 |
| Bridge port | 47632 |
| Scheduled task name | KidsScreenTime |
| Normal status display | Minutes, two decimal places |
| Chrome page heartbeat | Approximately two seconds when the browser permits |
| Warning position | Horizontally and vertically centred on the active monitor |

Session state, baseline and logs are stored under `%LOCALAPPDATA%\KidsScreenTime`. The state may contain YouTube video identifiers and timestamps. There is no durable daily-usage history or analytics dashboard in this version.

The timer is managed in local Windows time; stored deadlines are represented in UTC for the bridge.

## Security and privacy

- All bridge communication stays on the local device. It must **not** be exposed to the public internet, forwarded through a router, or bound to a Tailscale network without a separate, authenticated remote-control design.
- The token is generated per installation and is not a parent PIN. Anyone with sufficient local access may be able to read or modify the files.
- The extension uses targeted permissions for YouTube, youtu.be and the loopback service. It sends video identifiers, not full URLs, titles or general browser history.
- No images of children, usernames, personal setup screenshots, locally generated tokens, logs, or session files belong in the repository.
- The batch file and bridge use process-scoped execution-policy overrides. Review scripts before running them and never change organization-wide execution policies for this project.
- The current tool is designed for supervised use under the signed-in user's session, not for enforcing a security boundary against a determined user.
- Use a separate standard child account and platform-supported parental controls for more robust access restrictions. The current scheduled task and Chrome installation need to be configured and tested specifically for that account.

## Testing and validation

Use a short session with an adult present. Save work before every hibernation test.

| Test | Command or action | Expected result |
| --- | --- | --- |
| Normal timer | `kids 1` | Locks and hibernates after approximately one minute. |
| Replace timer | `kids 10`, then `kids 5` | A single task remains with the new five-minute deadline. |
| Status | `kids s` | Displays remaining minutes and expected deadline. |
| Cancel | `kids c` | No active timer; monitoring state is cleared. |
| Arm | Open a video; run `kids 5 no`; then `kids s` | Status changes from WAITING to ARMED. |
| Same video | Continue watching the baseline video | Original deadline remains unchanged. |
| Different video | Open another YouTube video | The deadline is shortened to at most one minute. |
| New tab | Open a different video in a monitored Chrome tab | Expected violation and shortened deadline. |
| Fullscreen | Switch a video while in fullscreen playback | Centred red countdown appears. |
| Warning cancellation | Run `kids c` during the warning | Scheduled task removed; warning closes. |
| Near-expiry violation | Switch when fewer than 60 seconds remain | Existing earlier deadline is not extended. |
| Resume | Press power button after hibernation | Sign-in required if Windows is configured. |
| Extension reload | Reload the extension, then refresh YouTube | New content script works; old heartbeat is stopped gracefully. |

### Developer checks

From the repository directory:

```powershell
python -m py_compile setup.py bridge.py warning.py
python -m json.tool extension/manifest.json
```

If Node.js is installed, also check the JavaScript syntax:

```powershell
node --check extension/background.js
node --check extension/heartbeat.js
```

These are static checks, not integration tests. The original v1.2.2 installation was reported working on Windows 11 Home; Windows-specific power, GUI and scheduling behaviour still requires testing on each target device.

## Troubleshooting

### `kids` is not recognized

Ensure `C:\Scripts` is on the user PATH. Open a fresh CMD window and run:

```cmd
where kids
C:\Scripts\kids.bat s
```

### PowerShell reports the script is not digitally signed

Use `kids.bat s`, or follow the trusted-file RemoteSigned guidance in [PowerShell compatibility](#powershell-compatibility).

### Chrome still displays extension version 1.0.0

Verify the actual installation's manifest:

```powershell
(Get-Content 'C:\Scripts\extension\manifest.json' -Raw | ConvertFrom-Json).version
```

It should return `1.2.2`. If not, copy the correct source files directly into `C:\Scripts`, preserving the generated configuration files. Reload the extension in `chrome://extensions` and refresh **all** YouTube tabs. If Chrome is loading an old folder, remove the old extension and load `C:\Scripts\extension` again.

### "Extension context invalidated"

This commonly occurs when an extension is reloaded while its previous content scripts are still running in open tabs. Refresh all YouTube tabs, then clear old errors on the extension details page. v1.2.2 adds defensive cleanup for invalidated extension contexts.

### No-Switch Mode reports WAITING

- Confirm a YouTube video is active in the monitored Chrome profile.
- Confirm the extension is enabled and `setup.bat` created both generated configuration files.
- Refresh the YouTube tab, wait a few seconds, then check `kids s`.
- Do not hand over the device until the intended video is ARMED.

### Could not start the local video monitor

Check Python and the generated configuration:

```powershell
python --version
Test-Path 'C:\Scripts\bridge_config.json'
Test-Path 'C:\Scripts\extension\config.js'
Get-NetTCPConnection -LocalPort 47632 -ErrorAction SilentlyContinue
```

If Python moved or the generated files are missing, rerun `setup.bat`, reload the extension and restart Windows if an old bridge instance is still running. If the port is already occupied by an unrelated process, do not terminate it blindly.

### Timer is shortened but there is no warning

Check the live task status and the local diagnostic log:

```powershell
kids.bat s
Get-ScheduledTaskInfo -TaskName KidsScreenTime
Get-Content "$env:LOCALAPPDATA\KidsScreenTime\bridge.log" -Tail 30
```

Check Tkinter with `python -m tkinter`. If the native window cannot start, the extension's matching in-browser warning is the fallback. Verify that the latest extension is enabled and the active YouTube tab has been refreshed.

### Scheduled Task registration returns Access Denied

Confirm you are using the intended Windows account and that it has permission to manage its scheduled tasks. If appropriate on your personal device, retry in an elevated CMD under the same account. Do not bypass organizational policy.

### Computer does not hibernate

Verify that hibernation is available with `powercfg /a` and that the task has a future next run time. Save work before testing `shutdown /h` manually. If hibernation is not available or the computer is asleep/logged off at the deadline, the scheduled task may not execute as expected.

### Password not required after resuming

Check Windows sign-in settings and ensure the account has a password/PIN. Test **Windows + L** and a short hibernation session. The script cannot substitute for the operating system's authentication settings.

## Upgrading and uninstalling

### Upgrade

1. Run `kids c` and back up your current working version.
2. Copy new source files into `C:\Scripts`.
3. Preserve `bridge_config.json` and `extension\config.js` unless you intend to regenerate configuration.
4. Restart Windows after changes to the running Python bridge; extension-only changes need only an extension reload and refreshed YouTube tabs.
5. Open `chrome://extensions`, reload Kids No Switch, and refresh all YouTube tabs.
6. Confirm the manifest version and repeat the short test checklist.

### Uninstall

1. Run `kids c` to remove the scheduled task and disable monitoring.
2. Remove Kids No Switch in `chrome://extensions`.
3. Sign out or restart to stop the local bridge.
4. Remove the project-specific installed files and generated configuration from `C:\Scripts`. Do not delete unrelated scripts.
5. Optionally remove the project data directory, `%LOCALAPPDATA%\KidsScreenTime`, after deciding whether to retain diagnostic logs.
6. Remove `C:\Scripts` from PATH only if no other scripts need that directory.

## Limitations

- Not a replacement for a child account, operating-system parental controls, content filtering or supervision.
- Only monitors Chrome profiles with the extension enabled. Other browsers, incognito profiles, disabled extensions, suspended tabs, or uncommon video URL formats can bypass or delay detection.
- A user with access to the parent Windows account may stop the bridge, disable the extension, edit state or cancel the task. Parent-PIN protection is not implemented.
- The baseline is the first active valid video detected after starting the timer, so the parent must verify ARMED status before handing over the device.
- Chrome alarms and heartbeats are subject to browser throttling; switching detection is not guaranteed to be instantaneous.
- The scheduled task requires an appropriate interactive Windows session and hibernation support. Missed triggers are not guaranteed to run later.
- The native warning is designed to display on the active monitor; fullscreen, multi-monitor and DPI behaviour should be verified on each computer.
- No daily aggregate screen-time limit, web dashboard, voice alert, PIN-protected cancellation, remote-control service or regular-expiry warning is implemented in v1.2.2.

## Roadmap

These are proposed features, not current functionality.

| Planned version | Proposed enhancements |
| --- | --- |
| v1.3 | Regular-session expiry reminders, voice alerts in English/Kannada, extend/reduce the active timer. |
| v1.4 | Configurable video-switch limits, daily session history and optional aggregate daily limits. |
| v2.0 | Authenticated mobile dashboard, secure remote control over an authorized private Tailscale network, and improved monitoring health checks. |
| v2.1 | Administrative safeguards, parent authentication, and stronger integration with a standard child account. |

## Release history

| Version | Change |
| --- | --- |
| v1.0.0 | Initial background timer, local Chrome video-change monitoring and command aliases. |
| v1.1.0 | Reliable violation-state handling and Windows/browser warning fallback; status in minutes. |
| v1.2.0 | Replaced the modal Windows warning with a live, non-modal countdown. |
| v1.2.1 | Centred the warning horizontally and vertically. |
| v1.2.2 | Fixed invalidated extension-context handling after reloading; stable working baseline. |

## Contributing

Keep the stable version backed up before making changes. Use a feature branch for enhancements, review changes to task scheduling and security-sensitive code, and repeat the testing checklist on a personal Windows test device before merging.

When reporting a problem, include the Windows version, Python version, extension version, command used, observed behaviour and sanitized logs. Do not include the local bridge token, personal information, or browsing history.

No open-source license has been selected in this repository. Distribution and licensing can be decided by the project owner.
