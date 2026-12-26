param([switch]$SkipInstall)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Build the Windows executable on Windows.' }
Push-Location $PSScriptRoot
try {
    if (-not $SkipInstall) {
        python -m pip install -r requirements-build.txt
        if ($LASTEXITCODE -ne 0) { throw 'Build dependency installation failed.' }
    }
    python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw 'Unit tests failed.' }
    New-Item -ItemType Directory -Force -Path 'build/portable' | Out-Null
    # Bundle only static assets, never local bridge_config.json or extension/config.js.
    $BuildArgs = @(
        '--onefile', '--console', '--noupx', '--clean', '--noconfirm',
        '--name', 'kids', '--distpath', 'dist', '--workpath', 'build/portable',
        '--specpath', 'build/portable', '--paths', $PSScriptRoot, '--hidden-import', 'pystray._win32',
        '--add-data', "${PSScriptRoot}\scheduler.ps1:.",
        '--add-data', "${PSScriptRoot}\extension\manifest.json:extension",
        '--add-data', "${PSScriptRoot}\extension\background.js:extension",
        '--add-data', "${PSScriptRoot}\extension\heartbeat.js:extension",
        (Join-Path $PSScriptRoot 'portable.py')
    )
    python -m PyInstaller @BuildArgs
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }
    if (-not (Test-Path 'dist/kids.exe')) { throw 'No Windows executable was generated.' }
    # The smoke test redirects LOCALAPPDATA to an isolated directory; it does not hibernate.
    python tests/smoke_portable.py dist/kids.exe
    if ($LASTEXITCODE -ne 0) { throw 'Portable executable smoke tests failed.' }
    $Hash = (Get-FileHash 'dist/kids.exe' -Algorithm SHA256).Hash.ToLowerInvariant()
    "$Hash  kids.exe" | Set-Content -Path 'dist/kids.exe.sha256' -Encoding ascii
    Write-Host 'Portable build ready: dist\kids.exe'
} finally {
    Pop-Location
}
