# Adattato da ApplyPilot/applypilot/apply/prompt.py (script «CAPTCHA DETECT», commit 4a8d521f) e da
# Skyvern/skyvern/webeye/utils/challenge_signature.py (`CHALLENGE_VENDOR_SIGNATURE`, `is_passive_recaptcha_badge`,
# soglia `CHALLENGE_FRAME_PLACEHOLDER_AREA`, commit 7a33296a). Entrambi AGPL-3.0 (third_party/*/LICENSE).
"""CAPTCHA e controlli anti-robot nel modulo (spec dell'invio automatico §6.2): solo rilevare, mai risolvere.

Ferma solo ciò che chiede qualcosa a una persona. Ordine di ApplyPilot: casella hCaptcha → Turnstile → controllo
«Just a moment» di Cloudflare → casella reCAPTCHA v2 → FunCaptcha e PerimeterX. Poi i riquadri a vista (oltre
256 px²) il cui indirizzo nomina un fornitore di sfide (firma di Skyvern), escluso il badge passivo di reCAPTCHA
invisibile, e il testo della pagina («non sono un robot»), esclusa l'avvertenza «protetto da reCAPTCHA».
reCAPTCHA v3 e le versioni invisibili non fermano (scelta del 07/12/2026): si invia normalmente, senza nulla per
alzare il punteggio; se poi il sito rifiuta o la conferma non arriva l'esito è «incerto» (`outcome.verdict`). Una sfida
che compare solo dopo il clic su «Invia» la vede `agent._blocker`, richiamato subito dopo."""

import re
from typing import Any, Literal, cast
from urllib.parse import parse_qs, urlsplit

Challenge = Literal["hcaptcha", "turnstile", "cloudflare", "recaptcha_v2", "funcaptcha", "perimeterx", "riquadro",
                    "testo"]

VENDOR_SIGNATURE = re.compile(r"captcha|turnstile|challenges\.cloudflare|arkoselabs|funcaptcha|datadome|perimeterx"
                              r"|verify you are human|security challenge", re.I)
PLACEHOLDER_AREA = 256.0  # un riquadro di sfida precaricato è piccolo e cresce quando chiede qualcosa
CHALLENGE_TEXT = re.compile(r"non sono un robot|i.?m not a robot|captcha|verify(ing)? you are (a )?human|"
                            r"verifica (che sei|di essere) (un essere umano|una persona)", re.I)
# avvertenza che sostituisce il badge nascosto: dice solo che la pagina usa reCAPTCHA, non chiede nulla
PASSIVE_NOTICE = re.compile(r"(protetto da|protected by) recaptcha", re.I)
_RECAPTCHA_HOSTS = ("google.com", "recaptcha.net")

_DETECT_JS = """() => {
  const q = s => document.querySelector(s);
  let type = null;
  const box = ':not([data-size="invisible"])';  // la casella da spuntare; l'invisibile non chiede nulla
  if (q('div.h-captcha' + box)
      || (q('script[src*="hcaptcha.com"]') && q('div[data-sitekey]' + box + ':not(.g-recaptcha)'))) type = 'hcaptcha';
  else if (q('.cf-turnstile, [data-turnstile-sitekey], script[src*="challenges.cloudflare.com"]')) type = 'turnstile';
  else if (q('#challenge-form, #challenge-stage, #cf-challenge-running')
           || q('script[src*="/cdn-cgi/challenge-platform/"][src*="orchestrate"]')
           || /^\\s*(just a moment|attention required|(solo )?un momento)/i.test(document.title)) type = 'cloudflare';
  else if (q('div.g-recaptcha' + box)) type = 'recaptcha_v2';  // v3 e il pulsante .g-recaptcha non fermano
  else if (q('#FunCaptcha, [data-pkey], .funcaptcha')) type = 'funcaptcha';
  else if (q('#px-captcha')) type = 'perimeterx';
  const frames = [...document.querySelectorAll('iframe')].map(f => {
    const r = f.getBoundingClientRect();
    const styled = !f.checkVisibility || f.checkVisibility({opacityProperty: true, visibilityProperty: true});
    const onPage = r.bottom + window.scrollY > 0 && r.right + window.scrollX > 0;
    return {src: f.src || '', title: f.title || '', area: styled && onPage ? r.width * r.height : 0};
  });
  return {type, frames};
}"""


def is_passive_recaptcha_badge(url: str | None) -> bool:
    """Il riquadro «anchor» di reCAPTCHA invisibile e v3 resta a vista come badge su ogni pagina; una sfida vera si
    apre in un altro riquadro («bframe»), che conta sempre."""
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower()
    if not any(host == h or host.endswith("." + h) for h in _RECAPTCHA_HOSTS):
        return False
    return "/recaptcha/" in parts.path and parts.path.endswith("/anchor") and \
        parse_qs(parts.query).get("size") == ["invisible"]


def _challenge_frame(frames: list[dict[str, Any]]) -> bool:
    return any(f["area"] > PLACEHOLDER_AREA and VENDOR_SIGNATURE.search(f"{f['src']} {f['title']}")
               and not is_passive_recaptcha_badge(f["src"]) for f in frames)


def detect(page: Any) -> Challenge | None:
    """Il tipo di sfida sulla pagina, oppure None."""
    found = page.evaluate(_DETECT_JS)
    if kind := found["type"]:
        return cast(Challenge, kind)
    if _challenge_frame(found["frames"]):
        return "riquadro"
    text = page.locator("body").inner_text(timeout=5000) or ""
    if CHALLENGE_TEXT.search("\n".join(line for line in text.splitlines() if not PASSIVE_NOTICE.search(line))):
        return "testo"
    return None
