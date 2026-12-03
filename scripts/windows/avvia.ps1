# SearchJob: avvio con doppio clic su Windows, senza Docker (docs/avvio.md, «Windows: doppio clic»).
# Installa gli strumenti mancanti solo per l'utente (nessun permesso di amministratore), configura .env al
# primo avvio, prepara backend e interfaccia, fa il backup dei dati, aggiorna il database e avvia SearchJob.
# Riparte da solo dopo «Applica» della modalità sviluppatore (codice 3). Registro: data\logs\avvio.log, con il
# tempo di ogni passo (passi.ps1). -Misura (CI): niente browser né collegamento, server spento appena pronto.
param([switch]$Misura)
$ErrorActionPreference = "Continue"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root
New-Item -ItemType Directory -Force -Path "data\logs" | Out-Null
. (Join-Path $PSScriptRoot "passi.ps1")  # tempi e salti dei passi
Limit-Log (Join-Path $Root "data\logs\avvio.log")  # oltre 1 MB diventa avvio.log.old
Start-Transcript -Path "data\logs\avvio.log" -Append | Out-Null
$PortFile = Join-Path $Root "data\porta.txt"

function Say([string]$msg) { Write-Host $msg -ForegroundColor Cyan }
function Warn([string]$msg) { Write-Host $msg -ForegroundColor Yellow }
$script:Logging = $true
$script:Started = $false
# Chiude il registro una volta sola; se il server era partito scrive l'ora dello spegnimento.
function Stop-Log {
    Stop-Step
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
    if ($LASTEXITCODE -eq 10) { Skip-Step; return }  # aggiornata; 0 = da ricompilare, altro (crash) = si ricompila per sicurezza
    Say "Preparo l'interfaccia (solo quando è cambiata)..."
    Push-Location (Join-Path $Root "frontend")
    $result = Install-FrontendDeps  # bun install solo se bun.lock o package.json sono cambiati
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

Start-Step "strumenti (uv e bun)"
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

Start-Step "controlli di Windows"
# 2. Problemi tipici di Windows (OneDrive, percorso lungo, spazio su disco).
Py preflight
if ($LASTEXITCODE -eq 2) { Fail "Risolvi il problema indicato sopra e riapri il file." }

Start-Step "configurazione (.env)"
# 3. Configurazione automatica al primo avvio (.env con segreti casuali, mai sovrascritto).
Py env
if ($LASTEXITCODE -ne 0) { Fail "Configurazione automatica (.env) non riuscita: vedi il messaggio sopra." }

Start-Step "aggiornamenti (git fetch)"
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

# 5. Backend e Chromium (per i PDF dei CV), solo se le dipendenze sono cambiate.
Install-Backend

# 6. Interfaccia.
Start-Step "interfaccia"
Build-Frontend

Start-Step "Tesseract e collegamento sul Desktop"
# 7. Facoltativo: Tesseract per leggere i documenti scansionati.
if (-not (Get-Command tesseract -ErrorAction SilentlyContinue)) {
    Warn "Nota: Tesseract (lettura dei documenti scansionati) non è installato. Facoltativo: winget install UB-Mannheim.TesseractOCR"
}

# 8. Collegamento «SearchJob» sul Desktop (una volta).
$Shortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "SearchJob.lnk"
if (-not $Misura -and -not (Test-Path $Shortcut)) {
    try {
        $shell = New-Object -ComObject WScript.Shell
        $link = $shell.CreateShortcut($Shortcut)
        $link.TargetPath = Join-Path $Root "Avvia SearchJob.bat"
        $link.WorkingDirectory = $Root
        $link.Save()
        Say "Creato il collegamento «SearchJob» sul Desktop."
    } catch { Warn "Collegamento sul Desktop non creato: si può avviare sempre da questo file." }
}

Start-Step "porta"
# 9. Avvio, apertura del browser e riavvio dopo «Applica» della modalità sviluppatore.
$Port = "$(Py port 8000)".Trim()
$BindHost = "$(Py host)".Trim()
Set-Content -Path $PortFile -Value $Port
$env:RESTART_ON_APPLY = "true"
$StopFlag = Join-Path $Root "data\stop.flag"
Remove-Item $StopFlag -ErrorAction SilentlyContinue
$proc = $null
# finally: la riga «spento alle» e la pulizia arrivano anche con Ctrl+C, «Ferma SearchJob.bat» o un errore
try {
while ($true) {
    Start-Step "backup dei dati"
    Py backup  # senza copia dei dati il database non si aggiorna: una migrazione fallita non avrebbe ritorno
    if ($LASTEXITCODE -ne 0) { Fail "Backup dei dati non riuscito: per sicurezza il database non viene aggiornato." }
    Update-Database  # migrazioni e account solo se il database non è all'ultima versione
    Push-Location (Join-Path $Root "backend")
    Say "SearchJob è acceso su http://localhost:$Port  -  per spegnerlo: «Ferma SearchJob.bat»"
    if ($BindHost -eq "0.0.0.0") { Warn "Accesso dalla rete di casa attivo (ACCESSO_RETE=true in .env): senza password, chiunque nella rete vede i tuoi dati. Spegnilo se non ti serve." }
    $proc = Start-Process -FilePath "uv" -ArgumentList @("run", "fastapi", "run", "searchjob/main.py", "--host", $BindHost, "--port", $Port) -NoNewWindow -PassThru
    $null = $proc.Handle  # serve per leggere il codice d'uscita
    $script:Started = $true
    Set-Content -Path (Join-Path $Root "data\server.pid") -Value $proc.Id
    Wait-Server $proc $Port  # apre il browser appena il server risponde
    $proc.WaitForExit()
    $code = $proc.ExitCode
    Pop-Location
    if (Test-Path $StopFlag) { Remove-Item $StopFlag -ErrorAction SilentlyContinue; break }
    if ($code -eq 3) { Say "Riavvio con la personalizzazione applicata..."; Start-Step "interfaccia"; Build-Frontend; continue }
    Push-Location (Join-Path $Root "backend")
    uv run python -m searchjob.assistant.devmode.rollback
    $rolled = $LASTEXITCODE
    Pop-Location
    if ($rolled -eq 0) { Warn "La personalizzazione non partiva: ripristinata la versione precedente."; Start-Step "interfaccia"; Build-Frontend; continue }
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
