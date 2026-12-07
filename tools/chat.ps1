# Folder Chat launcher: llama-server (same console) + chat web page. Closing the page or this window stops everything.
param([string]$Model = 'qwen3-4b-instruct')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
. (Join-Path $PSScriptRoot 'common.ps1')
$py = Find-Python; $server = Find-Server; $gguf = Find-Model $Model
if (-not $py -or -not $server -or -not $gguf -or -not (Test-Path (Join-Path $Site 'pythainlp')) -or -not (Test-Path (Join-Path $Site 'pypdfium2'))) {
  Write-Host 'Not installed (or an update needs new parts). Double-click the install file (1-...bat) first.' -ForegroundColor Red; exit 1
}
if (Stop-Leftover) { Write-Host 'Stopped an AI process left over from a previous run.' -ForegroundColor Yellow }
New-Item -ItemType Directory -Force -Path $Logs | Out-Null

LogLine '---------------- start ----------------'
try { $os = Get-CimInstance Win32_OperatingSystem; LogLine "Windows: $($os.Caption) $($os.Version)" } catch {}
try { LogLine ("RAM: {0} GB" -f [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)) } catch {}
LogLine ("GPU: " + ((NativeOut $server @('--list-devices')) -replace "`n", ' | '))
LogLine "model: $($gguf.Name) | llama: $(Split-Path -Leaf (Split-Path -Parent $server))"

$port = 8081
$base = VramMB
Write-Host "Loading AI model ($($gguf.Name)) ..."
$p = Start-Llama $server $gguf $port (Join-Path $Logs 'llama.log')
$sec = Wait-Llama $p $port
if ($sec -lt 0) {
  Write-Host 'AI model failed to start. Last lines of logs\llama.log:' -ForegroundColor Red
  Get-Content (Join-Path $Logs 'llama.log') -Tail 15 -ErrorAction SilentlyContinue
  LogLine 'ERROR: llama-server failed to start (see llama.log)'
  if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
  exit 1
}
if (-not (Test-Served $port $gguf.BaseName)) {
  Write-Host "Another program is answering on port $port. Close it and try again." -ForegroundColor Red
  LogLine "ERROR: port $port answered by another program"
  if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
  exit 1
}
LogLine "llama-server ready in ${sec}s | VRAM before=${base}MB loaded=$(VramMB)MB"
Write-Host "AI ready ($sec s). Opening chat page..." -ForegroundColor Green
Set-PyEnv
$code = 0
try {
  & $py (Join-Path $Root 'app\server.py') --llm "http://127.0.0.1:$port" --model $gguf.BaseName
  $code = $LASTEXITCODE
} finally {
  if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
  LogLine "stopped (app exit code $code)"
  Write-Host 'Stopped.'
}
# -1073741510 (0xC000013A) = closed with Ctrl+C / window X: a normal stop, not an error
if ($code -ne 0 -and $code -ne -1073741510) { exit 1 }
