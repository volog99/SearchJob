"""Esegue un ruolo AI: scelta del modello, pseudonimizzazione, validazione, fallback, costi."""

import base64
import contextlib
import contextvars
import functools
import json
import re
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import urlsplit

import jsonschema
from sqlalchemy import func
from sqlmodel import Session, select

from searchjob import monitor
from searchjob.agent_errors import service as agent_errors
from searchjob.agent_errors.rules import rules_block
from searchjob.ai import first_choice, preferred, reserve, subscription
from searchjob.ai import roles as roles_mod
from searchjob.ai.catalog import ModelInfo, load_catalog
from searchjob.ai.jsonutil import extract_json
from searchjob.ai.models import AiCall, AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.providers.anthropic import AnthropicProvider
from searchjob.ai.providers.base import Provider, ProviderError, Usage
from searchjob.ai.providers.nuextract import NuExtractProvider, is_nuextract
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from searchjob.ai.recommend import recommend
from searchjob.ai.roles import RoleSpec
from searchjob.catalog.providers import default_url, local_ids
from searchjob.core import clock
from searchjob.core.actor import actor
from searchjob.core.errors import friendly
from searchjob.core.redact import scrub
from searchjob.core.vault import vault
from searchjob.monitor import AiEvent, AiNotRunEvent, AiSkipEvent, Failure
from searchjob.notifications.service import notify
from searchjob.privacy import (
    IDENTITY,
    IMAGES,
    Consent,
    Data,
    Route,
    Verdict,
    drop_excluded,
    route,
    strip_identity,
)
from searchjob.privacy.pseudonymize import PiiMap, pseudonymize, restore

ROLES_DIR = roles_mod.ROLES_DIR


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}


def is_local(conn: ProviderConnection) -> bool:
    """Locale solo per i provider locali (Ollama, LM Studio) il cui host è questa macchina."""
    if conn.provider not in local_ids():  # un proxy cloud su localhost (es. LiteLLM) resta cloud
        return False
    url = conn.base_url or default_url(conn.provider)
    return bool(url) and urlsplit(url).hostname in LOCAL_HOSTS


_automatic: contextvars.ContextVar[bool] = contextvars.ContextVar("ai_automatic", default=False)


@contextlib.contextmanager
def automatic() -> Iterator[None]:
    """Le chiamate AI qui dentro sono automatiche (non partite da un clic): contano nel tetto mensile."""
    token = _automatic.set(True)
    try:
        with unattended():
            yield
    finally:
        _automatic.reset(token)


_unattended: contextvars.ContextVar[bool] = contextvars.ContextVar("ai_unattended", default=False)
NO_TOP_MODEL = ("Opus non si usa nei lavori automatici senza una tua scelta: se lo vuoi, fissalo per questo ruolo "
                "in Impostazioni → AI")


@contextlib.contextmanager
def unattended(on: bool = True) -> Iterator[None]:
    """Lavoro partito da solo: il modello di punta (`top` nel catalogo) entra solo se fissato per il ruolo."""
    token = _unattended.set(on or _unattended.get())
    try:
        yield
    finally:
        _unattended.reset(token)


def auto_task(fn: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    """Lavoro in coda che vale automatico quando chi lo accoda mette `auto` nel payload (non per i clic)."""
    @functools.wraps(fn)
    def run(payload: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        with unattended(bool(payload.get("auto"))):
            return fn(payload, *args, **kwargs)

    return run


def checks_level(session: Session) -> str:
    """Livello dei controlli di forma: il modello economico; in automatico chi ha scelto «qualita» la tiene."""
    settings = session.get(AiSettings, 1)
    return "qualita" if _unattended.get() and settings and settings.level == "qualita" else "economico"


MAX_TOKENS_CAP = 16384  # tetto del nuovo tentativo dopo una risposta troncata
_TRUNCATED = Failure(category="troncata", error_class="ResponseTruncated")  # esito del monitor, senza eccezione


class AllModelsFailed(Exception):
    def __init__(self, reasons: list[str]) -> None:
        unique = list(dict.fromkeys(r[:150] for r in reasons))  # messaggio breve: primi 3 motivi distinti
        text = "; ".join(unique[:3]) + (f" (e altri {len(unique) - 3})" if len(unique) > 3 else "")
        super().__init__(text)
        self.reasons = reasons


ASK_WHAT = {"identita": "il documento d'identità", "immagine": "l'immagine intera del documento"}


class ConsentRequired(AllModelsFailed):
    """Il dato andrebbe a un modello solo con una conferma dell'utente (spec provider AI liberi §4.3): `ask` dice
    quale («identita», «immagine»), `provider` a chi. Sottoclasse di `AllModelsFailed`: i chiamanti di oggi reggono."""

    def __init__(self, ask: str, provider: str, reasons: list[str]) -> None:
        super().__init__(reasons)
        self.ask, self.provider = ask, provider


class ResponseTruncated(AllModelsFailed):
    """La risposta resta troncata anche con il limite più alto: si ferma qui (niente altri modelli né cicli)."""

    def __init__(self, limit: int) -> None:
        super().__init__([f"La risposta dell'AI è stata troncata anche con il limite di {limit} token: "
                          "riduci il testo da elaborare o dividilo in parti più piccole"])
        self.limit = limit


def build_provider(conn: ProviderConnection) -> Provider:
    if subscription.is_subscription(conn):
        return subscription.provider_for(conn)
    key = vault.get_secret(conn.secret_name) if conn.secret_name else None
    if conn.provider == "anthropic":
        return AnthropicProvider(key or "")
    compat = OpenAICompatProvider(conn.base_url or default_url(conn.provider) or "", key,
                                  is_local=is_local(conn), name=conn.provider)
    return NuExtractProvider(compat) if conn.provider == "ollama" else compat  # NuExtract: formato suo


provider_factory: Callable[[ProviderConnection], Provider] = build_provider


def catalog_for(conn: ProviderConnection) -> list[ModelInfo]:
    """I modelli del provider; per un provider locale anche gli altri modelli locali, tranne NuExtract, che ha il
    formato suo e l'adattatore solo su Ollama (`build_provider`)."""
    return [m for m in load_catalog() if m.provider == conn.provider
            or (conn.provider in local_ids() and m.local and not is_nuextract(m.id))]


def foreign_subscription(session: Session, setting: RoleSetting | None, user_id: uuid.UUID | None) -> bool:
    """Ruolo fissato sull'abbonamento di un altro utente. `RoleSetting` vale per tutta l'istanza: per chi non
    possiede l'abbonamento il ruolo è «auto» (niente chiave mancante, niente riserva segnata)."""
    if not setting or setting.mode != "fisso" or not setting.connection_id:
        return False
    conn = session.get(ProviderConnection, setting.connection_id)
    return conn is not None and not subscription.allowed(conn, user_id)


def effective_setting(session: Session, role: str, user_id: uuid.UUID | None) -> RoleSetting | None:
    setting = session.get(RoleSetting, role)
    return None if foreign_subscription(session, setting, user_id) else setting


def chosen_missing(session: Session, setting: RoleSetting | None, user_id: uuid.UUID | None = None) -> bool:
    """Il ruolo ha un modello fisso, ma la sua chiave è stata eliminata (SET NULL) o il modello manca.
    L'abbonamento di un altro utente non conta come mancante: per chi agisce il ruolo è «auto»."""
    if not setting or setting.mode != "fisso" or foreign_subscription(session, setting, user_id):
        return False
    conn = session.get(ProviderConnection, setting.connection_id) if setting.connection_id else None
    return not (setting.model and conn)


def model_chain(session: Session, role: RoleSpec, level: str | None = None, user_id: uuid.UUID | None = None,
                no_default_local: bool = False,
                subscription_level: str | None = None) -> list[tuple[ProviderConnection, str]]:
    """`user_id`: per chi lavora il ruolo. Un abbonamento entra solo per il suo proprietario.
    `no_default_local` (tetto 0 del modello locale): se in testa c'è un modello del PC solo perché predefinito, e c'è
    anche un modello non locale, restano solo i non locali. Una scelta fissa dell'utente non cambia."""
    conns = [c for c in session.exec(select(ProviderConnection)).all() if subscription.allowed(c, user_id)]
    chain: list[tuple[ProviderConnection, str]] = []
    setting = effective_setting(session, role.name, user_id)
    missing = chosen_missing(session, setting, user_id)
    if setting and setting.mode == "fisso" and not missing:
        chain.append((session.get(ProviderConnection, setting.connection_id), setting.model))  # type: ignore[arg-type]
    settings = session.get(AiSettings, 1)
    level = level or role.requirements.level or (settings.level if settings else "bilanciato")
    pairs = [(c, m) for c in conns for m in catalog_for(c)
             if m.serves(role.name) and not (m.top and _unattended.get())]
    rec = recommend(role.requirements, [m for _, m in pairs], level, subscription_level)  # type: ignore[arg-type]
    ordered = (rec.ranked or [x for x in (rec.best, rec.value, rec.free) if x]) + [m for _, m in pairs]
    by_model: dict[str, list[ProviderConnection]] = {}
    for conn, m in pairs:
        by_model.setdefault(m.id, []).append(conn)
    seen = {(c.id, mid) for c, mid in chain if c}  # lineare: niente confronti tra oggetti pydantic in una lista (n. 136)
    for model_id in dict.fromkeys(m.id for m in ordered):
        for conn in by_model.get(model_id, []):
            if (conn.id, model_id) not in seen:
                seen.add((conn.id, model_id))
                chain.append((conn, model_id))
    # Il predefinito installato (`ai.preferred`) va subito dopo la scelta fissa, o in testa se è «auto».
    ready = {c.id for c in preferred.connections(session, role.name, conns)}
    head = 1 if setting and setting.mode == "fisso" and not missing else 0
    rest = sorted(chain[head:], key=lambda x: not (x[1] == preferred.PREFERRED.get(role.name) and x[0].id in ready))
    fallback = reserve.fallback_of(setting)
    remote = [x for x in rest if not _local_link(x)]
    by_default = not head and bool(rest) and rest[0][0].id in ready and rest[0][1] == preferred.PREFERRED.get(role.name)
    if no_default_local and by_default and remote and not (missing and fallback == "solo_locali"):
        rest = remote
    return reserve.restrict(chain[:head] + rest, fallback, _local_link, chosen_missing=missing)


def _has_top(session: Session, role: str, user_id: uuid.UUID | None) -> bool:
    return any(m.top and m.serves(role) for c in session.exec(select(ProviderConnection)).all()
               if subscription.allowed(c, user_id) for m in catalog_for(c))


def _local_link(link: tuple[ProviderConnection, str]) -> bool:
    return is_local(link[0])


def _month_spend(session: Session, conn_id: uuid.UUID) -> float:
    start = clock.month_start()  # mese di Roma (regola 57)
    q = select(func.coalesce(func.sum(AiCall.cost_eur), 0.0)).where(
        AiCall.connection_id == conn_id, AiCall.created_at >= start)
    return float(session.exec(q).one())


def _alert(session: Session, profile_id: uuid.UUID, kind: str, title: str, body: str | None = None,
           link: str = "/settings/chiavi") -> None:
    """Notifica sulle chiavi (§8.2) o sui modelli; un profilo inesistente non ferma mai la chiamata."""
    from searchjob.profiles.models import Profile

    if session.get(Profile, profile_id) is not None:
        notify(session, profile_id, kind, title, body, link=link)


def priced(model_id: str) -> bool:
    """Il modello ha un prezzo nel catalogo? Se no la spesa stimata è incompleta (§6.5)."""
    return any(m.id == model_id for m in load_catalog())


def model_info(model_id: str) -> ModelInfo | None:
    return next((m for m in load_catalog() if m.id == model_id), None)


# Scelta iniziale (spec Provider AI liberi §6), pubblica attraverso il runner: per chi tiene sul PC una funzione
# liberata che il runner non riconosce da sé (la lettura per sito dell'Estrattore, `jobs.sources.extract_ai`).
still_local = first_choice.still_local
choose_first = first_choice.choose_first


def _on_pc(chain: list[tuple[ProviderConnection, str]]) -> list[tuple[ProviderConnection, str]]:
    return [link for link in chain if _local_link(link)]


def role_chain(session: Session, spec: RoleSpec, level: str | None = None, user_id: uuid.UUID | None = None,
               no_default_local: bool = False) -> list[tuple[ProviderConnection, str]]:
    """La catena che il ruolo userà davvero: senza la scelta iniziale il Lettore di foto resta sui modelli del PC
    (spec Provider AI liberi §6). Il filtro sta qui, non nei chiamanti."""
    chain = model_chain(session, spec, level, user_id, no_default_local)
    return _on_pc(chain) if first_choice.held_on_pc(session, spec.name) else chain


def _route(conn: ProviderConnection, provider: Provider, data: Data, consents: frozenset[str] = frozenset(),
           remembered_image: bool = False) -> Route:
    """Locale solo se lo dicono sia il collegamento sia l'adattatore: per la privacy la lettura più prudente."""
    return route(data, local=is_local(conn) and provider.is_local, consents=consents,
                 remembered_image=remembered_image)


def _reads_images(provider: Provider, model: str) -> bool:
    """Il modello ha la visione nel catalogo e l'adattatore accetta le immagini."""
    return bool(getattr(provider, "accepts_images", False) and (info := model_info(model)) and info.vision)


def vision_ready(session: Session, role: str, profile_id: uuid.UUID, data: Data) -> bool:
    """C'è un modello con la visione a cui la politica manda questa immagine (senza conferme)? Nessuna chiamata."""
    spec = roles_mod.load_role(role, ROLES_DIR)
    for conn, model in role_chain(session, spec, None, acting_user(session, profile_id)):
        try:
            provider = provider_factory(conn)
        except Exception:  # noqa: BLE001 - chiave illeggibile o abbonamento non disponibile: modello escluso
            continue
        if _reads_images(provider, model) and _route(conn, provider, data).verdict is Verdict.SEND:
            return True
    return False


class FirstModel(NamedTuple):
    model: str
    local: bool
    nuextract: bool  # formato NuExtract: pagine lunghe a finestre con `previous_output`
    provider: str = ""  # nome del collegamento (per chiedere una conferma: «a <provider>»)


def _first(chain: list[tuple[ProviderConnection, str]]) -> FirstModel | None:
    if not chain:
        return None
    conn, model = chain[0]
    return FirstModel(model, is_local(conn), is_nuextract(model), conn.label)


def first_model(session: Session, role: str, profile_id: uuid.UUID,
                no_default_local: bool = False) -> FirstModel | None:
    """Il modello che `run_role` proverà per primo (nessuna chiamata, solo la catena): chi prepara il testo sa se
    parla con NuExtract o con il modello sul PC. None se la catena è vuota."""
    spec = roles_mod.load_role(role, ROLES_DIR)
    return _first(role_chain(session, spec, None, acting_user(session, profile_id), no_default_local))


def first_local_model(session: Session, role: str, profile_id: uuid.UUID) -> FirstModel | None:
    """Il primo modello sul PC della catena, o None: la lettura per sito finché la scelta iniziale manca."""
    spec = roles_mod.load_role(role, ROLES_DIR)
    return _first(_on_pc(role_chain(session, spec, None, acting_user(session, profile_id))))


def _user_message(content: Any, images: list[bytes] | None) -> dict:
    text = json.dumps(content, ensure_ascii=False)
    if not images:
        return {"role": "user", "content": text}
    parts = [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(img).decode()}}
             for img in images]
    return {"role": "user", "content": [{"type": "text", "text": text}, *parts]}


CACHE_WRITE_FACTOR = 1.25  # scrittura in cache con durata di 5 minuti


def priced_cost(model_id: str, tokens_in: int, tokens_out: int, *, cache_write: int = 0, cache_read: int = 0) -> float:
    """Costo in euro dal prezzo del catalogo (0 se il modello non c'è); `tokens_in` è l'input fuori dalla cache."""
    return _cost(model_id, tokens_in, tokens_out, cache_write, cache_read)


def _cost(model_id: str, tokens_in: int, tokens_out: int, cache_write: int = 0, cache_read: int = 0) -> float:
    info = model_info(model_id)
    if not info:
        return 0.0
    billed_in = tokens_in + CACHE_WRITE_FACTOR * cache_write + info.cache_read_factor * cache_read
    return (info.price_in * billed_in + info.price_out * tokens_out) / 1e6


def known_values(session: Session, profile_id: uuid.UUID) -> dict[str, str]:
    from searchjob.profiles.models import Profile

    profile = session.get(Profile, profile_id)
    if profile is None:
        return {}
    basics = (profile.sheet or {}).get("basics", {}) or {}
    contacts = profile.contacts or {}
    known: dict[str, str] = {}
    from searchjob.models import User
    from searchjob.profiles import split_name

    owner = session.get(User, profile.owner_id)
    for i, full in enumerate(n for n in (basics.get("name"), profile.name, owner.full_name if owner else None) if n):
        first, surname = split_name(full)
        known[f"nome_completo_{i}"] = full
        if first and surname:  # il solo nome di battesimo è mascherato solo se accompagna un cognome noto
            known[f"nome_{i}"] = first
            known[f"cognome_{i}"] = surname
    location = basics.get("location") or {}
    for key, value in (("email", basics.get("email")), ("telefono", basics.get("phone")),
                       ("indirizzo", location.get("address")), ("email_cand", contacts.get("email")),
                       ("telefono_cand", contacts.get("phone")), ("citta", location.get("city")),
                       ("cap", location.get("postalCode")), ("provincia", location.get("region"))):
        if value and isinstance(value, str):
            known[key] = value
    known |= _birth_forms(basics.get("birthDate"))
    if (url := basics.get("url")) and isinstance(url, str):  # gli altri profili li riconosce la forma (recognizers)
        known["url"] = url
        known["url_breve"] = _URL_HEAD.sub("", url).rstrip("/")  # «linkedin.com/in/…» scritto senza https
    known |= _albo_forms((profile.sheet or {}).get("albi"))
    return known


def _albo_forms(albi: Any) -> dict[str, str]:
    """Seconda difesa per gli albi (T9; la prima è `CLOUD_EXCLUDED_BASICS`): il numero d'iscrizione e il nome con la
    provincia. Il nome da solo no («iscrizione all'Albo dei …» è anche il testo dei bandi), né la cittadinanza."""
    forms: dict[str, str] = {}
    for i, albo in enumerate(a for a in albi or [] if isinstance(a, dict)):
        nome, provincia, numero = (str(albo.get(k) or "").strip() for k in ("nome", "provincia", "numero"))
        if numero and (len(numero) >= 4 or any(c.isalpha() for c in numero)):
            forms[f"albo_numero_{i}"] = numero
        elif numero:  # «412» da solo è una cifra qualunque: solo scritto come numero d'iscrizione
            forms[f"albo_numero_{i}"] = f"n. {numero}"
            forms[f"albo_numero_unito_{i}"] = f"n.{numero}"
            for j, mark in enumerate(("n°", "nº", "nr.", "numero")):  # le altre sigle di «numero» nei testi
                forms[f"albo_numero_{j}_{i}"] = f"{mark} {numero}"
                forms[f"albo_numero_unito_{j}_{i}"] = f"{mark}{numero}"
        if nome and provincia:
            forms[f"albo_provincia_{i}"] = f"{nome} di {provincia}"
            forms[f"albo_provincia_della_{i}"] = f"{nome} della provincia di {provincia}"
            forms[f"albo_provincia_parentesi_{i}"] = f"{nome} ({provincia})"
    return forms


_MONTHS = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
           "novembre", "dicembre")
_URL_HEAD = re.compile(r"^\s*(?:https?://)?(?:www\.)?", re.I)
_BIRTH_PARSE = (re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})"), re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})"))


def _birth_forms(raw: Any) -> dict[str, str]:
    """Data di nascita nei formati in cui si scrive: ISO, gg/mm/aaaa, gg-mm-aaaa, gg.mm.aaaa, senza zeri, con l'anno
    a 2 cifre e con il mese in lettere («3 aprile 1987»)."""
    if not raw or not isinstance(raw, str):
        return {}
    iso, dmy = (p.match(raw.strip()) for p in _BIRTH_PARSE)
    if not (iso or dmy):
        return {"nascita": raw}
    y, m, d = iso.groups() if iso else dmy.groups()[::-1]  # type: ignore[union-attr]
    dd, mm = d.zfill(2), m.zfill(2)
    if not 1 <= int(m) <= 12:
        return {"nascita": raw}
    month, yy = _MONTHS[int(m) - 1], y[2:]
    forms = {"nascita_iso": f"{y}-{mm}-{dd}", "nascita_barra": f"{dd}/{mm}/{y}", "nascita_trattino": f"{dd}-{mm}-{y}",
             "nascita_punto": f"{dd}.{mm}.{y}", "nascita_breve": f"{int(d)}/{int(m)}/{y}",
             "nascita_lettere": f"{int(d)} {month} {y}", "nascita_lettere0": f"{dd} {month} {y}",
             "nascita_barra2": f"{dd}/{mm}/{yy}", "nascita_trattino2": f"{dd}-{mm}-{yy}",
             "nascita_punto2": f"{dd}.{mm}.{yy}", "nascita_breve2": f"{int(d)}/{int(m)}/{yy}"}
    unique: dict[str, str] = {}
    for key, value in forms.items():  # «03/04/1987» e «3/4/1987» coincidono solo se giorno e mese hanno 2 cifre
        if value not in unique.values():
            unique[key] = value
    return unique


def _strings(value: Any, fn: Callable[[str], str]) -> Any:
    """`fn` su ogni stringa di un payload (dizionari e liste annidati), il resto com'è."""
    if isinstance(value, str):
        return fn(value)
    if isinstance(value, dict):
        return {k: _strings(v, fn) for k, v in value.items()}
    if isinstance(value, list):
        return [_strings(v, fn) for v in value]
    return value


def _mask(value: Any, pii: PiiMap, known: dict[str, str]) -> Any:
    return _strings(value, lambda text: pseudonymize(text, pii, known))


def _unmask(value: Any, pii: PiiMap) -> Any:
    return _strings(value, lambda text: restore(text, pii))


def _invalid_reason(exc: Exception) -> str:
    """Motivo dell'output non valido senza il contenuto della risposta (che può avere dati personali)."""
    if isinstance(exc, jsonschema.ValidationError):
        where = "/".join(str(p) for p in exc.absolute_path) or "radice"
        return f"schema non rispettato ({exc.validator}) in «{where}»"
    return "risposta non in formato JSON"


def acting_user(session: Session, profile_id: uuid.UUID, actor_id: uuid.UUID | None = None) -> uuid.UUID | None:
    """Chi agisce: l'utente indicato o quello della richiesta in corso; solo in background (nessuna richiesta)
    il proprietario del profilo. Un superuser sul profilo di un altro resta sé stesso."""
    return actor_id or actor() or subscription.profile_owner(session, profile_id)


@dataclass
class _Plan:
    """Che cosa serve al giro dei modelli, deciso prima della prima chiamata."""
    spec: RoleSpec
    chain: list[tuple[ProviderConnection, str]]
    foreign: bool
    fallback: str
    missing: bool
    reasons: list[str]
    no_top: list[str]
    known: Any
    system: str
    rules: list[str]
    schema_note: str
    text_only_note: str
    asked: tuple[str, str] | None = None  # (cosa chiedere, a chi) del primo modello che vuole una conferma
    called: bool = False  # almeno una chiamata partita: la sua riga d'errore c'è già nel monitor


@dataclass
class _Turn:
    """Un modello della catena pronto a rispondere."""
    conn: ProviderConnection
    model: str
    provider: Provider
    index: int
    system: str
    sent: dict[str, Any]
    messages: list[dict[str, Any]]


_FAILED = object()  # il modello non ha dato una risposta valida


def _plan(session: Session, role: str, roles_dir: Path | None, profile_id: uuid.UUID, level: str | None,
          actor_id: uuid.UUID | None, local_models_only: bool, no_default_local: bool,
          subscription_level: str | None, skills: list[str] | None,
          known_extra: dict[str, str] | None = None) -> _Plan:
    spec = roles_mod.load_role(role, roles_dir or ROLES_DIR)
    user_id = acting_user(session, profile_id, actor_id)
    full = model_chain(session, spec, level, user_id, no_default_local, subscription_level)
    held = first_choice.held_on_pc(session, spec.name)
    chain = _on_pc(full) if local_models_only or held else full
    if full and not chain:  # c'erano solo modelli in cloud
        monitor.emit_once(AiNotRunEvent, role=spec.name, reason="serve_pc")
        raise AllModelsFailed([first_choice.choose_first(spec.name) if held
                               else "Serve un modello AI sul PC (es. Ollama) per questa lettura"])
    setting = effective_setting(session, spec.name, user_id)
    foreign = setting is None and foreign_subscription(session, session.get(RoleSetting, spec.name), user_id)
    fallback, missing = reserve.fallback_of(setting), chosen_missing(session, setting, user_id)
    # chiave del modello scelto eliminata: tutta la catena è riserva e lo si dice
    reasons: list[str] = ["la chiave scelta per questo ruolo non c'è più"] if missing else []
    # in automatico un Opus collegato è stato lasciato fuori: se non risponde nessuno, lo si dice. Non se Opus è la
    # scelta fissa (è in catena) né se la riserva del ruolo esclude comunque il cloud
    fixed_top = bool(setting and setting.mode == "fisso" and not missing
                     and (info := model_info(setting.model or "")) and info.top)
    left_out = _unattended.get() and not fixed_top and fallback == reserve.DEFAULT
    no_top = [NO_TOP_MODEL] if left_out and _has_top(session, spec.name, user_id) else []
    if not chain:
        stop = reserve.stop_reasons(fallback, chain, _local_link, chosen_missing=missing) if missing else []
        monitor.emit_once(AiNotRunEvent, role=spec.name, reason="chiave_mancante" if missing else "nessun_modello")
        raise AllModelsFailed(reasons + stop + no_top or ["Nessun provider AI collegato: aggiungine uno in Impostazioni"])
    known = known_values(session, profile_id) | (known_extra or {})  # più i nomi di terzi della chiamata
    system = spec.system_prompt + "".join(f"\n\n{spec.skills[s]}" for s in (skills or []) if s in spec.skills)
    rules = agent_errors.active_rules(session, spec.name)  # in fondo: le regole di sicurezza prevalgono
    schema_note = "\n\nRispondi SOLO con un oggetto JSON conforme a questo schema:\n" + json.dumps(spec.output_schema)
    text_only_note = f"\n\n{spec.skills['solo_testo']}" if "solo_testo" in spec.skills and "solo_testo" not in (
        skills or []) else ""
    return _Plan(spec, chain, foreign, fallback, missing, reasons, no_top, known, system, rules, schema_note,
                 text_only_note)


def _gate(session: Session, profile_id: uuid.UUID, plan: _Plan, conn: ProviderConnection, model: str, data: Data,
          kinds: frozenset[str], remembered_image: bool, images: list[bytes] | None,
          ) -> tuple[Provider, Route, list[bytes] | None] | None:
    """Il collegamento può ricevere il dato (tetto di spesa, adattatore, politica, immagini)? Se no, None: il motivo
    è già annotato."""
    name = plan.spec.name
    budget = conn.monthly_budget_eur
    spent = _month_spend(session, conn.id) if budget is not None else 0.0
    if budget is not None and spent >= budget * 0.8:
        state = "esaurito" if spent >= budget else "all'80%"
        _alert(session, profile_id, "tetto_spesa", f"Budget del mese {state}: {conn.label}")
    if budget is not None and spent >= budget:
        plan.reasons.append(f"{conn.label}: budget mensile esaurito")
        monitor.emit(AiSkipEvent, role=name, model=model, reason="budget")
        return None
    try:
        provider = provider_factory(conn)
    except Exception as exc:
        plan.reasons.append(f"{conn.label}: {friendly(exc, ours=True)}")
        monitor.emit(AiSkipEvent, role=name, model=model, reason="non_avviabile")
        return None
    policy = _route(conn, provider, data, kinds, remembered_image)
    if policy.verdict in (Verdict.NEVER, Verdict.ASK):
        if policy.ask:
            plan.asked = plan.asked or (policy.ask, conn.label)
            plan.reasons.append(f"serve la tua conferma per mandare {ASK_WHAT[policy.ask]} a {conn.label}")
        else:
            plan.reasons.append(f"{conn.label}: questi dati non vanno all'AI")
        monitor.emit(AiSkipEvent, role=name, model=model, reason="conferma" if policy.ask else "privacy")
        return None
    sent_images = images if policy.verdict is Verdict.SEND else None  # SEND_TEXT_ONLY: l'immagine resta qui
    if sent_images and not _reads_images(provider, model):
        plan.reasons.append(f"{conn.label}/{model}: non legge le immagini")
        monitor.emit(AiSkipEvent, role=name, model=model, reason="immagini")
        return None
    return provider, policy, sent_images


def _prepare(plan: _Plan, conn: ProviderConnection, model: str, provider: Provider, policy: Route, data: Data,
             payload: dict[str, Any], images: list[bytes] | None, sent_images: list[bytes] | None,
             ) -> tuple[Any, PiiMap, bool, dict[str, Any], str] | None:
    """Contenuto pseudonimizzato (se serve), riga di monitor e system prompt per questo modello; None se non resta
    nulla da leggere."""
    masked = policy.pseudonymize or not provider.is_local
    pii = PiiMap()
    # identità al cloud: righe MRZ e valori dei campi personali (cognome, nascita, numero…) tolti
    source = _strings(payload, strip_identity) if masked and data in IDENTITY else payload
    # al cloud: via le chiavi di `CLOUD_EXCLUDED_BASICS` (nascita, cittadinanza, albi, indirizzo…) prima della maschera
    source = drop_excluded(source) if masked else source
    if images and not sent_images and not str(source.get("testo_ocr", "-")).strip():  # dopo i tagli: nulla resta
        plan.reasons.append(f"{conn.label}: dal testo non si legge nulla, serve l'immagine")
        return None
    content = _mask(source, pii, plan.known) if masked else payload
    sent = {"cloud": not provider.is_local, "destination": conn.label[:80], "pii_count": len(pii.data),
            "subject": "testo e immagine" if sent_images else "testo"}
    learned = [pseudonymize(r, pii, plan.known) for r in plan.rules] if masked else plan.rules
    system = plan.system + (plan.text_only_note if images and not sent_images else "") + rules_block(learned) \
        + plan.schema_note
    if is_nuextract(model):  # NuExtract non segue un system lungo né le procedure (`skills`) dei modelli di
        # chat: riceve le istruzioni brevi del ruolo e, come tutti, le regole apprese (sicurezza)
        system = plan.spec.skills.get("nuextract", "") + rules_block(learned)
    return content, pii, masked, sent, system


def _provider_failed(session: Session, profile_id: uuid.UUID, plan: _Plan, turn: _Turn, exc: ProviderError,
                     row: Any) -> None:
    row.update(outcome="errore", failure=monitor.failure_of(exc))
    plan.reasons.append(f"{turn.conn.label}/{turn.model}: {exc}")
    if exc.kind == "auth":
        _alert(session, profile_id, "chiave", f"Chiave non valida: {turn.conn.label}", str(exc)[:300])
    if exc.kind == "timeout":  # modello sul PC muto: lo si dice, invece di un'attesa senza esito
        _alert(session, profile_id, "modello_muto", "Il modello sul PC non risponde",
               f"{turn.model}: {exc}. In Impostazioni → AI si può scegliere un modello più piccolo.",
               link="/settings/ai")
    _record(session, plan.spec.name, turn.model, turn.conn.id, 0, 0, ok=False, error=str(exc), profile_id=profile_id,
            sent=turn.sent)


def _converse(session: Session, profile_id: uuid.UUID, plan: _Plan, turn: _Turn,
              done: Callable[[Any], Any]) -> Any:
    """Dialoga con un modello (ritenta una volta per troncatura e una per output non valido). Dà `done(risultato)`
    o `_FAILED`, con i motivi già in `plan.reasons`."""
    spec, conn, model, messages = plan.spec, turn.conn, turn.model, turn.messages
    limit, attempt, invalid, tries = spec.max_tokens, 0, "", 0
    plan.called = True
    while attempt < 2:  # al massimo: 1 nuovo tentativo per troncatura + 1 per output non valido
        tries += 1
        # monitor: una riga per tentativo, con il provider (id) e mai il nome del collegamento
        with monitor.track(AiEvent, role=spec.name, provider=conn.provider, model=model, local=turn.provider.is_local,
                           attempt=tries, reserve=turn.index + plan.missing > 0) as row:
            try:
                completion = turn.provider.complete(messages, model=model, system=turn.system,
                                                    json_schema=spec.output_schema, max_tokens=limit)
            except ProviderError as exc:
                _provider_failed(session, profile_id, plan, turn, exc, row)
                break
            u = completion.usage
            row.update(input_tokens=u.input_tokens, output_tokens=u.output_tokens,
                       cache_tokens=u.cache_read_tokens + u.cache_write_tokens)
            cost = 0.0 if subscription.is_subscription(conn) else _cost(  # abbonamento: costo 0
                model, u.input_tokens, u.output_tokens, u.cache_write_tokens, u.cache_read_tokens)
            if completion.truncated:
                row.update(outcome="errore", failure=_TRUNCATED)
                _record(session, spec.name, model, conn.id, u.prompt_tokens, u.output_tokens, usage=u, ok=False,
                        error=f"Risposta troncata a {limit} token", cost=cost, profile_id=profile_id, sent=turn.sent)
                if limit >= min(spec.max_tokens * 2, MAX_TOKENS_CAP):
                    raise ResponseTruncated(limit)
                limit = min(limit * 2, MAX_TOKENS_CAP)
                continue
            if completion.adjusted:  # voci tolte dall'adattatore per rispettare lo schema: solo i conteggi
                agent_errors.record(session, spec.name, "output_adattato", f"{model}: {completion.adjusted}")
            try:
                result = extract_json(completion.text)
                jsonschema.validate(result, spec.output_schema)
            except (ValueError, jsonschema.ValidationError) as exc:
                row.update(outcome="errore", failure=Failure(  # nome della classe già controllato
                    category="risposta_non_valida", error_class=monitor.failure_of(exc).error_class))
                _record(session, spec.name, model, conn.id, u.prompt_tokens, u.output_tokens, usage=u, ok=False,
                        error=str(exc)[:500], cost=cost, profile_id=profile_id, sent=turn.sent)
                attempt += 2 if is_nuextract(model) else 1  # NuExtract non conversa: niente «Correggi», riserva
                invalid = _invalid_reason(exc)
                if attempt < 2:
                    messages += [{"role": "assistant", "content": completion.text},
                                 {"role": "user", "content": f"Output non valido: {str(exc)[:300]}. Correggi."}]
                    continue
                agent_errors.record(session, spec.name, "output_fallito", f"{model}: {invalid}")
                plan.reasons.append(f"{conn.label}/{model}: output non valido")
                break
            _record(session, spec.name, model, conn.id, u.prompt_tokens, u.output_tokens, usage=u, ok=True, cost=cost,
                    profile_id=profile_id, sent=turn.sent)
            if attempt:  # corretto al secondo tentativo
                agent_errors.record(session, spec.name, "output_non_valido", f"{model}: {invalid}")
            return done(result)
    return _FAILED


def _finish(session: Session, plan: _Plan, turn: _Turn, pii: PiiMap, masked: bool, sent_images: list[bytes] | None,
            used: dict[str, Any] | None, result: Any) -> Any:
    """Risposta riuscita: segna la riserva, dice chi ha risposto, rimette i dati veri."""
    if not plan.foreign:  # la riserva è del proprietario dell'abbonamento, non di chi non lo usa
        reserve.mark(session, plan.spec.name, turn.model, turn.index + plan.missing, plan.reasons)
    if used is not None:
        used.update(provider=turn.conn.label, local=not masked, image=bool(sent_images))
    return _unmask(result, pii) if masked else result
def run_role(role: str, payload: dict, *, profile_id: uuid.UUID, session: Session,
             skills: list[str] | None = None, roles_dir: Path | None = None, level: str | None = None,
             actor_id: uuid.UUID | None = None, local_models_only: bool = False,
             images: list[bytes] | None = None, data: Data | None = None, consents: tuple[Consent, ...] = (),
             document_id: uuid.UUID | None = None, remembered_image: bool = False, used: dict[str, Any] | None = None,
             no_default_local: bool = False, subscription_level: str | None = None,
             known_extra: dict[str, str] | None = None) -> dict:
    """Ogni modello della catena riceve il dato solo se la politica `privacy.destination.route` lo permette.
    `data`: che cosa si manda (vuoto = testo personale; con `images` va detto, o `ValueError` prima di ogni
    chiamata); `consents`: conferme dell'utente, valide solo quelle di `document_id`; `remembered_image`:
    «immagine, sempre per questo documento». `used`: se passato, a lavoro riuscito dice chi ha risposto
    (`provider`, `local`) e se l'immagine è partita (`image`), per l'etichetta «Letto con…». `local_models_only`: solo modelli sul PC per una ragione tecnica, non
    di privacy (le finestre di NuExtract, `extract_ai._read_local`; un test AST vieta ogni altro chiamante).
    Senza la scelta iniziale il Lettore di foto resta sul PC da sé (`role_chain`).
    `level` forza il livello di qualità per questa chiamata (es. «economico» per i controlli di forma);
    `subscription_level` lo fa solo con l'abbonamento (`recommend`). `known_extra`: valori da mascherare in più per
    questa chiamata (il nome di un contatto della rubrica), oltre a quelli del profilo.
    `actor_id`: chi agisce (vuoto = l'utente della richiesta, o in background il proprietario del profilo)."""
    images = images or None  # `images=[]` vale nessuna immagine
    if images and data not in IMAGES:  # chi dimentica `data=` non manda mai un'immagine al cloud
        raise ValueError("Con le immagini serve il tipo di dato (immagine pubblica, personale o d'identità)")
    data = data or Data.PERSONAL_TEXT
    kinds = frozenset(c.kind for c in consents if document_id is not None and c.document_id == document_id)
    remembered_image = remembered_image and document_id is not None  # il ricordo è sempre di un documento
    plan = _plan(session, role, roles_dir, profile_id, level, actor_id, local_models_only, no_default_local,
                 subscription_level, skills, known_extra)
    for index, (conn, model) in enumerate(plan.chain):
        gate = _gate(session, profile_id, plan, conn, model, data, kinds, remembered_image, images)
        if gate is None:
            continue
        provider, policy, sent_images = gate
        prepared = _prepare(plan, conn, model, provider, policy, data, payload, images, sent_images)
        if prepared is None:
            continue
        content, pii, masked, sent, system = prepared
        turn = _Turn(conn, model, provider, index, system, sent, [_user_message(content, sent_images)])
        done = functools.partial(_finish, session, plan, turn, pii, masked, sent_images, used)
        result = _converse(session, profile_id, plan, turn, done)
        if result is not _FAILED:
            return result  # type: ignore[no-any-return]
    failure = plan.reasons + reserve.stop_reasons(plan.fallback, plan.chain, _local_link,
                                                  chosen_missing=plan.missing) + plan.no_top
    if not plan.called and not plan.asked:  # ogni modello saltato (non per la sola conferma): senza riga sembrerebbe riuscito
        monitor.emit_once(AiNotRunEvent, role=plan.spec.name, reason="tutti_saltati")
    if plan.asked:  # nessun modello ha risposto e uno avrebbe potuto con la conferma dell'utente
        first = f"serve la tua conferma per mandare {ASK_WHAT[plan.asked[0]]} a {plan.asked[1]}"
        raise ConsentRequired(plan.asked[0], plan.asked[1], [first, *(r for r in failure if r != first)])
    raise AllModelsFailed(failure)


def _record(session: Session, role: str, model: str, conn_id: uuid.UUID, tin: int, tout: int, *,
            ok: bool, error: str | None = None, cost: float = 0.0, profile_id: uuid.UUID | None = None,
            usage: Usage | None = None, sent: dict[str, Any] | None = None) -> None:
    session.add(AiCall(role=role, model=model, connection_id=conn_id, profile_id=profile_id, input_tokens=tin,
                       output_tokens=tout, cost_eur=cost, ok=ok, error=scrub(error) if error else error, auto=_automatic.get(),
                       cache_read_tokens=usage.cache_read_tokens if usage else 0,
                       cache_write_tokens=usage.cache_write_tokens if usage else 0, **(sent or {})))
    session.commit()
