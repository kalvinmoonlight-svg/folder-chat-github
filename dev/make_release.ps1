$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'tools\common.ps1')
$py = Find-Python
if (-not $py) { Write-Host 'Run 1-...bat (install) first.' -ForegroundColor Red; exit 1 }
$env:PYTHONUTF8 = '1'
& $py (Join-Path $PSScriptRoot 'make_release.py')
if ($LASTEXITCODE -ne 0) { exit 1 }
Start-Process explorer.exe (Join-Path $PSScriptRoot 'release')
