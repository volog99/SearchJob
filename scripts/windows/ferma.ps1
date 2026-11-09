# SearchJob: spegnimento pulito (Ferma SearchJob.bat).
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$PidFile = Join-Path $Root "data\server.pid"
if (-not (Test-Path $PidFile)) { Write-Host "SearchJob non risulta acceso."; exit 0 }
New-Item -ItemType File -Force -Path (Join-Path $Root "data\stop.flag") | Out-Null
$serverPid = (Get-Content $PidFile -Raw).Trim()
taskkill /PID $serverPid /T /F | Out-Null
Remove-Item $PidFile -ErrorAction SilentlyContinue
Remove-Item (Join-Path $Root "data\porta.txt") -ErrorAction SilentlyContinue
Write-Host "SearchJob spento. I tuoi dati restano nella cartella data." -ForegroundColor Cyan
