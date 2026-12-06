"""Regole per le richieste web automatiche: portali da non leggere mai e indirizzi non pubblici."""

import ipaddress
import socket
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

from searchjob.core.config import settings
from searchjob.jobs.limits import (
    Limits,
    blocked_domains,
    blocked_portals,
    listed_domains,
)


def host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def resolve(name: str) -> list[str]:
    """Indirizzi IP di un nome (sostituita nei test: nessuna rete)."""
    try:
        return [info[4][0] for info in socket.getaddrinfo(name, None)]
    except (socket.gaierror, UnicodeError, OSError):
        return []


def _ip_private(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value.split("%")[0])
    except ValueError:
        return False
    # `not is_global` copre anche 100.64.0.0/10 (reti dell'operatore, Tailscale), che `is_private` non segna
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
            or not ip.is_global)


def private(url: str) -> bool:
    """Indirizzi non pubblici (questa macchina, rete di casa) o schemi diversi da http/https."""
    parts = urlsplit(url)
    name = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not name:
        return True
    if settings.ALLOW_PRIVATE_URLS:
        return False
    if name == "localhost" or name.endswith(".local"):
        return True
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return any(_ip_private(ip) for ip in resolve(name))  # nome che punta alla rete di casa
    return _ip_private(name)


def never_read(url: str, lim: Limits | None = None) -> bool:
    """Senza `lim` vale la regola più severa (lista dei portali accesa). La rete privata è bloccata sempre."""
    from searchjob.jobs.dedup import (
        is_aggregator,  # import ritardato: dedup carica le fonti (errore 636)
    )

    name = host(url)

    def hit(domains: tuple[str, ...]) -> bool:
        return any(name == d or name.endswith("." + d) for d in domains)

    # con la lista spenta (scelta confermata) Indeed & co. non tornano vietati come aggregatori
    unlocked = lim is not None and not lim.blocked_list and hit(listed_domains())
    return private(url) or hit(blocked_domains(lim)) or (is_aggregator(url) and not unlocked)


def closed_portal_message(url: str) -> str | None:
    """Messaggio per un annuncio di un portale chiuso (sezione `chiusi` di blocked_portals.yaml), altrimenti None."""
    name = host(url or "")
    for closed in blocked_portals().get("chiusi", []):
        if name == closed["dominio"] or name.endswith("." + closed["dominio"]):
            return str(closed["messaggio"])
    return None


MAX_BYTES = 10 * 1024 * 1024  # pagine, JSON degli endpoint e PDF dei bandi: oltre si rifiuta


def _read_capped(response: httpx.Response, max_bytes: int) -> httpx.Response:
    """Legge al massimo `max_bytes` (anche senza Content-Length): un file enorme non riempie la memoria."""
    try:
        if int(response.headers.get("content-length") or 0) > max_bytes:
            raise ValueError("Risposta troppo grande: non letta")
        chunks, size = [], 0
        for chunk in response.iter_bytes():
            size += len(chunk)
            if size > max_bytes:
                raise ValueError("Risposta troppo grande: non letta")
            chunks.append(chunk)
    finally:
        response.close()
    headers = [(k, v) for k, v in response.headers.multi_items() if k.lower() not in ("content-encoding", "content-length")]
    return httpx.Response(response.status_code, headers=headers, content=b"".join(chunks), request=response.request)


class ForbiddenRedirect(PermissionError):
    """Redirect verso un portale o aggregatore che SearchJob non legge."""


def safe_get(client: httpx.Client, url: str, *, max_redirects: int = 5,
             headers: dict[str, str] | None = None, max_bytes: int = MAX_BYTES,
             before_redirect: Callable[[str], None] | None = None) -> httpx.Response:
    """GET che segue i redirect a mano e rifiuta ogni passo verso indirizzi non pubblici o, dopo un redirect,
    verso portali e aggregatori vietati. `before_redirect(url)` parte prima di ogni passo dopo il primo (robots.txt
    e ritmo del nuovo host in `manual.fetch_response`). Limite noto: tra il controllo DNS e la richiesta httpx
    risolve di nuovo il nome (un DNS ostile potrebbe cambiare risposta); accettabile per un tool personale."""
    for hop in range(max_redirects + 1):
        if private(url):
            raise PermissionError("Indirizzo non pubblico: lettura non consentita")
        if hop and never_read(url):
            raise ForbiddenRedirect("Redirect verso un sito che SearchJob non legge")
        if hop and before_redirect is not None:
            before_redirect(url)
        request = client.build_request("GET", url, headers=headers if not hop else None)
        response = client.send(request, stream=True, follow_redirects=False)
        if not response.is_redirect:
            return _read_capped(response, max_bytes)
        response.close()
        url = urljoin(url, response.headers.get("location", ""))
    raise PermissionError("Troppi reindirizzamenti")


MEDIA = ("image", "media", "font")  # risorse che la lettura col browser non scarica (idea di Crawlee `block_requests`)


def guard_requests(page: Any, start_url: str, *, block_media: bool = False,
                   before_navigation: Callable[[str], bool] | None = None,
                   on_redirect: Callable[[str], None] | None = None) -> None:
    """Il browser resta su Internet: niente rete di casa (iframe, script, fetch, WebSocket) né portali vietati.
    `block_media`: immagini, video e caratteri non si scaricano. `before_navigation(url)` parte prima di ogni
    navigazione della pagina principale: robots.txt e ritmo per dominio; False la blocca. Playwright chiama questo
    filtro solo per il primo indirizzo di una catena di redirect (errore J2-1): ogni richiesta si scarica qui un
    passo alla volta e ogni meta ripassa dal filtro prima di partire. Con `on_redirect` un redirect della pagina
    principale dà invece una pagina vuota e passa la meta a `on_redirect`: chi naviga riparte da lì e la pagina
    finale ha il suo indirizzo (link relativi e moduli a più passi restano giusti)."""
    start, cache = host(start_url), {}

    def allowed(url: str, navigation: bool) -> bool:
        if urlsplit(url).scheme in ("data", "blob", "about"):
            return True
        name = host(url)
        if name == start:
            return True
        if (name, navigation) not in cache:
            cache[(name, navigation)] = not (never_read(url) if navigation else private(url))
        return cache[(name, navigation)]

    def check(url: str, navigation: bool) -> bool:
        try:
            ok = allowed(url, navigation)
            if ok and navigation and before_navigation is not None:
                ok = before_navigation(url)
            return ok
        except Exception:  # noqa: BLE001 - nel dubbio la richiesta non parte
            return False

    def handle(route: Any) -> None:
        request = route.request
        try:
            navigation = request.is_navigation_request() and request.frame == page.main_frame
            ok = not (block_media and request.resource_type in MEDIA) and check(request.url, navigation)
        except Exception:  # noqa: BLE001 - nel dubbio la richiesta non parte
            navigation, ok = False, False
        if not ok:
            route.abort("blockedbyclient")
        elif navigation and on_redirect is not None:
            _one_hop(route, on_redirect, lambda url: check(url, True))
        else:
            _follow(route, lambda url: check(url, navigation))

    def socket(ws: Any) -> None:
        # un WebSocket non ha redirect: basta il suo indirizzo. Se non è consentito non si collega mai al server
        # (`close()` dentro questo gestore blocca Playwright sincrono: provato su Chromium)
        if check(ws.url.replace("ws", "http", 1), False):
            ws.connect_to_server()

    page.route("**/*", handle)
    page.route_web_socket(lambda url: True, socket)
    # Finestre aperte dalla pagina (`window.open`, moduli con target=_blank): le regole di `page` non valgono per
    # loro, quelle del contesto sì (e per `page` vincono le sue). SearchJob non usa mai finestre nuove: tutto fermo.
    page.context.route("**/*", lambda route: route.abort("blockedbyclient"))
    page.context.route_web_socket(lambda url: True, lambda ws: None)  # mai collegato al server


_PAGE_TYPES = ("html", "xml", "text/plain")


def _page_ok(response: Any) -> bool:
    """Pagina principale da dare al browser: una pagina web entro `MAX_BYTES`. Con una lunghezza dichiarata e senza
    compressione basta l'intestazione; altrimenti si misura il corpo decompresso prima di passarlo."""
    headers = {k.lower(): v for k, v in response.headers.items()}
    content_type = headers.get("content-type", "").lower()
    if content_type and not any(t in content_type for t in _PAGE_TYPES):
        return False
    try:
        declared = int(headers.get("content-length") or 0)
    except ValueError:
        declared = 0
    if declared > MAX_BYTES:
        return False
    if declared and not headers.get("content-encoding"):
        return True
    try:
        return len(response.body()) <= MAX_BYTES
    except Exception:  # noqa: BLE001 - corpo che non si legge: la pagina non si apre
        return False


def _location(url: str, response: Any) -> str | None:
    location = response.headers.get("location") if 300 <= response.status < 400 else None
    return urljoin(url, location) if location else None


def _keeps_body(status: int, method: str) -> bool:
    """Come i browser: 307 e 308 rifanno la stessa richiesta; 303, e 301/302 dopo un POST, proseguono in GET."""
    return method in ("GET", "HEAD") or status in (307, 308) or (status in (301, 302) and method != "POST")


MAX_HOPS = 5  # redirect di una richiesta seguiti qui (come `render.MAX_REDIRECTS`)
REQUEST_SECONDS = 30.0  # tempo per tutti i passi di una richiesta (era fino a 6 × 30 secondi)


def _origin(url: str) -> tuple[str, str, int | None]:
    parts = urlsplit(url)
    return parts.scheme, (parts.hostname or "").lower(), parts.port


def _follow(route: Any, check: Callable[[str], bool], response: Any = None,
            final_ok: Callable[[Any], bool] | None = None) -> None:
    """Richiesta scaricata un redirect alla volta: ogni meta passa da `check` prima di partire, poi il browser riceve
    la risposta finale (con l'indirizzo della prima richiesta: per questo la pagina principale usa `on_redirect`).
    Tutti i passi insieme stanno in `REQUEST_SECONDS`; su un altro sito le credenziali non si riportano."""
    request = route.request
    url, method = request.url, request.method
    headers: dict[str, str] | None = None  # None: intestazioni e corpo della richiesta originale
    body: bytes | None = None
    started = time.monotonic()

    def left_ms() -> float:
        return (REQUEST_SECONDS - (time.monotonic() - started)) * 1000

    try:
        response = response or route.fetch(max_redirects=0, timeout=left_ms())
        for _hop in range(MAX_HOPS):
            target = _location(url, response)
            if target is None or not check(target):
                break
            if (left := left_ms()) <= 0:
                route.abort("timedout")
                return
            drop: set[str] = set()
            if not _keeps_body(response.status, method):
                method, body = "GET", b""  # b"" e non None: None rimanderebbe il corpo originale
                drop |= {"content-type", "content-length"}
            if _origin(target) != _origin(request.url):
                drop |= {"authorization", "cookie"}  # come i browser: le credenziali restano al loro sito
            if drop:
                kept = headers if headers is not None else request.headers
                headers = {k: v for k, v in kept.items() if k.lower() not in drop}
            url = target
            response = route.fetch(url=url, method=method, headers=headers, post_data=body, max_redirects=0,
                                   timeout=left)
    except Exception:  # noqa: BLE001 - risorsa che non risponde: fallisce come senza filtro
        route.abort("failed")
        return
    if _location(url, response) is not None or (final_ok is not None and not final_ok(response)):
        route.abort("blockedbyclient")  # meta vietata, troppi redirect o pagina non adatta
    else:
        route.fulfill(response=response)


def _one_hop(route: Any, on_redirect: Callable[[str], None], check: Callable[[str], bool]) -> None:
    """Un passo della navigazione: la risposta va al browser solo se non è un redirect."""
    try:
        response = route.fetch(max_redirects=0, timeout=REQUEST_SECONDS * 1000)
    except Exception:  # noqa: BLE001 - pagina che non risponde: la navigazione fallisce come senza filtro
        route.abort("failed")
        return
    location, method = _location(route.request.url, response), route.request.method
    if location and method not in ("GET", "HEAD") and _keeps_body(response.status, method):
        # 307/308 dopo un invio: si rifà qui lo stesso invio (chi naviga con `goto` lo trasformerebbe in un GET)
        _follow(route, check, response, final_ok=_page_ok)
        return
    if not location and not _page_ok(response):
        route.abort("blockedbyclient")
        return
    if location:
        on_redirect(location)
        # pagina vuota e non un errore: dopo un `abort` Chromium apre la sua pagina d'errore, che interrompe la
        # navigazione successiva verso la meta del redirect
        route.fulfill(status=200, content_type="text/html", body="")
    else:
        route.fulfill(response=response)
