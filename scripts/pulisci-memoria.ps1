# Libera memoria sul PC di sviluppo (PowerShell 5.1, nessun modulo esterno).
# Chiude: tail/bash/cmd/gh/sleep orfani (padre morto) e piu vecchi di 30 minuti; i server MCP Playwright
# (node.exe con @playwright\mcp o npx-cli+playwright nella riga di comando). Mai claude.exe, mai python, mai node altro.
# Uso: powershell -File scripts\pulisci-memoria.ps1 [-Prova] [-MinutiOrfani 30]
# Stampa e accoda in %LOCALAPPDATA%\SearchJob\memoria.log una riga con la memoria libera prima e dopo.
param([switch]$Prova, [int]$MinutiOrfani = 30)
$ErrorActionPreference = 'Continue'
$orfaniNomi = @('tail.exe', 'bash.exe', 'cmd.exe', 'gh.exe', 'sleep.exe')

function Get-LiberaMb {
    [int]((Get-WmiObject Win32_OperatingSystem).FreePhysicalMemory / 1024)
}

function Test-Mcp($p) {
    $c = [string]$p.CommandLine
    $p.Name -eq 'node.exe' -and ($c -match '@playwright[\\/]mcp' -or ($c -match 'npx-cli' -and $c -match 'playwright'))
}

$prima = Get-LiberaMb
$tutti = @(Get-WmiObject Win32_Process)
$vivi = @{}
foreach ($p in $tutti) { $vivi[[int]$p.ProcessId] = $p.CreationDate }
$limite = (Get-Date).AddMinutes(-$MinutiOrfani)
$scelti = @()
foreach ($p in $tutti) {
    if ($p.Name -eq 'claude.exe' -or $p.ProcessId -eq $PID) { continue }
    $motivo = $null
    if (Test-Mcp $p) {
        $motivo = 'server MCP Playwright'
    } elseif ($orfaniNomi -contains $p.Name.ToLower()) {
        $padre = [int]$p.ParentProcessId
        # padre morto, oppure il numero e stato riusato da un processo piu nuovo del figlio
        $morto = (-not $vivi.ContainsKey($padre)) -or ($vivi[$padre] -gt $p.CreationDate)
        $vecchio = $p.CreationDate -and ([Management.ManagementDateTimeConverter]::ToDateTime($p.CreationDate) -lt $limite)
        if ($morto -and $vecchio) { $motivo = 'orfano' }
    }
    if ($motivo) { $scelti += [pscustomobject]@{ Pid = $p.ProcessId; Nome = $p.Name; Motivo = $motivo } }
}

foreach ($s in $scelti) {
    if ($Prova) { Write-Output ("PROVA {0} {1} ({2})" -f $s.Pid, $s.Nome, $s.Motivo); continue }
    try { Stop-Process -Id $s.Pid -Force -ErrorAction Stop } catch { }
}

# WSL si riaccende da solo (es. bash.exe di System32 chiamato da PowerShell) e vmmemWSL tiene ~2 GB:
# se nessuna distribuzione e in esecuzione lo si spegne.
$wsl = [bool](Get-Process -Name vmmemWSL, vmmem -ErrorAction SilentlyContinue)
if ($wsl -and (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
    $prevEnc = [Console]::OutputEncoding
    try {
        [Console]::OutputEncoding = [Text.Encoding]::Unicode
        $attive = (& wsl.exe --list --running --quiet 2>$null | Out-String).Replace("`0", '').Trim()
    } finally { [Console]::OutputEncoding = $prevEnc }
    if (-not $attive) {
        if ($Prova) { Write-Output 'PROVA wsl --shutdown (nessuna distribuzione in esecuzione)' }
        else { & wsl.exe --shutdown 2>$null }
    }
}

$dopo = Get-LiberaMb
$suffisso = ''
if ($Prova) { $suffisso = ' (prova)' }
$riga = "{0} libera prima={1}MB dopo={2}MB chiusi={3}{4}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm'), $prima, $dopo, $scelti.Count, $suffisso
Write-Output $riga
if (-not $Prova) {
    $dir = Join-Path $env:LOCALAPPDATA 'SearchJob'
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
    Add-Content -Path (Join-Path $dir 'memoria.log') -Value $riga
}
