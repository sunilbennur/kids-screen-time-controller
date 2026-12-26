param(
    [string]$Command = "30",
    [string]$Mode = ""
)

# Short commands; original spellings remain supported.
if ($Command -eq "s") { $Command = "status" }
if ($Command -eq "c") { $Command = "cancel" }

$ErrorActionPreference = "Stop"
$TaskName = "KidsScreenTime"
$StateDir = Join-Path $env:LOCALAPPDATA "KidsScreenTime"
$StatePath = Join-Path $StateDir "state.json"
$BaselinePath = Join-Path $StateDir "baseline.json"
New-Item -Path $StateDir -ItemType Directory -Force | Out-Null

function Read-State {
    if (Test-Path $StatePath) {
        Get-Content $StatePath -Raw | ConvertFrom-Json
    }
}
function Save-State($State) {
    $Temp = Join-Path $StateDir ("state-" + [guid]::NewGuid().ToString() + ".tmp")
    [System.IO.File]::WriteAllText($Temp, ($State | ConvertTo-Json -Compress))
    $Backup = Join-Path $StateDir ("state-" + [guid]::NewGuid().ToString() + ".bak")
    try {
        for ($Attempt = 0; $Attempt -lt 5; $Attempt++) {
            try {
                if ([System.IO.File]::Exists($StatePath)) {
                    # A real backup path avoids Windows PowerShell's null-path conversion.
                    [System.IO.File]::Replace($Temp, $StatePath, $Backup, $true)
                } else {
                    [System.IO.File]::Move($Temp, $StatePath)
                }
                return
            } catch {
                if ($Attempt -eq 4) { throw }
                Start-Sleep -Milliseconds 100
            }
        }
    } finally {
        Remove-Item $Backup, $Temp -Force -ErrorAction SilentlyContinue
    }
}
function Set-Timer([datetime]$RunAt) {
    $Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument '-NoProfile -WindowStyle Hidden -Command "rundll32.exe user32.dll,LockWorkStation; Start-Sleep -Milliseconds 500; shutdown.exe /h"'
    $Trigger = New-ScheduledTaskTrigger -Once -At $RunAt
    $Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $Principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Principal $Principal -Force | Out-Null
}
function Test-Bridge($Config) {
    try {
        $R = Invoke-RestMethod -Uri "http://127.0.0.1:47632/health" -Method Post -Headers @{"X-Kids-Token" = $Config.token} -TimeoutSec 2
        return ($R.ok -eq $true)
    } catch { return $false }
}
function Ensure-Bridge {
    $ConfigPath = Join-Path $PSScriptRoot "bridge_config.json"
    if (-not (Test-Path $ConfigPath)) { throw "Run setup.bat and load the Chrome extension first." }
    $Config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
    if (-not (Test-Bridge $Config)) {
        $Bridge = Join-Path $PSScriptRoot "bridge.py"
        Start-Process -FilePath $Config.python -ArgumentList ('"' + $Bridge + '"') -WindowStyle Hidden | Out-Null
        for ($i = 0; $i -lt 10; $i++) {
            Start-Sleep -Milliseconds 300
            if (Test-Bridge $Config) { return }
        }
        throw "Could not start the local video monitor. Check setup and port 47632."
    }
}

# Serialize scheduling, cancelling and video-change requests in this user session.
$Mutex = [System.Threading.Mutex]::new($false, "Local\KidsScreenTimeController")
$Acquired = $false
try {
    try { $Acquired = $Mutex.WaitOne(30000) }
    catch [System.Threading.AbandonedMutexException] { $Acquired = $true }
    if (-not $Acquired) { throw "Timer is busy. Try again." }
    $Existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    $State = Read-State

    if ($Command -eq "cancel") {
        if ($Existing) { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false }
        Remove-Item $StatePath, $BaselinePath -Force -ErrorAction SilentlyContinue
        Write-Host "Timer cancelled." -ForegroundColor Yellow
        exit 0
    }

    if ($Command -eq "status") {
        if ($Existing) {
            $Info = Get-ScheduledTaskInfo -TaskName $TaskName
            $Remaining = $Info.NextRunTime - (Get-Date)
            if ($Remaining.TotalSeconds -gt 0) {
                Write-Host "Timer ACTIVE" -ForegroundColor Green
                Write-Host "Hibernate at: $($Info.NextRunTime)"
                Write-Host ("Remaining: {0:0.00} minutes" -f $Remaining.TotalMinutes)
                if ($State.mode -eq "noswitch") {
                    $Baseline = $null
                    if (Test-Path $BaselinePath) {
                        $Baseline = Get-Content $BaselinePath -Raw | ConvertFrom-Json
                    }
                    # Also compare the live task with the recorded deadline in case a
                    # previous state-write failure left the old status behind.
                    $RecordedDeadline = [DateTimeOffset]::Parse($State.deadlineUtc).LocalDateTime
                    $WasShortened = ($RecordedDeadline - $Info.NextRunTime).TotalSeconds -gt 3
                    if ($State.violation -or $WasShortened) {
                        Write-Host "No-switch: WARNING - video changed" -ForegroundColor Red
                    }
                    elseif ($Baseline -and $Baseline.session -eq $State.session) {
                        Write-Host "No-switch: ARMED (video $($Baseline.video))" -ForegroundColor Green
                    } else { Write-Host "No-switch: WAITING for selected Chrome video" -ForegroundColor Yellow }
                } else { Write-Host "No-switch: OFF" }
                exit 0
            }
        }
        Write-Host "No active timer."
        exit 0
    }

    # Internal command used only by the authenticated local browser bridge.
    if ($Command -eq "violation") {
        if (-not $State -or $State.session -ne $Mode -or $State.mode -ne "noswitch" -or $State.violation -or -not $Existing) {
            exit 3
        }
        $Deadline = [DateTimeOffset]::Parse($State.deadlineUtc).LocalDateTime
        $LiveDeadline = (Get-ScheduledTaskInfo -TaskName $TaskName).NextRunTime
        if ($LiveDeadline -le (Get-Date)) { exit 3 }
        if ($LiveDeadline -lt $Deadline) { $Deadline = $LiveDeadline }
        if ($Deadline -le (Get-Date)) { exit 3 }
        $Earlier = (Get-Date).AddMinutes(1)
        if ($Earlier -lt $Deadline) {
            Set-Timer $Earlier
            $Deadline = $Earlier
        }
        # A confirmed deadline is emitted even if persisting the status fails.
        # The bridge can still display the warning when it receives this marker.
        Write-Output ("KIDS_VIOLATION_DEADLINE=" + $Deadline.ToUniversalTime().ToString("o"))
        $State.deadlineUtc = $Deadline.ToUniversalTime().ToString("o")
        $State.violation = $true
        Save-State $State
        exit 0
    }

    $Minutes = 0
    if (-not [int]::TryParse($Command, [ref]$Minutes) -or $Minutes -lt 1 -or $Minutes -gt 1440) {
        throw "Usage: kids [minutes [no] | c | s]"
    }
    $NoSwitch = $Mode -in @("no", "noswitch", "no-switch", "no switch")
    if ($Mode -and -not $NoSwitch) { throw "Unknown mode. Use: kids 20 no" }
    if ($NoSwitch) { Ensure-Bridge }

    $RunAt = (Get-Date).AddMinutes($Minutes)
    Set-Timer $RunAt
    $NewState = @{
        session = [guid]::NewGuid().ToString()
        mode = $(if ($NoSwitch) { "noswitch" } else { "normal" })
        deadlineUtc = $RunAt.ToUniversalTime().ToString("o")
        violation = $false
    }
    Save-State $NewState
    if ($Existing) { Write-Host "Previous timer replaced." }
    Write-Host "Screen time: $Minutes minutes" -ForegroundColor Green
    Write-Host "Hibernate at: $RunAt"
    if ($NoSwitch) {
        Write-Host "No-switch mode enabled. Keep the chosen YouTube video active."
        Write-Host "Check kids s until it says ARMED. A different video triggers a warning and hibernation within one minute."
    } else { Write-Host "No-switch mode OFF." }
    Write-Host "You may close CMD. Cancel: kids c"
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
} finally {
    if ($Acquired) { $Mutex.ReleaseMutex() }
    $Mutex.Dispose()
}
