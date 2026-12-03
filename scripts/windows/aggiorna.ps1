# SearchJob: aggiornamento con un clic (spec otto funzioni §2.7), caricato da avvia.ps1.
# «Aggiorna» nell'app fa uscire il server con il codice 4; avvia.ps1 chiama Update-SearchJob e poi riavvia.
# Passi: commit attuale annotato, backup di data\, git pull --ff-only, Install-Version (dipendenze, migrazioni,
# interfaccia). Se un passo non riesce: git reset --hard al commit annotato, data\ ripristinata dal backup appena
# fatto, versione di prima reinstallata e segnale data\.aggiornamento-non-riuscito (l'app mostra l'avviso).
# Usa Say, Warn, Py e Build-Frontend di avvia.ps1. Provato da backend/tests/scripts/test_aggiorna_ps1.py.

$UpdateFailedSignal = ".aggiornamento-non-riuscito"  # stesso nome in backend/searchjob/updates/service.py

# Passi dopo il cambio di versione: $true solo se riescono tutti (interfaccia compresa).
function Install-Version {
    Push-Location (Join-Path $Root "backend")
    uv sync --quiet | Out-Host
    $ok = $LASTEXITCODE -eq 0
    if ($ok) { uv run alembic upgrade head | Out-Host; $ok = $LASTEXITCODE -eq 0 }
    Pop-Location
    if ($ok) {
        Build-Frontend | Out-Host
        $ok = -not (Test-Path (Join-Path $Root "data\.interfaccia-non-aggiornata"))
    }
    return $ok
}

# data\ come nel backup: anche i file nati dopo (es. un -wal della versione nuova) vanno tolti.
function Restore-Data([string]$Root, [string]$Backup) {
    $data = Join-Path $Root "data"
    Get-ChildItem -LiteralPath $data -Force | Where-Object { $_.Name -notin @("backup", "logs") } |
        Remove-Item -Recurse -Force
    Get-ChildItem -LiteralPath $Backup -Force | Copy-Item -Destination $data -Recurse -Force
}

function Update-SearchJob([string]$Root) {
    $signal = Join-Path $Root "data\$UpdateFailedSignal"
    if (git -C $Root status --porcelain --untracked-files=no) {
        Warn "Aggiornamento annullato: ci sono modifiche locali ai file di SearchJob."
        Set-Content -Path $signal -Value (Get-Date -Format s)
        return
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
        return
    }
    Say "Aggiorno SearchJob..."
    git -C $Root pull --ff-only --quiet
    $ok = $LASTEXITCODE -eq 0
    if ($ok) { $ok = [bool](Install-Version | Select-Object -Last 1) }
    if ($ok) {
        Remove-Item $signal -ErrorAction SilentlyContinue
        Say "SearchJob aggiornato: riavvio."
        return
    }
    Warn "Aggiornamento non riuscito: torno alla versione di prima."
    git -C $Root reset --hard --quiet $before
    if ($backup) { Restore-Data $Root $backup }
    # l'impronta ripristinata è della versione di prima, ma la cartella compilata può essere della nuova
    Remove-Item (Join-Path $Root "data\.interfaccia") -ErrorAction SilentlyContinue
    $null = Install-Version
    Set-Content -Path $signal -Value (Get-Date -Format s)
}
