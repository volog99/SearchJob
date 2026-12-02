# SearchJob: avvio con doppio clic su Windows, senza Docker (docs/avvio.md, «Windows: doppio clic»).
# Installa gli strumenti mancanti solo per l'utente (nessun permesso di amministratore), configura .env al
# primo avvio, prepara backend e interfaccia, fa il backup dei dati, aggiorna il database e avvia SearchJob.
# Riparte da solo dopo «Applica» della modalità sviluppatore (codice 3). Registro: data\logs\avvio.log
$ErrorActionPreference = "Continue"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root
New-Item -ItemType Directory -Force -Path "data\logs" | Out-Null
Start-Transcript -Path "data\logs\avvio.log" -Append | Out-Null
$PortFile = Join-Path $Root "data\porta.txt"

function Say([string]$msg) { Write-Host $msg -ForegroundColor Cyan }
function Warn([string]$msg) { Write-Host $msg -ForegroundColor Yellow }
$script:Logging = $true
$script:Started = $false
# Chiude il registro una volta sola; se il server era partito scrive l'ora dello spegnimento.
function Stop-Log {
    if ($script:Started) { $script:Started = $false; Say "SearchJob spento alle $(Get-Date -Format 'HH:mm')." }
    if ($script:Logging) { $script:Logging = $false; Stop-Transcript | Out-Null }
}
function Fail([string]$msg) {
    Write-Host "ERRORE: $msg" -ForegroundColor Red
    Write-Host "Dettagli nel registro: data\logs\avvio.log (errori del server: data\logs\server.log)"
    Stop-Log
    Read-Host "Premi Invio per chiudere" | Out-Null
    exit 1
}
function Add-ToPath([string]$dir) {
    if ((Test-Path $dir) -and -not (($env:Path -split ";") -contains $dir)) { $env:Path = "$dir;$env:Path" }
}
# Richiesta .NET e non Invoke-WebRequest: con Start-Transcript un errore di un cmdlet finisce nel registro
# come «Errore fatale» anche se intercettato da catch (es. porta chiusa = SearchJob spento, il caso normale).
function Test-Up([string]$port) {
    try {
        $request = [System.Net.WebRequest]::Create("http://127.0.0.1:$port/api/v1/utils/health-check/")
        $request.Timeout = 2000
        $request.GetResponse().Close()
        return $true
    } catch { return $false }
}
function Py { & uv run --no-project --quiet python (Join-Path $Root "scripts\setup_env.py") @args }
function Build-Frontend {
    Py frontend-stale
    if ($LASTEXITCODE -eq 10) { return }  # aggiornata; 0 = da ricompilare, altro (crash) = si ricompila per sicurezza
    Say "Preparo l'interfaccia (solo quando è cambiata)..."
    Push-Location (Join-Path $Root "frontend")
    bun install --frozen-lockfile
    $result = $LASTEXITCODE
    if ($result -eq 0) { bun run build; $result = $LASTEXITCODE }
    Pop-Location
    if ($result -ne 0) {
        if (Test-Path (Join-Path $Root "backend\searchjob\frontend\index.html")) {
            Py frontend-failed  # l'app mostra «interfaccia non aggiornata» finché una build non riesce
            Warn "Interfaccia non ricompilata: resta la versione precedente (dettagli in data\logs\avvio.log)."
            return
        }
        Fail "Compilazione dell'interfaccia non riuscita."
    }
    # vite scrive già in backend\searchjob\frontend (outDir in vite.config.ts): niente copie
    if (-not (Test-Path (Join-Path $Root "backend\searchjob\frontend\index.html"))) {
        Fail "Compilazione dell'interfaccia non riuscita: manca backend\searchjob\frontend\index.html."
    }
    Py frontend-done
}

foreach ($dir in @("$env:USERPROFILE\.local\bin", "$env:USERPROFILE\.cargo\bin", "$env:USERPROFILE\.bun\bin")) { Add-ToPath $dir }

# 0. Già acceso? Si apre solo il browser.
if (Test-Path $PortFile) {
    $old = (Get-Content $PortFile -Raw).Trim()
    if ($old -and (Test-Up $old)) {
        Say "SearchJob è già acceso: apro il browser."
        Start-Process "http://localhost:$old"
        Stop-Log
        exit 0
    }
    # resti di una sessione chiusa con la X: il vecchio numero di processo non va più fermato
    Remove-Item $PortFile, (Join-Path $Root "data\server.pid") -ErrorAction SilentlyContinue
}

# 1. Strumenti (solo per l'utente, senza permessi di amministratore).
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Say "Installo uv (porta con sé Python)..."
    try { Invoke-RestMethod "https://astral.sh/uv/install.ps1" | Invoke-Expression }
    catch { Fail "Download di uv non riuscito: controlla la connessione o se l'antivirus lo blocca. $_" }
    Add-ToPath "$env:USERPROFILE\.local\bin"
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { Fail "uv installato ma non trovato: chiudi e riapri il file." }
}
if (-not (Get-Command bun -ErrorAction SilentlyContinue)) {
    Say "Installo bun (serve per l'interfaccia)..."
    try { Invoke-RestMethod "https://bun.sh/install.ps1" | Invoke-Expression }
    catch { Fail "Download di bun non riuscito: controlla la connessione o se l'antivirus lo blocca. $_" }
    Add-ToPath "$env:USERPROFILE\.bun\bin"
    if (-not (Get-Command bun -ErrorAction SilentlyContinue)) { Fail "bun installato ma non trovato: chiudi e riapri il file." }
}

# 2. Problemi tipici di Windows (OneDrive, percorso lungo, spazio su disco).
Py preflight
if ($LASTEXITCODE -eq 2) { Fail "Risolvi il problema indicato sopra e riapri il file." }

# 3. Configurazione automatica al primo avvio (.env con segreti casuali, mai sovrascritto).
Py env
if ($LASTEXITCODE -ne 0) { Fail "Configurazione automatica (.env) non riuscita: vedi il messaggio sopra." }

# 4. Aggiornamenti con un clic (solo se la cartella è un clone git).
if ((Get-Command git -ErrorAction SilentlyContinue) -and (Test-Path (Join-Path $Root ".git"))) {
    # con "Continue" un 2>$null su un comando nativo scrive comunque l'errore nel registro
    $ErrorActionPreference = "SilentlyContinue"
    git fetch --quiet 2>$null
    $fetched = $LASTEXITCODE
    $behind = $null
    if ($fetched -eq 0) { $behind = git rev-list --count "HEAD..@{u}" 2>$null }  # senza ramo remoto: vuoto
    $ErrorActionPreference = "Continue"
    if ($fetched -eq 0) {
        if ($behind -and [int]$behind -gt 0) {
            $answer = Read-Host "C'è una versione nuova di SearchJob ($behind modifiche). Aggiorno adesso? (s/n)"
            if ($answer -match "^[sS]") {
                git pull --ff-only
                if ($LASTEXITCODE -ne 0) { Warn "Aggiornamento non riuscito: si continua con la versione attuale." }
            }
        }
    }
}

# 5. Backend e Chromium (per i PDF dei CV).
Say "Preparo il backend (il primo avvio richiede qualche minuto)..."
Push-Location (Join-Path $Root "backend")
uv sync --quiet
$synced = $LASTEXITCODE
Pop-Location
if ($synced -ne 0) { Fail "Installazione delle dipendenze del backend non riuscita." }
$ChromiumMark = Join-Path $Root "data\.chromium"
if (-not (Test-Path $ChromiumMark)) {
    Say "Installo Chromium per i PDF dei CV..."
    Push-Location (Join-Path $Root "backend")
    uv run --quiet playwright install chromium
    $chromium = $LASTEXITCODE
    Pop-Location
    if ($chromium -eq 0) { New-Item -ItemType File -Force -Path $ChromiumMark | Out-Null }
    else { Warn "Chromium non installato: i PDF dei CV non si potranno generare. Riprova al prossimo avvio." }
}

# 6. Interfaccia.
Build-Frontend

# 7. Facoltativo: Tesseract per leggere i documenti scansionati.
if (-not (Get-Command tesseract -ErrorAction SilentlyContinue)) {
    Warn "Nota: Tesseract (lettura dei documenti scansionati) non è installato. Facoltativo: winget install UB-Mannheim.TesseractOCR"
}

# 8. Collegamento «SearchJob» sul Desktop (una volta).
$Shortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "SearchJob.lnk"
if (-not (Test-Path $Shortcut)) {
    try {
        $shell = New-Object -ComObject WScript.Shell
        $link = $shell.CreateShortcut($Shortcut)
        $link.TargetPath = Join-Path $Root "Avvia SearchJob.bat"
        $link.WorkingDirectory = $Root
        $link.Save()
        Say "Creato il collegamento «SearchJob» sul Desktop."
    } catch { Warn "Collegamento sul Desktop non creato: si può avviare sempre da questo file." }
}

# 9. Avvio, apertura del browser e riavvio dopo «Applica» della modalità sviluppatore.
$Port = "$(Py port 8000)".Trim()
$BindHost = "$(Py host)".Trim()
Set-Content -Path $PortFile -Value $Port
$env:RESTART_ON_APPLY = "true"
$StopFlag = Join-Path $Root "data\stop.flag"
Remove-Item $StopFlag -ErrorAction SilentlyContinue
Start-Job -ArgumentList $Port -ScriptBlock {
    param($p)
    for ($i = 0; $i -lt 180; $i++) {
        try {
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$p/api/v1/utils/health-check/" | Out-Null
            Start-Process "http://localhost:$p"
            return
        } catch { Start-Sleep -Seconds 1 }
    }
} | Out-Null

$proc = $null
# finally: la riga «spento alle» e la pulizia arrivano anche con Ctrl+C, «Ferma SearchJob.bat» o un errore
try {
while ($true) {
    Py backup  # senza copia dei dati il database non si aggiorna: una migrazione fallita non avrebbe ritorno
    if ($LASTEXITCODE -ne 0) { Fail "Backup dei dati non riuscito: per sicurezza il database non viene aggiornato." }
    Push-Location (Join-Path $Root "backend")
    uv run alembic upgrade head
    if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "Aggiornamento del database non riuscito: i tuoi dati sono al sicuro in data\backup." }
    uv run python searchjob/initial_data.py  # account amministratore da .env (solo se manca)
    if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "Creazione dell'account amministratore non riuscita." }
    Say "SearchJob è acceso su http://localhost:$Port  -  per spegnerlo: «Ferma SearchJob.bat»"
    if ($BindHost -eq "0.0.0.0") { Warn "Accesso dalla rete di casa attivo (ACCESSO_RETE=true in .env): senza password, chiunque nella rete vede i tuoi dati. Spegnilo se non ti serve." }
    $proc = Start-Process -FilePath "uv" -ArgumentList @("run", "fastapi", "run", "searchjob/main.py", "--host", $BindHost, "--port", $Port) -NoNewWindow -PassThru
    $null = $proc.Handle  # serve per leggere il codice d'uscita
    $script:Started = $true
    Set-Content -Path (Join-Path $Root "data\server.pid") -Value $proc.Id
    while (-not $proc.WaitForExit(500)) { }  # attesa a passi brevi: Ctrl+C viene gestito subito
    $proc.WaitForExit()
    $code = $proc.ExitCode
    Pop-Location
    if (Test-Path $StopFlag) { Remove-Item $StopFlag -ErrorAction SilentlyContinue; break }
    if ($code -eq 3) { Say "Riavvio con la personalizzazione applicata..."; Build-Frontend; continue }
    Push-Location (Join-Path $Root "backend")
    uv run python -m searchjob.assistant.devmode.rollback
    $rolled = $LASTEXITCODE
    Pop-Location
    if ($rolled -eq 0) { Warn "La personalizzazione non partiva: ripristinata la versione precedente."; Build-Frontend; continue }
    Fail "SearchJob si è fermato (codice $code)."
}
} finally {
    if ($proc -and -not $proc.HasExited) {
        # Ctrl+C arriva anche al server: gli si lascia il tempo di chiudersi bene prima di fermarlo
        if (-not $proc.WaitForExit(10000)) { taskkill /PID $proc.Id /T /F | Out-Null }
    }
    Remove-Item $PortFile, (Join-Path $Root "data\server.pid") -ErrorAction SilentlyContinue
    Stop-Log
}
