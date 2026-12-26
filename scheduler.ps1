param(
    [Parameter(Mandatory=$true)][ValidateSet('Set','Cancel','Status')][string]$Action,
    [string]$DeadlineUtc
)
$ErrorActionPreference = 'Stop'
$TaskName = 'KidsScreenTime'
try {
    if ($Action -eq 'Set') {
        $RunAt = [DateTimeOffset]::Parse($DeadlineUtc).LocalDateTime
        if ($RunAt -le (Get-Date)) { throw 'Deadline has already expired.' }
        $TaskAction = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -WindowStyle Hidden -Command "rundll32.exe user32.dll,LockWorkStation; Start-Sleep -Milliseconds 500; shutdown.exe /h"'
        $Trigger = New-ScheduledTaskTrigger -Once -At $RunAt
        $Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
        $Principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
        Register-ScheduledTask -TaskName $TaskName -Action $TaskAction -Trigger $Trigger -Settings $Settings -Principal $Principal -Force | Out-Null
    } elseif ($Action -eq 'Cancel') {
        $Existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($Existing) { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false }
    } else {
        $Existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($Existing) {
            $Info = Get-ScheduledTaskInfo -TaskName $TaskName
            @{active=($Info.NextRunTime -gt (Get-Date)); deadlineUtc=$Info.NextRunTime.ToUniversalTime().ToString('o')} | ConvertTo-Json -Compress
        } else { @{active=$false; deadlineUtc=$null} | ConvertTo-Json -Compress }
    }
    exit 0
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
