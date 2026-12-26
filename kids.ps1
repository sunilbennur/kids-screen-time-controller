# CMD and PowerShell share one Python controller entry point.
$ErrorActionPreference = 'Stop'
try {
    $Config = Join-Path $PSScriptRoot 'bridge_config.json'
    $Python = $null
    if (Test-Path $Config) {
        $Python = (Get-Content $Config -Raw | ConvertFrom-Json).python
        if (-not (Test-Path $Python)) { $Python = $null }
    }
    if (-not $Python) { $Python = (Get-Command python.exe -ErrorAction Stop).Source }
    & $Python (Join-Path $PSScriptRoot 'controller.py') @args
    exit $LASTEXITCODE
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
