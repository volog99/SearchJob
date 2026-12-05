# SearchJob: aggiornamento con un clic (spec otto funzioni §2.7), caricato da avvia.ps1.
# «Aggiorna» nell'app fa uscire il server con il codice 4; avvia.ps1 chiama Update-SearchJob e poi riavvia.
# Passi: commit attuale annotato, backup di data\, git pull --ff-only, Install-Version (dipendenze, migrazioni,
# interfaccia). Se un passo non riesce: git reset --hard al commit annotato, data\ ripristinata dal backup appena
# fatto, versione di prima reinstallata e segnale data\.aggiornamento-non-riuscito (l'app mostra l'avviso).
# Se riesce, avvia.ps1 riparte da capo con lo script nuovo (Invoke-Relaunch): passi di avvio, .env e funzioni
# della versione nuova valgono subito. Usa Say, Warn, Py, Stop-Log e Build-Frontend di avvia.ps1 e Invoke-UvSync
# di passi.ps1.
# Provato da backend/tests/scripts/test_aggiorna_ps1.py.

$UpdateFailedSignal = ".aggiornamento-non-riuscito"  # stesso nome in backend/searchjob/updates/service.py
$MaxRelaunch = 3  # rilanci uno dentro l'altro al massimo (un rilancio per ogni aggiornamento riuscito)

# Passi dopo il cambio di versione: $true solo se riescono tutti (interfaccia compresa).
function Install-Version {
    # Fail di avvia.ps1 chiude tutto (manca index.html): qui deve solo segnare il passo non riuscito, così si torna
    # alla versione di prima. Le funzioni chiamate da qui vedono questa Fail (le funzioni di PowerShell la cercano
    # risalendo da chi le chiama).
    function Fail([string]$msg) { throw $msg }
    # uv sync con l'impronta dell'avvio rapido (passi.ps1): se non riesce, il prossimo avvio lo rifà
    $ok = (Invoke-UvSync | Select-Object -Last 1) -eq 0
    Push-Location (Join-Path $Root "backend")
    if ($ok) { uv run alembic upgrade head | Out-Host; $ok = $LASTEXITCODE -eq 0 }
    Pop-Location
    if ($ok) {
        try {
            Build-Frontend | Out-Host
            $ok = -not (Test-Path (Join-Path $Root "data\.interfaccia-non-aggiornata"))
        } catch { Write-Host "$_"; $ok = $false }
        if (-not $ok) { Warn "Compilazione dell'interfaccia non riuscita: una build fallita annulla l'aggiornamento." }
    }
    return $ok
}

# data\ come nel backup: anche i file nati dopo (es. un -wal della versione nuova) vanno tolti.
# Restano le cartelle che il backup salta (SKIP_IN_BACKUP di setup_env.py): collaudo è il registro del collaudo.
function Restore-Data([string]$Root, [string]$Backup) {
    $data = Join-Path $Root "data"
    Get-ChildItem -LiteralPath $data -Force | Where-Object { $_.Name -notin @("backup", "logs", "collaudo") } |
        Remove-Item -Recurse -Force
    Get-ChildItem -LiteralPath $Backup -Force | Copy-Item -Destination $data -Recurse -Force
}

# $true se SearchJob è passato alla versione nuova (avvia.ps1 allora si rilancia), $false se è rimasto com'era.
function Update-SearchJob([string]$Root) {
    $signal = Join-Path $Root "data\$UpdateFailedSignal"
    if (git -C $Root status --porcelain --untracked-files=no) {
        Warn "Aggiornamento annullato: ci sono modifiche locali ai file di SearchJob."
        Set-Content -Path $signal -Value (Get-Date -Format s)
        return $false
    }
    $before = "$(git -C $Root rev-parse HEAD)".Trim()
    $backup = $null
    foreach ($line in @(Py backup)) {
        Write-Host $line
        if ("$line" -match "^Backup dei dati: (.+)$") { $backup = $Matches[1].Trim() }
    }
    if ($LASTEXITCODE -ne 0) {
        Warn "Aggiornamento annullato: backup dei dati non riuscito."
        Set-Content -Path $signal -Value (Get-Date -Format s)
        return $false
    }
    Say "Aggiorno SearchJob..."
    git -C $Root pull --ff-only --quiet
    $ok = $LASTEXITCODE -eq 0
    if ($ok) { $ok = [bool](Install-Version | Select-Object -Last 1) }
    if ($ok) {
        Remove-Item $signal -Force -ErrorAction SilentlyContinue
        Say "SearchJob aggiornato: riavvio."
        return $true
    }
    Warn "Aggiornamento non riuscito: torno alla versione di prima."
    git -C $Root reset --hard --quiet $before
    if ($backup) { Restore-Data $Root $backup }
    # l'impronta ripristinata è della versione di prima, ma la cartella compilata può essere della nuova
    Remove-Item (Join-Path $Root "data\.interfaccia") -Force -ErrorAction SilentlyContinue
    $null = Install-Version
    Set-Content -Path $signal -Value (Get-Date -Format s)
    return $false
}

# Dopo un aggiornamento riuscito: chiude il registro e riparte con lo script nuovo, aspettandolo, poi esce con il
# suo codice. -Relaunch conta i rilanci: oltre $MaxRelaunch si resta qui (niente catene senza fine).
function Invoke-Relaunch([string]$Script, [int]$Depth) {
    if ($Depth -ge $MaxRelaunch) {
        Warn "Aggiornamento installato: chiudi e riapri SearchJob per usare anche il nuovo avvio."
        return
    }
    Say "Riparto con la versione nuova..."
    Stop-Log
    & (Get-Process -Id $PID).Path -NoProfile -ExecutionPolicy Bypass -File $Script -Relaunch ($Depth + 1)
    exit $LASTEXITCODE
}
