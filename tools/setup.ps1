# Folder Chat setup: uv -> Python 3.12 (relocatable) + libs -> llama.cpp (Vulkan) -> Qwen3-4B model
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
. (Join-Path $PSScriptRoot 'common.ps1')
New-Item -ItemType Directory -Force -Path $RT, $Models, $Logs | Out-Null
Start-Transcript -Path (Join-Path $Logs 'setup_log.txt') -Force | Out-Null
$env:UV_CACHE_DIR = Join-Path $RT 'uv-cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $RT 'python'
$H = @{ 'User-Agent' = 'folder-chat-setup' }

function Step($m) { Write-Host "`n=== $m ===" -ForegroundColor Cyan }
function Run($exe, [string[]]$a) {
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  & $exe @a 2>&1 | ForEach-Object { "$_" } | Out-Host
  $code = $LASTEXITCODE; $ErrorActionPreference = $old
  if ($code -ne 0) { throw "command failed ($code): $exe $($a -join ' ')" }
}
function Get-File($url, $out) {
  Write-Host "download: $url"
  & curl.exe -L --fail --retry 3 -C - -o $out $url
  if ($LASTEXITCODE -ne 0) { throw "download failed: $url" }
}

try {
  Step '0/4 Check this PC'
  if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows 64-bit is required.' }
  try {
    $drive = (Get-Item $Root).PSDrive
    $freeGB = [math]::Round($drive.Free / 1GB, 1)
    Write-Host "Free disk space on $($drive.Name): $freeGB GB"
    if ($freeGB -lt 5) { Write-Host 'WARNING: less than 5 GB free - setup may fail.' -ForegroundColor Yellow }
  } catch {}
  LogLine ("setup start | Windows " + [Environment]::OSVersion.Version)

  Step '1/4 uv (Python manager)'
  $uv = Join-Path $RT 'uv\uv.exe'
  if (-not (Test-Path $uv)) {
    $zip = Join-Path $RT 'uv.zip'
    Get-File 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' $zip
    Expand-Archive $zip (Join-Path $RT 'uv') -Force; Remove-Item $zip
  }
  Run $uv @('--version')

  Step '2/4 Python 3.12 + pythainlp, openpyxl, python-docx, pypdfium2'
  $py = Find-Python
  if (-not $py) { Run $uv @('python', 'install', '3.12'); $py = Find-Python }
  if (-not $py) { throw 'Python install failed (python.exe not found in runtime\python)' }
  Write-Host "python: $py"
  $libs = @('pythainlp', 'openpyxl', 'python-docx', 'pypdfium2')
  Set-PyEnv
  $have = $true
  try { Run $py @('-c', 'import pythainlp, openpyxl, docx, pypdfium2') } catch { $have = $false }
  if (-not $have) {
    try { Run $uv (@('pip', 'install', '--python', $py, '--target', $Site) + $libs) }
    catch { Write-Host 'retry with --system ...'; Run $uv (@('pip', 'install', '--system', '--python', $py, '--target', $Site) + $libs) }
  }
  # no quotes inside -c: Windows PowerShell 5.1 strips inner double quotes when calling .exe files
  Run $py @('-c', 'import pythainlp, openpyxl, docx, pypdfium2, sys; print(sys.version)')
  Write-Host 'python libs OK'

  Step '3/4 llama.cpp (Vulkan build: NVIDIA / AMD / Intel)'
  $llamaDir = Join-Path $RT 'llama'
  $server = Find-Server
  if (-not $server) {
    # look back over recent releases: the newest one can still be uploading its files
    $rels = Invoke-RestMethod 'https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=15' -Headers $H
    $rel = $null; $asset = $null
    foreach ($r in $rels) {
      $asset = $r.assets | Where-Object { $_.name -match 'win.*vulkan.*x64.*\.(zip|tar\.gz)$' } | Select-Object -First 1
      if ($asset) { $rel = $r; break }
    }
    if (-not $asset) { throw 'Vulkan build not found in recent llama.cpp releases' }
    Write-Host "llama.cpp $($rel.tag_name): $($asset.name)"
    $ext = if ($asset.name -like '*.zip') { 'zip' } else { 'tar.gz' }
    $arc = Join-Path $RT "llama.$ext"
    Get-File $asset.browser_download_url $arc
    New-Item -ItemType Directory -Force -Path $llamaDir | Out-Null
    if ($ext -eq 'zip') { Expand-Archive $arc $llamaDir -Force } else { Run 'tar.exe' @('-xzf', $arc, '-C', $llamaDir) }
    Remove-Item $arc
    $server = Find-Server
  }
  Write-Host "llama-server: $server"
  Write-Host (NativeOut $server @('--list-devices'))

  Step '4/4 AI model: Qwen3-4B-Instruct-2507 Q4_K_M (about 2.5 GB)'
  $out = Join-Path $Models 'qwen3-4b-instruct-2507-Q4_K_M.gguf'
  if (Test-Path $out) { Write-Host "already have: $out" }
  else {
    $repo = 'unsloth/Qwen3-4B-Instruct-2507-GGUF'
    $info = Invoke-RestMethod "https://huggingface.co/api/models/$repo" -Headers $H
    $file = $info.siblings.rfilename | Where-Object { $_ -match 'q4_k_m\.gguf$' } | Select-Object -First 1
    if (-not $file) { throw "no Q4_K_M gguf found in $repo" }
    Get-File "https://huggingface.co/$repo/resolve/main/$file" "$out.part"
    Move-Item "$out.part" $out -Force
    Write-Host "saved: $out"
  }
  LogLine 'setup OK'
  Write-Host "`nSETUP OK - now double-click 2-...bat (open chat)" -ForegroundColor Green
  Stop-Transcript | Out-Null
} catch {
  Write-Host "`nSETUP ERROR: $_" -ForegroundColor Red
  LogLine "setup ERROR: $_"
  Stop-Transcript | Out-Null
  exit 1
}
