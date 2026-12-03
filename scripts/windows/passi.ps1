# SearchJob: passi dell'avvio con i tempi e i salti (spec otto funzioni §2.8), caricato da avvia.ps1.
# Ogni passo scrive nel registro (data\logs\avvio.log) «[tempo] <passo>: <secondi> s», con «(saltato)» se non serviva.
# Un passo si salta solo se scripts\avvio_passi.py lo dice: impronta degli ingressi salvata DOPO la riuscita e
# risultato presente. Con qualunque dubbio, o con AVVIO_COMPLETO=1, si esegue.
# Usa Say, Warn, Fail e Test-Up di avvia.ps1. Provato da backend/tests/scripts/test_passi_ps1.py.

$script:Clock = [Diagnostics.Stopwatch]::StartNew()  # dal doppio clic (o dal riavvio) al server pronto
$script:StepName = $null
$script:StepClock = $null
$script:StepNote = ""

# Registro che cresce senza limite (Start-Transcript -Append): oltre $MaxBytes diventa <nome>.old, al posto del vecchio.
function Limit-Log([string]$Path, [long]$MaxBytes = 1MB) {
    $log = Get-Item -LiteralPath $Path -ErrorAction SilentlyContinue
    if (-not $log -or $log.Length -le $MaxBytes) { return }
    Move-Item -LiteralPath $Path -Destination "$Path.old" -Force -ErrorAction SilentlyContinue  # se fallisce, si allunga ancora
}

function Steps { & uv run --no-project --quiet python (Join-Path $Root "scripts\avvio_passi.py") @args }

# Chiude il passo precedente (riga col tempo) e ne apre uno nuovo.
function Start-Step([string]$Name) {
    Stop-Step
    $script:StepName = $Name
    $script:StepNote = ""
    $script:StepClock = [Diagnostics.Stopwatch]::StartNew()
}
function Skip-Step { $script:StepNote = " (saltato: non è cambiato nulla)" }
function Stop-Step {
    if (-not $script:StepName) { return }
    Write-Host ("[tempo] {0}: {1:N1} s{2}" -f $script:StepName, $script:StepClock.Elapsed.TotalSeconds, $script:StepNote)
    $script:StepName = $null
}

# Passi da saltare tra quelli chiesti: solo quelli che avvio_passi.py dice esplicitamente «salta».
function Get-SkippableSteps([string[]]$Names) {
    $skip = @()
    foreach ($line in @(Steps stale @Names)) {
        if ("$line".Trim() -match '^(\S+)=salta$') { $skip += $Matches[1] }
    }
    if ($LASTEXITCODE -ne 0) { return @() }
    return $skip
}

# Dipendenze del backend (uv sync) e Chromium per i PDF dei CV, solo se cambiate o mancanti.
function Install-Backend {
    Start-Step "dipendenze del backend"
    $skip = Get-SkippableSteps @("uv", "chromium")
    if ($skip -contains "uv") { Skip-Step }
    else {
        Say "Preparo il backend (il primo avvio richiede qualche minuto)..."
        if ((Invoke-UvSync) -ne 0) { Fail "Installazione delle dipendenze del backend non riuscita." }
        $skip = Get-SkippableSteps @("chromium")  # Playwright può essere cambiato: si ricontrolla
    }
    Start-Step "Chromium per i PDF"
    if ($skip -contains "chromium") { Skip-Step; return }
    Say "Controllo Chromium per i PDF dei CV..."
    Push-Location (Join-Path $Root "backend")
    uv run --quiet playwright install chromium
    $chromium = $LASTEXITCODE
    Pop-Location
    if ($chromium -ne 0) { Warn "Chromium non installato: i PDF dei CV non si potranno generare. Riprova al prossimo avvio." }
}

# uv sync nella cartella backend, anche da aggiorna.ps1: impronta tolta prima e salvata solo se riesce. 0 = riuscito.
function Invoke-UvSync {
    Steps forget uv | Out-Null
    Push-Location (Join-Path $Root "backend")
    uv sync --quiet | Out-Host
    $synced = $LASTEXITCODE
    Pop-Location
    if ($synced -eq 0) { Steps stamp uv | Out-Null }
    return $synced
}

# bun install nella cartella frontend (la chiama Build-Frontend): 0 se riuscito o non necessario.
function Install-FrontendDeps {
    if ((Get-SkippableSteps @("bun")) -contains "bun") { return 0 }
    bun install --frozen-lockfile | Out-Host
    $result = $LASTEXITCODE
    if ($result -eq 0) { Steps stamp bun | Out-Host }
    return $result
}

# Migrazioni e account amministratore solo se il database non è all'ultima versione o l'account manca.
function Update-Database {
    Start-Step "database (migrazioni e account)"
    Steps db-ready
    if ($LASTEXITCODE -eq 10) { Skip-Step; return }
    Push-Location (Join-Path $Root "backend")
    uv run alembic upgrade head
    if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "Aggiornamento del database non riuscito: i tuoi dati sono al sicuro in data\backup." }
    uv run python searchjob/initial_data.py  # account amministratore da .env (solo se manca)
    if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "Creazione dell'account amministratore non riuscita." }
    Pop-Location
}

# Aspetta la fine del server; appena risponde scrive il tempo e apre il browser (una volta sola).
# Con -Misura (CI) non apre nulla e spegne il server appena è pronto; se non risponde in 3 minuti lo spegne.
function Wait-Server($Proc, [string]$Port) {
    Start-Step "avvio del server"
    $ready = $false
    while (-not $Proc.WaitForExit(250)) {  # attesa a passi brevi: Ctrl+C viene gestito subito
        if (-not $ready -and (Test-Up $Port)) {
            $ready = $true
            Stop-Step
            Write-Host ("[tempo] pronto: {0:N1} s dall'avvio" -f $script:Clock.Elapsed.TotalSeconds)
            if ($Misura) { Stop-Server $Proc }
            elseif (-not $script:BrowserOpened) { $script:BrowserOpened = $true; Start-Process "http://localhost:$Port" }
        }
        if ($Misura -and -not $ready -and $script:Clock.Elapsed.TotalSeconds -gt 180) {
            Write-Host "[tempo] non pronto dopo 180 s"
            Stop-Server $Proc
        }
    }
    Stop-Step
    $script:Clock.Restart()  # un riavvio (codice 3 o 4) si misura da qui
}

function Stop-Server($Proc) {
    New-Item -ItemType File -Force -Path (Join-Path $Root "data\stop.flag") | Out-Null
    taskkill /PID $Proc.Id /T /F | Out-Null
}
