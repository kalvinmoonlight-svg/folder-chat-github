# DEV ONLY: automatic tests (suites m2 + shop) on the installed model. Usage: dev\test.bat [model-pattern]
param([string]$Model = 'qwen3-4b-instruct')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'tools\common.ps1')
$Dev = Join-Path $Root 'dev'; $Res = Join-Path $Dev 'results'
New-Item -ItemType Directory -Force -Path $Res | Out-Null
$py = Find-Python; $server = Find-Server
if (-not $py -or -not $server) { Write-Host 'Run 1-...bat (install) first.' -ForegroundColor Red; exit 1 }
if (Stop-Leftover) { Write-Host 'Stopped a running llama-server so the test measures only one model.' -ForegroundColor Yellow }
Set-PyEnv
$port = 8082; $summary = @()
$models = Get-ChildItem $Models -Filter *.gguf | Where-Object { $_.Name -like "*$Model*" }
foreach ($m in $models) {
  $name = $m.BaseName
  Write-Host "`n=== $name ===" -ForegroundColor Cyan
  $base = VramMB
  $p = Start-Llama $server $m $port (Join-Path $Res "server_$name.log")
  $sec = Wait-Llama $p $port
  if ($sec -lt 0) { Write-Host 'llama-server did not start' -ForegroundColor Red; $summary += "$name : SERVER FAILED"; continue }
  if (-not (Test-Served $port $name)) {
    Write-Host "WRONG MODEL answering on port $port. Test stopped." -ForegroundColor Red
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
    $summary += "$name : WRONG MODEL ON PORT - results not valid"; continue
  }
  Write-Host "verified: server is running $name" -ForegroundColor Green
  $loaded = VramMB
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  foreach ($suite in @('m2', 'shop', 'list', 'docs')) {
    Write-Host "--- suite: $suite ---"
    & $py (Join-Path $Dev 'tests\run_eval_m2.py') --model $name --suite $suite --url "http://127.0.0.1:$port" 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath (Join-Path $Res "eval_${suite}_$name.txt")
  }
  $ErrorActionPreference = $old
  $after = VramMB
  Stop-Process -Id $p.Id -Force; Start-Sleep -Seconds 3
  $line = "$name : load ${sec}s | VRAM before=${base}MB loaded=${loaded}MB after-eval=${after}MB (model ~ $($after-$base)MB)"
  Write-Host $line; $summary += $line
}
$summary | Set-Content -Encoding UTF8 (Join-Path $Res 'vram_summary.txt')
Write-Host "`nDONE. Results in dev\results\" -ForegroundColor Green
