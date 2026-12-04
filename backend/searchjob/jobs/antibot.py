# Adattato da crawl4ai/crawl4ai/antibot_detector.py (github.com/unclecode/crawl4ai, Apache-2.0,
# commit 11b45760da9ef4e8d2e9a5a5b6faf95d692d73ec del 09/03/2026): firme di livello 1 e 2, `_looks_like_data`, idea
# dei segnali strutturali. Iframe di verifica da crawlee-python/src/crawlee/_utils/blocked.py (Apache-2.0, commit
# 0d0d2681a4379c0e7ba54c49c86dabfef641610f). `cf-mitigated: challenge` dalla guida di Cloudflare; indizi del WAF
# riscritti dall'idea dei plugin di wafw00f (BSD-3, mai eseguito). Marcatori dei framework JavaScript nostri, scritti
# dai fatti tecnici (l'elenco di webappanalyzer è GPL: solo idea). Nessuno dei due progetti Apache ha un file NOTICE
# (verificato alla fonte il 04/12/2026): basta questa attribuzione.
"""Due segnali separati sull'HTML statico (spec js-formati §3): «protetto» dice di non leggere, «serve JavaScript»
dice come leggere. Nessuna richiesta di rete: si guarda solo la risposta già scaricata.

- `is_blocked(status, html, headers)`: pagina di verifica o di blocco di un servizio anti-bot. Un sito protetto non si
  legge (né con httpx né col browser): si usano i suoi avvisi email o si aggiunge a mano.
- `waf_hint(headers)`: un WAF davanti al sito (cookie o intestazione): solo un indizio nel motivo, mai «protetto».
- `needs_js(html)`: indizio strutturale che la pagina si riempie solo con JavaScript (radice vuota, `<noscript>`,
  script oltre metà della pagina, marcatori di framework). Chi lo usa lo combina con testo scarso e niente link."""

import re
from collections.abc import Mapping

# Livello 1: firme che compaiono solo sulle pagine di blocco, valgono su pagine di ogni dimensione
_TIER1 = [
    (re.compile(r"Reference\s*#\s*[\d]+\.[0-9a-f]+\.\d+\.[0-9a-f]+", re.I), "Akamai (Reference #)"),
    (re.compile(r"Pardon\s+Our\s+Interruption", re.I), "Akamai (Pardon Our Interruption)"),
    (re.compile(r"challenge-form.*?__cf_chl_f_tk=", re.I | re.S), "Cloudflare (modulo di verifica)"),
    (re.compile(r'<span\s+class="cf-error-code">\d{4}</span>', re.I), "Cloudflare (blocco del firewall)"),
    (re.compile(r"/cdn-cgi/challenge-platform/\S+orchestrate", re.I), "Cloudflare (verifica JavaScript)"),
    (re.compile(r"window\._pxAppId\s*=", re.I), "PerimeterX (blocco)"),
    (re.compile(r"captcha\.px-cdn\.net", re.I), "PerimeterX (captcha)"),
    (re.compile(r"captcha-delivery\.com", re.I), "DataDome (captcha)"),
    (re.compile(r"_Incapsula_Resource", re.I), "Imperva/Incapsula (blocco)"),
    (re.compile(r"Incapsula\s+incident\s+ID", re.I), "Imperva/Incapsula (incidente)"),
    (re.compile(r"Sucuri\s+WebSite\s+Firewall", re.I), "Sucuri (firewall)"),
    (re.compile(r"KPSDK\.scriptStart\s*=\s*KPSDK\.now\(\)", re.I), "Kasada (verifica)"),
    (re.compile(r"blocked\s+by\s+network\s+security", re.I), "blocco di sicurezza della rete"),
    # Crawlee blocked.py: iframe di Turnstile (Cloudflare)
    (re.compile(r"<iframe\b[^>]*\bsrc=[\"']https://challenges\.cloudflare\.com", re.I), "Cloudflare (Turnstile)"),
]
# Livello 2: parole che compaiono anche in pagine vere, quindi solo su pagine corte
_TIER2 = [
    (re.compile(r"Access\s+Denied", re.I), "accesso negato"),
    (re.compile(r"Checking\s+your\s+browser", re.I), "Cloudflare (controllo del browser)"),
    (re.compile(r"<title>\s*Just\s+a\s+moment", re.I), "Cloudflare (attesa)"),
    (re.compile(r"Access\s+to\s+This\s+Page\s+Has\s+Been\s+Blocked", re.I), "PerimeterX (pagina bloccata)"),
    (re.compile(r"blocked\s+by\s+security", re.I), "bloccato dalla sicurezza"),
    (re.compile(r"Request\s+unsuccessful", re.I), "Imperva (richiesta non riuscita)"),
]
# captcha del livello 2: solo con una risposta d'errore (su una pagina che funziona è un modulo di contatto)
_CAPTCHA = [(re.compile(r"class=[\"']g-recaptcha[\"']", re.I), "reCAPTCHA"),
            (re.compile(r"class=[\"']h-captcha[\"']", re.I), "hCaptcha")]
_TIER2_MAX = 10_000  # byte senza script e stili: sopra, le parole del livello 2 non bastano
_SNIPPET = 15_000
# 403 con una pagina = rifiuto; 429 e 503 senza firme sono temporanei (troppe richieste, manutenzione): non protetto
_BLOCKING_STATUS = (403,)
_SCRIPT = re.compile(r"<script\b[\s\S]*?</script>", re.I)
_STYLE = re.compile(r"<style\b[\s\S]*?</style>", re.I)
_PRE_JSON = re.compile(r"<body[^>]*>\s*<pre[^>]*>\s*[{\[]", re.I)


def _looks_like_data(html: str) -> bool:
    """JSON o XML (non una pagina HTML di blocco)."""
    text = html.strip()
    if not text:
        return False
    if text[0] in "{[":
        return True
    if text[:10].lower().startswith(("<html", "<!")):
        return bool(_PRE_JSON.search(text[:500]))
    return text[0] == "<"


def without_scripts(html: str) -> str:
    return _STYLE.sub("", _SCRIPT.sub("", html[:500_000]))[:30_000]


def _lower(headers: Mapping[str, str] | None) -> dict[str, str]:
    return {k.lower(): v for k, v in (headers or {}).items()}


def _first(patterns: list[tuple[re.Pattern[str], str]], text: str) -> str:
    return next((reason for pattern, reason in patterns if pattern.search(text)), "")


def is_blocked(status: int | None, html: str, headers: Mapping[str, str] | None = None) -> tuple[bool, str]:
    """(protetto, motivo). Motivo vuoto se il sito non è protetto."""
    html = html or ""
    if _lower(headers).get("cf-mitigated", "").strip().lower() == "challenge":
        return True, "Cloudflare (pagina di verifica)"
    found = _first(_TIER1, html[:_SNIPPET])
    if not found and len(html) > _SNIPPET:  # le pagine di blocco moderne nascondono il testo sotto CSS e script
        found = _first(_TIER1, without_scripts(html))
    if not found and len(stripped := without_scripts(html)) < _TIER2_MAX:  # pagina corta anche sotto tanti script
        found = _first(_TIER2 + (_CAPTCHA if (status or 0) >= 400 else []), stripped)
    if found:
        return True, found
    if status in _BLOCKING_STATUS and html.strip() and not _looks_like_data(html):
        return True, f"risponde HTTP {status} con una pagina"
    return False, ""


# (nome, prefissi dei cookie, intestazione): indizi di presenza, mai prova di blocco
_WAF = [("Incapsula", ("incap_ses", "visid_incap"), ""), ("Cloudflare", (), "cf-ray"), ("Sucuri", (), "x-sucuri-id")]


def waf_hint(headers: Mapping[str, str] | None) -> str:
    """Nomi dei WAF davanti al sito, dagli indizi nelle intestazioni (solo per il motivo)."""
    low = _lower(headers)
    cookies = low.get("set-cookie", "")
    return ", ".join(name for name, prefixes, header in _WAF
                     if any(p in cookies for p in prefixes) or (header and header in low))


# Indizi di pagina che si riempie con JavaScript (regex nostre)
_EMPTY_ROOT = re.compile(r"<div\b[^>]*\bid=[\"'](?:root|app|__next|__nuxt|___gatsby)[\"'][^>]*>\s*</div>"
                         r"|<app-root\b[^>]*>\s*</app-root>", re.I)
_NOSCRIPT = re.compile(r"<noscript\b[^>]*>([\s\S]*?)</noscript>", re.I)
_ENABLE_JS = re.compile(r"\b(?:enable|abilita|attiva|turn\s+on)\w*\b[^<]{0,40}?javascript", re.I)
_FRAMEWORKS = [
    (re.compile(r"__NEXT_DATA__", re.I), "Next.js"),
    (re.compile(r"window\.__NUXT__|__NUXT_DATA__|/_nuxt/", re.I), "Nuxt"),
    (re.compile(r"\bng-version=", re.I), "Angular"),
    (re.compile(r"__remixContext", re.I), "Remix"),
    (re.compile(r"<astro-island\b|/_astro/", re.I), "Astro"),
    (re.compile(r"__APOLLO_STATE__", re.I), "Apollo"),
    (re.compile(r"\bdata-sveltekit-|svelte-announcer", re.I), "SvelteKit"),
    (re.compile(r"\bid=[\"']___gatsby[\"']", re.I), "Gatsby"),
]


def needs_js(html: str) -> str | None:
    """Il primo indizio che la pagina si riempie solo con JavaScript, o None."""
    if not html:
        return None
    if _EMPTY_ROOT.search(html):
        return "radice vuota"
    if any(_ENABLE_JS.search(block) for block in _NOSCRIPT.findall(html)):
        return "<noscript> chiede JavaScript"
    if sum(len(s) for s in _SCRIPT.findall(html)) * 2 > len(html):
        return "script oltre metà della pagina"
    return next((f"marcatore {name}" for pattern, name in _FRAMEWORKS if pattern.search(html)), None)
