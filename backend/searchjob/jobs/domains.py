"""Dominio registrabile di un indirizzo e domini noti (ATS, servizi di ricerca), senza l'elenco dei suffissi pubblici.

Modulo foglia, senza import dagli altri moduli di `jobs/` (errore 636): lo usano `json_jobs` e `endpoint_probe`.
`ATS_DOMAINS` copre ogni piattaforma di `sources/ats/` (bacheche di `detect.py` e API degli adattatori): lo
controlla `tests/jobs/test_domains.py`."""

from urllib.parse import urlsplit

# secondo livello valido sotto ogni TLD nazionale (ditta.com.au, ente.gov.br)
_SECOND_LEVEL_ANY = {"com", "net", "org", "gov", "edu", "gob", "nic", "mil"}
# secondo livello valido solo sotto alcuni TLD nazionali (ditta.co.uk, ditta.co.jp, ma non ditta.co.it)
_SECOND_LEVEL_BY_TLD = {
    "co": {"uk", "jp", "kr", "nz", "za", "in", "il", "id", "th", "ke", "tz", "ug", "zw", "ve", "cr", "at", "hu"},
    "ac": {"uk", "jp", "kr", "nz", "za", "in", "il", "id", "th", "at", "be", "cn"},
    "or": {"jp", "kr", "id", "th", "at"},
    "ne": {"jp", "kr"},
    "go": {"jp", "kr", "id", "th", "ke", "tz"},
    "me": {"uk"}, "ltd": {"uk"}, "plc": {"uk"},
}
# hosting condiviso: ogni sottodominio è un sito diverso (ditta.vercel.app ≠ altra.vercel.app)
SHARED_HOSTING = ("vercel.app", "herokuapp.com", "github.io", "gitlab.io", "netlify.app", "cloudfront.net",
                  "pages.dev", "workers.dev", "azurewebsites.net", "azureedge.net", "appspot.com", "web.app",
                  "firebaseapp.com", "onrender.com", "fly.dev", "s3.amazonaws.com", "myshopify.com", "blogspot.com",
                  "wixsite.com", "surge.sh", "glitch.me",
                  # Adattato da publicsuffix/list/public_suffix_list.dat, sezione privata (MPL-2.0, vedi
                  # third_party/public-suffix-list/SOURCE.md). Il più lungo prima del suo genitore.
                  # `wordpress.com` non è nella lista: aggiunto a mano.
                  "wordpress.com", "eu.pythonanywhere.com", "pythonanywhere.com", "altervista.org", "webflow.io",
                  "framer.website", "framer.app", "wixstudio.com", "wixstudio.io", "square.site", "notion.site",
                  "gitbook.io", "readthedocs.io", "repl.co", "replit.app", "up.railway.app", "deno.dev",
                  "streamlit.app", "trycloudflare.com", "ngrok-free.app", "ngrok.io", "azurestaticapps.net",
                  "web.core.windows.net", "elasticbeanstalk.com", "ondigitalocean.app", "translate.goog")
# qui prima del cliente c'è la regione (ditta.eu-west-1.elasticbeanstalk.com): anche il segmento prima fa la chiave
_REGIONAL = ("azurestaticapps.net", "web.core.windows.net", "elasticbeanstalk.com")
# piattaforme di selezione con adattatore (`sources/ats/`): bacheche e API
FACTORIAL_DOMAINS = ("factorial.ae", "factorial.be", "factorial.ch", "factorial.co", "factorial.com", "factorial.es",
                   "factorial.fr", "factorial.it", "factorial.ke", "factorial.mx", "factorial.pl", "factorial.rs",
                   "factorialhr.ar", "factorialhr.cl", "factorialhr.co", "factorialhr.co.uk", "factorialhr.com",
                   "factorialhr.com.ar", "factorialhr.com.br", "factorialhr.com.de", "factorialhr.de", "factorialhr.pt")
ATS_DOMAINS = frozenset({
    "greenhouse.io", "lever.co", "smartrecruiters.com", "workable.com", "ashbyhq.com", "recruitee.com",
    "teamtailor.com", "personio.de", "personio.com", "breezy.hr", "bamboohr.com", "pinpointhq.com", "join.com",
    "myworkdayjobs.com", "intervieweb.it", "careers-page.com", *FACTORIAL_DOMAINS})
# servizi di ricerca che una pagina interroga dal browser con una chiave pubblica di sola ricerca
SEARCH_SERVICES = frozenset({"algolia.net", "algolianet.com", "algolia.io", "typesense.net", "meilisearch.io",
                             "meilisearch.com", "elastic-cloud.com", "es.io", "found.io", "swiftype.com", "bonsai.io",
                             "searchly.com", "coveo.com", "doofinder.com", "constructor.io", "klevu.com",
                             "addsearch.com"})


def _host(url_or_host: str) -> str:
    value = url_or_host if "//" in url_or_host else "//" + url_or_host
    try:
        return (urlsplit(value).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def site_key(url: str) -> str:
    """Dominio registrabile (www.ditta.it e api.ditta.it → ditta.it; ditta.vercel.app resta tale)."""
    host = _host(url)
    labels = host.split(".")
    if len(labels) < 2 or host.replace(".", "").isdigit() or ":" in host:
        return host
    for suffix in SHARED_HOSTING:
        if host.endswith("." + suffix):
            return ".".join(labels[-(suffix.count(".") + (3 if suffix in _REGIONAL else 2)):])
    second, tld = labels[-2], labels[-1]
    national = len(labels) > 2 and len(tld) == 2
    if national and (second in _SECOND_LEVEL_ANY or tld in _SECOND_LEVEL_BY_TLD.get(second, ())):
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def same_site(url: str, page_url: str) -> bool:
    """La risposta viene dallo stesso sito della pagina (stesso dominio registrabile)."""
    page = site_key(page_url) if page_url else ""
    return bool(page) and site_key(url) == page


def is_ats(url: str) -> bool:
    return site_key(url) in ATS_DOMAINS


def is_search_service(url: str) -> bool:
    return site_key(url) in SEARCH_SERVICES
