"""Tipi e aiuti comuni dell'importazione del profilo da file (LinkedIn, Europass): nessuna AI, nessuna rete."""

import html
import re
from collections import Counter
from typing import Any, Literal

from pydantic import BaseModel

from searchjob.profiles.dates import parse_it_date

Origin = Literal["linkedin", "europass"]
LIST_PATHS = ("work", "education", "skills", "languages", "certificates", "patenti", "attestati")
CEFR = ("A1", "A2", "B1", "B2", "C1", "C2")
NATIVE = "Madrelingua"


class UnsupportedImport(ValueError):
    """File che non si sa leggere come archivio LinkedIn o CV Europass: il messaggio va all'utente."""


class ImportItem(BaseModel):
    """Una voce trovata nel file: `basics` (un campo dei dati personali) o una voce di un elenco della scheda."""
    path: str
    value: dict[str, Any]


class ImportResult(BaseModel):
    format: Origin
    items: list[ImportItem]
    notes: list[str] = []  # file mancanti o vuoti, voci saltate: si mostrano nell'anteprima


def clean(value: dict[str, Any]) -> dict[str, Any]:
    """Toglie i valori vuoti (anche dentro `location`): un campo assente non deve cancellare nulla."""
    out: dict[str, Any] = {}
    for key, v in value.items():
        if isinstance(v, str):
            v = v.strip()
        elif isinstance(v, dict):
            v = clean(v)
        elif isinstance(v, list):
            v = [x.strip() if isinstance(x, str) else x for x in v if x not in (None, "") and str(x).strip()]
        if v not in (None, "", [], {}):
            out[key] = v
    return out


def collect(items: list[ImportItem], path: str, value: dict[str, Any]) -> None:
    """Aggiunge la voce se ha almeno un valore e non è già nell'elenco (stesso file, voce ripetuta)."""
    value = clean(value)
    if value and not any(i.path == path and i.value == value for i in items):
        items.append(ImportItem(path=path, value=value))


def basics_items(items: list[ImportItem], fields: dict[str, Any]) -> None:
    """Dati personali: una voce per campo (e una per l'indirizzo), così l'utente sceglie campo per campo."""
    for key, value in fields.items():
        collect(items, "basics", {key: value})


def html_text(value: str | None) -> tuple[str, list[str]]:
    """Testo ricco dell'editor Europass (HTML) → (paragrafi, voci degli elenchi puntati)."""
    if not value:
        return "", []
    bullets = [_plain(m) for m in re.findall(r"<li[^>]*>(.*?)</li>", value, flags=re.S | re.I)]
    rest = re.sub(r"<(ul|ol)[^>]*>.*?</\1>", "\n", value, flags=re.S | re.I)
    rest = re.sub(r"<br\s*/?>|</p>|</div>", "\n", rest, flags=re.I)
    return _plain(rest, keep_lines=True), [b for b in bullets if b]


def _plain(value: str, keep_lines: bool = False) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", value))
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line) if keep_lines else " ".join(" ".join(lines).split())


def iso_month(value: str | None) -> str | None:
    """«2019-08-31», «2019-08», «2019» → precisione al mese, come il resto della scheda."""
    date = parse_it_date(value)
    return date.to_iso() if date else None


def common_level(levels: list[str]) -> str | None:
    """Livello QCER più frequente tra ascolto, lettura, parlato e scritto; a parità il più basso."""
    found = [level.upper() for level in levels if level and level.upper() in CEFR]
    if not found:
        return None
    counts = Counter(found)
    return min(counts, key=lambda level: (-counts[level], CEFR.index(level)))


# Lingue: codici ISO 639-1 e 639-2 (forme B e T) → nome italiano. Europass scrive ISO 639-2 (forma T).
_LANGUAGES = {
    "Italiano": ("it", "ita"), "Inglese": ("en", "eng"), "Francese": ("fr", "fra", "fre"),
    "Tedesco": ("de", "deu", "ger"), "Spagnolo": ("es", "spa"), "Portoghese": ("pt", "por"),
    "Russo": ("ru", "rus"), "Ucraino": ("uk", "ukr"), "Arabo": ("ar", "ara"), "Cinese": ("zh", "zho", "chi"),
    "Rumeno": ("ro", "ron", "rum"), "Polacco": ("pl", "pol"), "Albanese": ("sq", "sqi", "alb"),
    "Olandese": ("nl", "nld", "dut"), "Giapponese": ("ja", "jpn"), "Hindi": ("hi", "hin"),
    "Bengalese": ("bn", "ben"), "Urdu": ("ur", "urd"), "Turco": ("tr", "tur"), "Greco": ("el", "ell", "gre"),
    "Serbo": ("sr", "srp"), "Croato": ("hr", "hrv"), "Bulgaro": ("bg", "bul"), "Ceco": ("cs", "ces", "cze"),
    "Slovacco": ("sk", "slk", "slo"), "Sloveno": ("sl", "slv"), "Ungherese": ("hu", "hun"),
    "Svedese": ("sv", "swe"), "Danese": ("da", "dan"), "Norvegese": ("no", "nor"), "Finlandese": ("fi", "fin"),
    "Persiano": ("fa", "fas", "per"), "Coreano": ("ko", "kor"), "Vietnamita": ("vi", "vie"),
    "Thailandese": ("th", "tha"), "Ebraico": ("he", "heb"), "Catalano": ("ca", "cat"), "Lituano": ("lt", "lit"),
    "Lettone": ("lv", "lav"), "Estone": ("et", "est"), "Maltese": ("mt", "mlt"), "Irlandese": ("ga", "gle"),
    "Swahili": ("sw", "swa"), "Amarico": ("am", "amh"), "Somalo": ("so", "som"), "Tigrino": ("ti", "tir"),
    "Wolof": ("wo", "wol"), "Tagalog": ("tl", "tgl"), "Punjabi": ("pa", "pan"), "Tamil": ("ta", "tam"),
    "Singalese": ("si", "sin"), "Macedone": ("mk", "mkd", "mac"), "Bosniaco": ("bs", "bos"),
}
_BY_CODE = {code: name for name, codes in _LANGUAGES.items() for code in codes}
_ALIASES = {"english": "Inglese", "italian": "Italiano", "french": "Francese", "german": "Tedesco",
            "spanish": "Spagnolo", "portuguese": "Portoghese", "russian": "Russo", "ukrainian": "Ucraino",
            "arabic": "Arabo", "chinese": "Cinese", "romanian": "Rumeno", "polish": "Polacco"}


def language_name(code_or_label: str | None) -> str | None:
    value = (code_or_label or "").strip()
    return _BY_CODE.get(value.lower()) or value or None


def language_code(name: str | None) -> str | None:
    """Nome della lingua (italiano o inglese) o codice → ISO 639-2 per Europass; None se non si conosce."""
    value = (name or "").strip()
    canonical = _BY_CODE.get(value.lower()) or _ALIASES.get(value.lower()) or value.capitalize()
    codes = _LANGUAGES.get(canonical)
    return codes[1] if codes else None
