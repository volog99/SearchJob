"""Un errore tecnico diventa una frase in italiano per l'utente; il nome della classe resta solo nel log.
Si riconosce dal nome della classe (anche delle superclassi): così non servono gli import di httpx, ddgs, imaplib."""

import logging
import re

from searchjob.core.redact import scrub

log = logging.getLogger("searchjob")

UNREACHABLE = "servizio non raggiungibile: controlla la connessione e riprova"
SLOW = "il servizio non ha risposto in tempo: riprova più tardi"
UNEXPECTED = "errore imprevisto: riprova; se si ripete, guarda la pagina Errori"

_BY_NAME = {
    "VaultLocked": "la cassaforte è chiusa. Sblocca la cassaforte e riprova",
    "ConnectError": UNREACHABLE, "ConnectionError": UNREACHABLE, "gaierror": UNREACHABLE,
    "NetworkError": UNREACHABLE, "RemoteProtocolError": UNREACHABLE,
    "TimeoutException": SLOW, "TimeoutError": SLOW, "Timeout": SLOW,
    "RatelimitException": "troppe richieste in poco tempo: riprova più tardi",
    "DDGSException": "il motore di ricerca non ha risposto: riprova più tardi",
    "SSLError": "connessione sicura non riuscita: controlla l'indirizzo del server",
    "PermissionError": "permesso negato sul file o sulla cartella",
    "FileNotFoundError": "file non trovato",
    "PdfReadError": "file rovinato o protetto da password",
    "UnidentifiedImageError": "immagine non riconosciuta o rovinata",
    "SMTPAuthenticationError": "il server di posta ha rifiutato l'accesso: controlla indirizzo e password (molti "
                               "servizi chiedono una password per le app)",
    "SMTPRecipientsRefused": "il server di posta ha rifiutato l'indirizzo del destinatario: controllalo",
}


def _status_text(exc: BaseException) -> str | None:
    code = getattr(getattr(exc, "response", None), "status_code", None)
    if not isinstance(code, int):
        return None
    if code in (401, 403):
        return "accesso rifiutato: controlla la chiave o le credenziali"
    if code == 429:
        return "troppe richieste in poco tempo: riprova più tardi"
    if code >= 500:
        return "il servizio ha un problema in questo momento: riprova più tardi"
    return f"il servizio ha rifiutato la richiesta (codice {code})"


_QUERY = re.compile(r"(https?://[^\s'\"?#]+)\?[^\s'\"]*")  # la parte dopo «?» può contenere chiavi (Adzuna)


def redact(text: str) -> str:
    """Testo per il registro tecnico: senza la parte degli indirizzi che può contenere chiavi."""
    return _QUERY.sub(r"\1?…", text)


def described(prefix: str, exc: BaseException) -> str:
    """«prefisso: motivo»; se il motivo è quello generico non si ripete «errore imprevisto» né si manda alla pagina
    Errori (chi usa questa funzione non crea una voce)."""
    text = friendly(exc, ours=True)
    return f"{prefix}: riprova più tardi." if text == UNEXPECTED else f"{prefix}: {text}"


def friendly(exc: BaseException, *, ours: bool = False) -> str:
    """Frase breve senza nomi di classi. Le eccezioni definite in searchjob hanno già il messaggio in italiano:
    resta quello. `ours=True` vale anche per i RuntimeError/ValueError semplici (chi chiama sa che li solleviamo noi);
    altrimenti il loro testo, che viene da una libreria, non arriva all'utente."""
    log.info("errore tecnico %s: %s", type(exc).__name__, scrub(_QUERY.sub(r"\1?…", str(exc))))  # mai chiavi nel registro
    names = [cls.__name__ for cls in type(exc).__mro__]
    if "HTTPStatusError" in names and (text := _status_text(exc)):
        return text
    for name in names:
        if name in _BY_NAME:
            return _BY_NAME[name]
    own = (ours and type(exc) in (RuntimeError, ValueError)) or type(exc).__module__.startswith("searchjob")
    if own and str(exc):
        return scrub(str(exc))
    return UNEXPECTED
