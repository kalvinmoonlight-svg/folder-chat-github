# shared helpers (dot-sourced by setup.ps1 / chat.ps1 / dev\test.ps1). ASCII only.
$Root = Split-Path -Parent $PSScriptRoot
$RT = Join-Path $Root 'runtime'
$Models = Join-Path $Root 'models'
$Logs = Join-Path $Root 'logs'
$Site = Join-Path $RT 'site'

function Find-Python {
  # relocatable Python from uv (runtime\python\cpython-3.12.x-...\python.exe) - no venv, so the folder can be moved
  $dir = Join-Path $RT 'python'
  if (-not (Test-Path $dir)) { return $null }
  # skip junctions (uv makes cpython-3.12-... as a link; links break when the folder is moved)
  $hit = Get-ChildItem $dir -Directory -Filter 'cpython-3.12*' -ErrorAction SilentlyContinue |
    Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } | Sort-Object Name -Descending |
    ForEach-Object { Join-Path $_.FullName 'python.exe' } | Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $hit) {
    $hit = (Get-ChildItem $dir -Recurse -Filter python.exe -ErrorAction SilentlyContinue |
      Where-Object { $_.FullName -notmatch '\\(Scripts|venv)\\' } | Select-Object -First 1).FullName
  }
  return $hit
}
function Find-Server { (Get-ChildItem (Join-Path $RT 'llama') -Recurse -Filter llama-server.exe -ErrorAction SilentlyContinue | Select-Object -First 1).FullName }
function Find-Model([string]$pattern) {
  Get-ChildItem $Models -Filter *.gguf -ErrorAction SilentlyContinue | Where-Object { $_.Name -like "*$pattern*" } | Select-Object -First 1
}
function Stop-Leftover {
  # a llama-server from this folder that is still running (e.g. a window closed in an old version)
  $left = Get-Process llama-server -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($RT) }
  if ($left) { $left | Stop-Process -Force; Start-Sleep -Seconds 1; return $true }
  return $false
}
function VramMB {
  try {
    $s = (Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction Stop).CounterSamples
    return [math]::Round(($s | Measure-Object CookedValue -Sum).Sum / 1MB)
  } catch { return -1 }
}
function NativeOut($exe, [string[]]$a) {
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  try { $o = (& $exe @a 2>&1 | ForEach-Object { "$_" }) -join "`n" } catch { $o = "($_)" }
  $ErrorActionPreference = $old
  return $o
}
function LogLine([string]$m) {
  try {
    New-Item -ItemType Directory -Force -Path $Logs | Out-Null
    $line = '{0} [launcher] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m
    [IO.File]::AppendAllText((Join-Path $Logs 'log.txt'), $line + "`r`n", (New-Object Text.UTF8Encoding $false))
  } catch {}
}
function Start-Llama($server, $gguf, [int]$port, $logFile) {
  # -WorkingDirectory + bare file name: the model path never contains Thai/space characters
  # -NoNewWindow: llama-server shares this console, so closing the window also stops it
  $argList = @('-m', $gguf.Name, '--host', '127.0.0.1', '--port', "$port", '-ngl', '99', '-c', '8192')
  return Start-Process -FilePath $server -ArgumentList $argList -WorkingDirectory $gguf.DirectoryName `
    -RedirectStandardError $logFile -RedirectStandardOutput "$logFile.out" -PassThru -NoNewWindow
}
function Wait-Llama($p, [int]$port, [int]$timeout = 240) {
  for ($i = 1; $i -le $timeout; $i++) {
    Start-Sleep -Seconds 1
    if ($p.HasExited) { return -1 }
    try { $r = Invoke-WebRequest "http://127.0.0.1:$port/health" -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { return $i } } catch {}
  }
  return -1
}
function Test-Served([int]$port, [string]$name) {
  try { $s = (Invoke-RestMethod "http://127.0.0.1:$port/v1/models" -TimeoutSec 5 | ConvertTo-Json -Depth 6 -Compress) } catch { $s = '' }
  return $s.Contains($name)
}
function Set-PyEnv {
  $env:PYTHONPATH = $Site; $env:PYTHONNOUSERSITE = '1'; $env:PYTHONUTF8 = '1'
}
