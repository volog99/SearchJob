# Blocco dei media per tipo di risorsa: idea di Crawlee (`block_requests`, Apache-2.0), riscritta con `page.route`.
# Forma del record di rete e tetto sui corpi letti: idea di Crawl4AI (Apache-2.0), che però legge tutto senza tetto.
# Scorrimento (J4): adattato da crawlee-python, src/crawlee/crawlers/_playwright/_utils.py `infinite_scroll`
# (Apache-2.0, © Apify, commit 080a7fc): rotellina di quanto è alta la pagina e richieste `xhr`/`fetch` contate dopo
# ogni passo, finito quando non ne arrivano di nuove. Differenze: tetto di passi (10, come `max_scroll_steps` di
# Crawl4AI) e scadenza della pagina, ritmo per dominio a ogni passo, «carica altri» col ruolo del pulsante.
"""Lettura di una pagina col browser (spec js-formati §4): una sola sessione di Chromium dà il DOM finale, le risposte
JSON che la pagina fa da sé (GET e POST, lette lì dentro e mai ripetute fuori) e lo stato JavaScript.

Le regole della lettura statica valgono anche qui: portali esclusi e rete di casa (`webpolicy`), robots.txt e ritmo
per dominio su ogni navigazione della pagina principale, tetto di byte per risposta e per pagina controllato prima di
leggere il corpo, immagini, video e caratteri non scaricati, tempo massimo per pagina, user agent onesto. Una pagina
di verifica anti-bot ferma la lettura (mai stealth né captcha). Le pagine rese contano nel tetto del giro
(`limits.rendered_pages_per_run`): oltre, la fonte aspetta il giro dopo."""

import json
import re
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
MORE_STEPS = 10  # passi di «carica altri» e scorrimento per pagina (come `max_scroll_steps` di Crawl4AI)
QUIET_SECONDS = 1.0  # dopo un passo: tanto tempo senza richieste nuove = caricamento finito
STEP_SECONDS = 4.0  # attesa massima dopo un passo (Crawlee: quattro controlli da un secondo)
LOAD_MORE = re.compile(r"\b(?:(?:carica|mostra|vedi|visualizza)\s+(?:altr[eio]|di\s+più|ancora)|load\s+more|"
                       r"show\s+more|more\s+(?:jobs|results|positions))\b", re.I)
# segno messo sulla pagina prima dei passi: se sparisce, un passo ha aperto un'altra pagina (anche una d'errore)
_MARK_JS = "() => { window.__searchjobKeep = true; return true; }"
_MEASURE_JS = ("() => [window.__searchjobKeep === true, document.querySelectorAll('a[href]').length, "
               "document.documentElement.scrollHeight, window.innerHeight, window.scrollY]")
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
        respect = lim.respect_robots if lim is not None else manual.respects_robots()
        allowed = manual.robots_for(url, client, cache).can_fetch(manual.USER_AGENT, url)  # letto sempre
        if respect and not allowed:
            raise manual.RobotsDisallowed(url)  # prima di aprire il browser
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright

        from searchjob.core.browser import in_use_scope, launch_chromium, new_page

        with sync_playwright() as p, in_use_scope():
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
    respect = lim.respect_robots if lim is not None else manual.respects_robots()
    refused: list[str] = []
    navigations: list[str] = []  # navigazioni della pagina principale chieste al filtro
    hops: list[str] = []  # redirect della navigazione in corso: si riparte da lì (ogni passo ripassa dal filtro)

    def before_navigation(target: str) -> bool:
        navigations.append(target)
        redirected = webpolicy.host(target) != first
        allowed = manual.robots_for(target, client, robots, redirected=redirected).can_fetch(manual.USER_AGENT, target)
        if respect and not allowed:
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
        return Rendered(status=status, reason=PROTECTED.format(why))  # niente clic su una pagina di verifica
    sizes, state = _decoded_sizes(page, PlaywrightError), _state(page, PlaywrightError)

    def pace() -> bool:
        """Ritmo per dominio prima di ogni passo (ogni passo chiede dati al sito); False se non c'è più tempo."""
        target = page.url
        if jsonld.limiter.pending(target) * 1000 >= left_ms() - STEP_SECONDS * 1000:
            return False
        jsonld.limiter.wait(target)
        return True

    html, stayed = _load_more(page, html, left_ms, pace)
    if stayed:  # la pagina è rimasta quella: dati e stato aggiornati dopo i passi
        for url, size in _decoded_sizes(page, PlaywrightError).items():
            sizes[url] = max(sizes.get(url, 0), size)
        state = _state(page, PlaywrightError) or state
    return Rendered(html, _read_json(responses, PlaywrightError, sizes), status, "", state)


def _measure(page: Any) -> list[Any]:
    found = page.evaluate(_MEASURE_JS)
    return found if isinstance(found, list) and len(found) == 5 else [False, 0, 0, 0, 0]


# il pulsante invia un modulo in POST: non è un «carica altri», manda dati al sito
_POSTS_JS = "b => !!(b.form && b.type === 'submit' && (b.form.method || '').toLowerCase() === 'post')"


def _button(page: Any, error: type[Exception]) -> Any:
    """Pulsante «carica altri» visibile e attivo che non invia un modulo in POST, o None."""
    try:
        found = page.get_by_role("button", name=LOAD_MORE)
        if (found.count() and found.first.is_visible() and found.first.is_enabled()
                and not found.first.evaluate(_POSTS_JS)):
            return found.first
    except error:
        pass
    return None


def _quiet(page: Any, asked: list[int], left_ms: Any) -> None:
    """Attesa dopo un passo finché per `QUIET_SECONDS` non partono richieste nuove (al massimo `STEP_SECONDS`)."""
    last, still, waited = asked[0], 0.0, 0.0
    while waited < STEP_SECONDS and left_ms() > 250:
        page.wait_for_timeout(250)
        waited += 0.25
        if asked[0] != last:
            last, still = asked[0], 0.0
            continue
        still += 0.25
        if still >= QUIET_SECONDS:
            return


def _load_more(page: Any, html: str, left_ms: Any, pace: Any) -> tuple[str, bool]:
    """«Carica altri» e scorrimento (spec js-formati §5), al massimo `MORE_STEPS` passi dentro il tempo della pagina.
    Ogni passo aspetta il ritmo del dominio; le richieste che fa passano dal filtro del browser (rete di casa, portali
    vietati) e una navigazione ripassa da robots.txt. Si clicca il pulsante finché i link crescono, altrimenti si
    scorre finché arrivano dati nuovi. Restituisce l'HTML dopo l'ultimo passo riuscito e se la pagina è ancora
    quella: un passo che apre un'altra pagina (anche vietata o d'errore) si scarta e resta la pagina letta prima."""
    from playwright.sync_api import Error as PlaywrightError

    asked = [0]  # richieste di dati della pagina (Crawlee conta anche websocket e «other»)

    def count(request: Any) -> None:
        if request.resource_type in ("xhr", "fetch", "websocket", "other"):
            asked[0] += 1

    try:
        page.evaluate(_MARK_JS)
        before = _measure(page)
    except PlaywrightError:
        return html, False
    if not before[0]:
        return html, False  # la pagina non si misura: niente passi

    def only_reads(route: Any) -> None:
        """Durante i passi la pagina principale non invia dati: una navigazione che non è GET (modulo in POST, anche
        sullo stesso sito) si ferma; il resto passa alla regola di `guard_requests` (registrata prima)."""
        request = route.request
        if (request.method not in ("GET", "HEAD") and request.is_navigation_request()
                and request.frame == page.main_frame):
            route.abort("blockedbyclient")
        else:
            route.fallback()

    page.route("**/*", only_reads)  # l'ultima regola registrata decide per prima
    page.on("request", lambda request: count(request))  # Playwright non accetta un metodo builtin (errore J2-2)
    clicks = True
    for _step in range(MORE_STEPS):
        button = _button(page, PlaywrightError) if clicks else None
        keep, links, height, window, top = before
        if button is None and height <= top + window + 2:
            break  # niente pulsante e niente sotto: la pagina è tutta lì
        if not pace():
            break
        start = asked[0]
        try:
            if button is not None:
                button.click(timeout=min(5000, max(left_ms(), 1)))
            else:
                page.mouse.wheel(0, height or 10_000)
            _quiet(page, asked, left_ms)
            after = _measure(page)
            current = page.content()[:HTML_MAX] if after[0] else html
        except PlaywrightError:
            return html, False  # pagina chiusa o cambiata a metà del passo
        if not after[0]:
            return html, False  # il segno è sparito: il passo ha aperto un'altra pagina
        grew = after[1] > links or after[2] > height
        if button is not None and after[1] <= links:
            clicks = False  # il pulsante non porta altri annunci: non si clicca più
        elif button is None and not grew and asked[0] == start:
            break  # in fondo e niente di nuovo
        html, before = current, after
    return html, True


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
    data += endpoint_probe.public_data(rendered.json_responses, rendered.html, page_url)
    return endpoint_probe.raw_jobs(embedded_json.unique_postings(data), page_url, kind, company)


def read_page(url: str, lim: Limits | None, kind: str, *, client: httpx.Client | None = None,
              robots: Robots | None = None, company: str | None = None,
              raw: Any = None) -> tuple[str, list[RawJob]]:
    """HTML della pagina resa e annunci già nei suoi dati; `RenderFailed` se il browser non l'ha letta. `raw`: il
    `rawdata.RawRun` della fonte, che tiene la pagina (anche quella non letta, con il motivo) tra i dati grezzi."""
    rendered = render_page(url, lim, client=client, robots=robots)
    if raw is not None:
        raw.add(url, rendered)
    if rendered.reason:
        raise RenderFailed(rendered.reason)
    return rendered.html, jobs(rendered, url, kind, company)
