# Blocco dei media per tipo di risorsa: idea di Crawlee (`block_requests`, Apache-2.0), riscritta con `page.route`.
# Forma del record di rete e tetto sui corpi letti: idea di Crawl4AI (Apache-2.0), che però legge tutto senza tetto.
"""Lettura di una pagina col browser (spec js-formati §4): una sola sessione di Chromium dà il DOM finale, le risposte
JSON che la pagina fa da sé (GET e POST, lette lì dentro e mai ripetute fuori) e lo stato JavaScript.

Le regole della lettura statica valgono anche qui: portali esclusi e rete di casa (`webpolicy`), robots.txt e ritmo
per dominio su ogni navigazione della pagina principale, tetto di byte per risposta e per pagina controllato prima di
leggere il corpo, immagini, video e caratteri non scaricati, tempo massimo per pagina, user agent onesto. Una pagina
di verifica anti-bot ferma la lettura (mai stealth né captcha). Le pagine rese contano nel tetto del giro
(`limits.rendered_pages_per_run`): oltre, la fonte aspetta il giro dopo."""

import json
import time
import urllib.robotparser
from dataclasses import dataclass, field
from typing import Any

import httpx

from searchjob.jobs import (
    antibot,
    embedded_json,
    endpoint_probe,
    limits,
    manual,
    webpolicy,
)
from searchjob.jobs.endpoint_probe import Captured
from searchjob.jobs.limits import Limits
from searchjob.jobs.sources.base import RawJob, SourceDeferred

SERVE_JS = "serve_js"  # chiave della `Source.config`: la pagina statica è vuota, si riempie solo con JavaScript
# scritti qui e non letti da `webpolicy` all'import: webpolicy → dedup → sources → recipe_page → questo modulo
RESPONSE_MAX = 10 * 1024 * 1024  # byte di una risposta JSON letta (come `webpolicy.MAX_BYTES`)
PAGE_MAX = 2 * RESPONSE_MAX  # byte di tutte le risposte lette di una pagina
STATE_MAX = embedded_json.MAX_SCRIPT  # caratteri di uno stato JavaScript
HTML_MAX = RESPONSE_MAX  # caratteri del DOM finale
GOTO_MS = 30_000
# gzip e deflate senza misura del browser: rapporto realistico per decidere se leggere (JSON ~5-20×; il massimo
# teorico 1032× scarterebbe ogni API su un altro sito oltre 10 KB compressi); il corpo si controlla poi dopo la lettura
GZIP_RATIO = 100
_SIZES_JS = "() => performance.getEntriesByType('resource').map(e => [e.name, e.decodedBodySize])"
MAX_REDIRECTS = 5
PAGE_SECONDS = 45.0  # tempo massimo per pagina, attesa della rete compresa
STATE_NAMES = ("__NUXT__", "__NEXT_DATA__", "__INITIAL_STATE__", "__APOLLO_STATE__", "__PRELOADED_STATE__")
_STATE_JS = """([names, max]) => {
  const out = {};
  for (const name of names) {
    try {
      const value = window[name];
      if (value === undefined || value === null) continue;
      const text = typeof value === "string" ? value : JSON.stringify(value);
      if (text && text.length <= max) out[name] = text;
    } catch (e) {}
  }
  return out;
}"""
PROTECTED = ("Sito protetto da una verifica anti-bot ({}): non si legge, usa i suoi avvisi email o aggiungi gli "
             "annunci a mano")
TOO_SLOW = "La pagina non si è caricata col browser entro il tempo massimo"
NOT_OPENED = "La pagina non si apre col browser"
NO_BROWSER = "Il browser per leggere le pagine non si avvia: riavvia SearchJob, che lo installa di nuovo"


@dataclass
class Rendered:
    html: str = ""
    json_responses: list[Captured] = field(default_factory=list)
    status: int | None = None
    reason: str = ""  # vuoto se la pagina è stata letta; altrimenti perché no (protetta, troppo lenta...)
    state: dict[str, str] = field(default_factory=dict)  # stato JavaScript della pagina, come testo JSON


class RenderFailed(ValueError):
    """Il browser non ha letto la pagina (protetta, troppo lenta, irraggiungibile): il motivo è già per l'utente."""


Robots = dict[str, urllib.robotparser.RobotFileParser]


def render_page(url: str, lim: Limits | None = None, *, client: httpx.Client | None = None,
                robots: Robots | None = None) -> Rendered:
    """Pagina letta con Chromium. Un solo browser, chiuso alla fine. `client` e `robots`: quelli della fonte (robots.txt
    letto una volta per sito). Solleva `PermissionError` (portale escluso, `RobotsDisallowed`) e `SourceDeferred` (tetto
    del giro pieno) prima di aprire il browser."""
    if webpolicy.never_read(url, lim):
        raise PermissionError("Questo sito non si legge in automatico (portale escluso o aggregatore): "
                              "incolla il testo dell'annuncio")
    if not limits.render_room():
        raise SourceDeferred(limits.refuse_render())
    owned = client is None
    client = client or httpx.Client(timeout=20, headers={"User-Agent": manual.USER_AGENT})
    cache: Robots = robots if robots is not None else {}
    try:
        respect = lim.respect_robots if lim is not None else True
        if respect and not manual.robots_for(url, client, cache).can_fetch(manual.USER_AGENT, url):
            raise manual.RobotsDisallowed(url)  # prima di aprire il browser
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright

        from searchjob.core.browser import launch_chromium, new_page

        with sync_playwright() as p:
            try:
                chromium = launch_chromium(p)
            except PlaywrightError:
                return Rendered(reason=NO_BROWSER)
            try:
                limits.use_rendered_page()
                return _render(new_page(chromium), url, lim, client, cache)
            except PlaywrightError:  # pagina chiusa o andata in crash a metà: l'errore resta su questa pagina
                return Rendered(reason=NOT_OPENED)
            finally:
                chromium.close()
    finally:
        if owned:
            client.close()


def _render(page: Any, url: str, lim: Limits | None, client: httpx.Client, robots: Robots) -> Rendered:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import TimeoutError as PlaywrightTimeout

    from searchjob.jobs.sources import (
        jsonld,  # limitatore per dominio, lo stesso della lettura statica
    )

    started, first = time.monotonic(), webpolicy.host(url)
    respect = lim.respect_robots if lim is not None else True
    refused: list[str] = []
    hops: list[str] = []  # redirect della navigazione in corso: si riparte da lì (ogni passo ripassa dal filtro)

    def before_navigation(target: str) -> bool:
        redirected = webpolicy.host(target) != first
        if respect and not manual.robots_for(target, client, robots, redirected=redirected).can_fetch(
                manual.USER_AGENT, target):
            refused.append(target)
            return False
        jsonld.limiter.wait(target)
        return True

    page.set_default_timeout(PAGE_SECONDS * 1000)
    page.set_extra_http_headers({"User-Agent": manual.USER_AGENT})
    webpolicy.guard_requests(page, url, block_media=True, before_navigation=before_navigation,
                             on_redirect=hops.append)
    responses: list[Any] = []
    page.on("response", lambda response: responses.append(response))  # Playwright non accetta un metodo builtin

    def left_ms() -> float:
        return (PAGE_SECONDS - (time.monotonic() - started)) * 1000

    def navigate(target: str) -> Any:
        """Segue i redirect un passo alla volta (ognuno ripassa dal filtro) dentro il tempo della pagina: la risposta
        finale, o `Rendered` col motivo per cui la pagina non si legge."""
        for _hop in range(MAX_REDIRECTS + 1):
            hops.clear()
            if left_ms() <= 0:
                return Rendered(reason=TOO_SLOW)
            try:
                main = page.goto(target, wait_until="domcontentloaded", timeout=min(GOTO_MS, left_ms()))
            except PlaywrightError as exc:
                if refused:
                    raise manual.RobotsDisallowed(refused[0]) from None
                slow = isinstance(exc, PlaywrightTimeout) or "Timeout" in str(exc)
                return Rendered(reason=TOO_SLOW if slow else NOT_OPENED)
            if not hops:
                return main
            if webpolicy.never_read(hops[-1], lim):
                raise webpolicy.ForbiddenRedirect("Redirect verso un sito che SearchJob non legge")
            target = hops[-1]
        return Rendered(reason="La pagina rimanda ad altre pagine troppe volte")

    def settle() -> None:
        if (left := left_ms()) > 0:
            try:
                page.wait_for_load_state("networkidle", timeout=left)
            except PlaywrightError:
                pass  # una pagina che non smette mai di chiedere dati si legge com'è

    main = navigate(url)
    if isinstance(main, Rendered):
        return main
    settle()
    if hops:  # dopo il caricamento la pagina è andata altrove con un redirect: si segue, passo per passo
        main = navigate(hops[-1])
        if isinstance(main, Rendered):
            return main
        settle()
    if refused:  # dopo il caricamento la pagina è andata verso un indirizzo vietato da robots.txt
        raise manual.RobotsDisallowed(refused[0])
    status = main.status if main is not None else None
    html = page.content()[:HTML_MAX]
    blocked, why = antibot.is_blocked(status, html, dict(main.headers) if main is not None else {})
    if blocked:
        return Rendered(status=status, reason=PROTECTED.format(why))
    return Rendered(html, _read_json(responses, PlaywrightError, _decoded_sizes(page, PlaywrightError)), status, "",
                    _state(page, PlaywrightError))


def _declared(headers: dict[str, str]) -> int | None:
    try:
        return int(headers["content-length"])
    except (KeyError, ValueError):
        return None


def _decoded_sizes(page: Any, error: type[Exception]) -> dict[str, int]:
    """Byte decompressi delle risposte secondo il browser (Resource Timing): 0 = non noti (altro sito senza
    `Timing-Allow-Origin`)."""
    try:
        entries = page.evaluate(_SIZES_JS)
    except error:
        return {}
    sizes: dict[str, int] = {}
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, list) and len(entry) == 2 and isinstance(entry[0], str) and isinstance(entry[1], int):
            sizes[entry[0]] = max(sizes.get(entry[0], 0), entry[1])
    return sizes


def _size(response: Any, headers: dict[str, str], decoded: dict[str, int]) -> int | None:
    """Byte del corpo decompresso prima di leggerlo, o None se non si possono sapere. Con `Content-Encoding` il
    `content-length` è la dimensione compressa: vale quella del browser; senza, gzip e deflate si stimano con
    `GZIP_RATIO` (il corpo letto si controlla comunque dopo); brotli, zstd, codifiche doppie e dimensione compressa
    ignota non si leggono."""
    if known := decoded.get(response.url):
        return known
    encoded = _declared(headers)
    if encoded is None:
        encoded = int(response.request.sizes().get("responseBodySize") or 0)  # come ricevuta dal browser
    codings = [c for c in (p.strip().lower() for p in headers.get("content-encoding", "").split(",")) if c
               and c != "identity"]
    if not codings:
        return encoded
    if encoded <= 0:
        return None  # compressa e senza dimensione: ignota
    if len(codings) == 1 and codings[0] in ("gzip", "x-gzip", "deflate"):
        return encoded * GZIP_RATIO
    return None


def _read_json(responses: list[Any], error: type[Exception], decoded: dict[str, int]) -> list[Captured]:
    """Corpi JSON delle risposte, dentro la sessione: tipo e dimensione decompressa (`_size`) si controllano prima di
    `body()`. Un corpo più lungo del previsto si scarta."""
    out: list[Captured] = []
    total = 0
    for response in responses:
        try:
            headers = {k.lower(): v for k, v in response.headers.items()}
            content_type = headers.get("content-type", "")
            if "json" not in content_type.lower():
                continue
            size = _size(response, headers, decoded)
            if size is None or size > RESPONSE_MAX or total + size > PAGE_MAX:
                continue
            body = response.body()
            if len(body) > RESPONSE_MAX or total + len(body) > PAGE_MAX:
                continue
            total += len(body)
            request = response.request
            out.append(Captured(response.url, request.method, response.status, content_type,
                                dict(request.all_headers()), body.decode("utf-8", "replace")))
        except error:  # risposta senza corpo (redirect) o pagina chiusa: si salta
            continue
    return out


def _state(page: Any, error: type[Exception]) -> dict[str, str]:
    """`window.__NUXT__`, `__NEXT_DATA__` & co. come testo JSON, con un tetto di lunghezza (anche Nuxt 2)."""
    try:
        found = page.evaluate(_STATE_JS, [list(STATE_NAMES), STATE_MAX])
    except error:
        return {}
    if not isinstance(found, dict):
        return {}
    return {k: v for k, v in found.items() if isinstance(k, str) and isinstance(v, str) and len(v) <= STATE_MAX}


def jobs(rendered: Rendered, page_url: str, kind: str, company: str | None = None) -> list[RawJob]:
    """Annunci già nei dati della pagina, senza AI: stato JavaScript, JSON incorporato e risposte intercettate
    (senza credenziali dell'utente), con i campi di `public_endpoint`. I doppioni li unisce poi `jobs.dedup`."""
    data: list[Any] = []
    for text in rendered.state.values():
        try:
            data.append(json.loads(text))
        except (ValueError, RecursionError):
            continue
    data += embedded_json.extract(rendered.html)
    data += endpoint_probe.public_data(rendered.json_responses, rendered.html)
    return endpoint_probe.raw_jobs(embedded_json.unique_postings(data), page_url, kind, company)


def read_page(url: str, lim: Limits | None, kind: str, *, client: httpx.Client | None = None,
              robots: Robots | None = None, company: str | None = None) -> tuple[str, list[RawJob]]:
    """HTML della pagina resa e annunci già nei suoi dati; `RenderFailed` se il browser non l'ha letta."""
    rendered = render_page(url, lim, client=client, robots=robots)
    if rendered.reason:
        raise RenderFailed(rendered.reason)
    return rendered.html, jobs(rendered, url, kind, company)
