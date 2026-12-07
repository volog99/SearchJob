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
# Copia personale (spec pulizia §2, decisione 1 della §7): non è un repo git; «Aggiorna» rigenera la copia con
# scripts/versione-personale.sh del repo di sviluppo indicato nell'indice. Anche «Aggiorna SearchJob.bat» passa da qui.
$PersonalIndex = ".versione-personale.json"  # stesso nome in scripts/pulizia_copia.py e updates/check.py
if (-not (Get-Command Say -ErrorAction SilentlyContinue)) { function Say([string]$msg) { Write-Host $msg -ForegroundColor Cyan } }
if (-not (Get-Command Fail -ErrorAction SilentlyContinue)) { function Fail([string]$msg) { Write-Host "ERRORE: $msg" -ForegroundColor Red; exit 1 } }
if (-not (Get-Command Warn -ErrorAction SilentlyContinue)) { function Warn([string]$msg) { Write-Host $msg -ForegroundColor Yellow } }

# Git Bash (non il bash di WSL, che non vede uv e bun di Windows); su Linux (solo la CI) il bash del sistema.
function Find-Bash {
    if ($env:OS -ne "Windows_NT") { $b = Get-Command bash -ErrorAction SilentlyContinue; if ($b) { return $b.Source }; return $null }
    $places = @()
    $git = Get-Command git -ErrorAction SilentlyContinue
    if ($git) {
        $dir = Split-Path $git.Source
        $places += (Join-Path $dir "..\bin\bash.exe"), (Join-Path $dir "..\..\bin\bash.exe"), (Join-Path $dir "bash.exe")
    }
    $places += (Join-Path "$env:ProgramFiles" "Git\bin\bash.exe"), (Join-Path "$env:LOCALAPPDATA" "Programs\Git\bin\bash.exe")
    foreach ($place in $places) { if (Test-Path -LiteralPath $place) { return (Resolve-Path -LiteralPath $place).Path } }
    return $null
}

# Lancia versione-personale.sh sulla copia $Root (con -Restore: --ripristina). Esce con il suo codice; 2 se non si può.
function Invoke-PersonalCopyScript([string]$Root, [switch]$Restore) {
    $source, $ref = $null, $null
    try {
        $index = Get-Content -LiteralPath (Join-Path $Root $PersonalIndex) -Raw -Encoding UTF8 | ConvertFrom-Json
        $source, $ref = $index.sorgente, $index.ref
    } catch { }
    if (-not $source) { Warn "Questa cartella non è una versione personale di SearchJob: non c'è niente da aggiornare."; return 2 }
    $script = Join-Path (Join-Path $source "scripts") "versione-personale.sh"  # vale anche con pwsh su Linux
    if (-not (Test-Path -LiteralPath $script)) {
        Warn "Non trovo la cartella di sviluppo di SearchJob ($source): l'aggiornamento non è possibile."
        return 2
    }
    $bash = Find-Bash
    if (-not $bash) { Warn "Per aggiornare serve Git Bash: installa Git per Windows (winget install Git.Git) e riprova."; return 2 }
    $arguments = @(($script -replace '\\', '/'), "--destinazione", ((Resolve-Path -LiteralPath $Root).Path -replace '\\', '/'))
    # lo stesso ramo con cui è nata la copia, quello su cui l'app conta le novità (updates/check.py); mai un'opzione
    if ($Restore) { $arguments += "--ripristina" }
    elseif ("$ref" -match '^[A-Za-z0-9][\w./-]{0,99}$') { $arguments += "--ref", "$ref", "--ref-salvato" }
    & $bash @arguments | Out-Host
    return $LASTEXITCODE
}

# Come Update-SearchJob ma per la copia personale: backup, script, passi della versione nuova; se un passo non
# riesce, --ripristina e dati dal backup.
function Update-PersonalCopy([string]$Root, [string]$Signal) {
    $backup = $null
    foreach ($line in @(Py backup)) {
        Write-Host $line
        if ("$line" -match "^Backup dei dati: (.+)$") { $backup = $Matches[1].Trim() }
    }
    if ($LASTEXITCODE -ne 0) {
        Warn "Aggiornamento annullato: backup dei dati non riuscito."
        Set-Content -Path $Signal -Value (Get-Date -Format s)
        return $false
    }
    Say "Aggiorno SearchJob (versione personale): preparo e controllo la copia nuova..."
    $code = Invoke-PersonalCopyScript $Root | Select-Object -Last 1
    # Codici di pulizia_sostituzione.py: 4 = versione nuova in uso ma la precedente non salvata (si va avanti);
    # 5 = sostituzione a metà non annullata (il messaggio sopra dice dove sono i file): né passi né ripristino.
    if ($code -eq 4) { Warn "La versione nuova è in uso; la precedente si sistema al prossimo aggiornamento." }
    if ($code -eq 5) {
        # cartella mezza vecchia e mezza nuova: avvia.ps1 non deve riavviare il server (Fail chiude tutto)
        Set-Content -Path $Signal -Value (Get-Date -Format s)
        Fail "Aggiornamento interrotto a metà: segui il messaggio sopra, poi riapri SearchJob."
    }
    if ($code -ne 0 -and $code -ne 4) {
        Warn "Aggiornamento non riuscito: resta la versione di prima."
        Set-Content -Path $Signal -Value (Get-Date -Format s)
        return $false
    }
    if ([bool](Install-Version | Select-Object -Last 1)) {
        Remove-Item $Signal -Force -ErrorAction SilentlyContinue
        Say "SearchJob aggiornato: riavvio."
        return $true
    }
    Warn "Aggiornamento non riuscito: torno alla versione di prima."
    $null = Invoke-PersonalCopyScript $Root -Restore
    if ($backup) { Restore-Data $Root $backup }
    Remove-Item (Join-Path $Root "data\.interfaccia") -Force -ErrorAction SilentlyContinue
    $null = Install-Version
    Set-Content -Path $Signal -Value (Get-Date -Format s)
    return $false
}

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
    if (Test-Path -LiteralPath (Join-Path $Root $PersonalIndex)) { return Update-PersonalCopy $Root $signal }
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
