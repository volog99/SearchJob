# Adattato da ApplyPilot/applypilot/apply/prompt.py (script «CAPTCHA DETECT», commit 4a8d521f) e da
# Skyvern/skyvern/webeye/utils/challenge_signature.py (`CHALLENGE_VENDOR_SIGNATURE`, `is_passive_recaptcha_badge`,
# soglia `CHALLENGE_FRAME_PLACEHOLDER_AREA`, commit 7a33296a). Entrambi AGPL-3.0 (third_party/*/LICENSE).
"""CAPTCHA e controlli anti-robot nel modulo (spec dell'invio automatico §6.2): solo rilevare, mai risolvere.

Ordine di ApplyPilot (hCaptcha prima di reCAPTCHA, perché usa anche `data-sitekey`): hCaptcha → Turnstile →
controllo «Just a moment» di Cloudflare → reCAPTCHA v3 → v2 → FunCaptcha e PerimeterX. Poi i riquadri a vista il
cui indirizzo nomina un fornitore di sfide (firma di Skyvern), escluso il badge passivo di reCAPTCHA invisibile, e
il testo della pagina («non sono un robot»), esclusa l'avvertenza «protetto da reCAPTCHA»."""

import re
from typing import Any, Literal, cast
from urllib.parse import parse_qs, urlsplit

Challenge = Literal["hcaptcha", "turnstile", "cloudflare", "recaptcha_v3", "recaptcha_v2", "funcaptcha",
                    "perimeterx", "riquadro", "testo"]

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
  if (q('.h-captcha, [data-hcaptcha-sitekey]')
      || (q('script[src*="hcaptcha.com"], iframe[src*="hcaptcha.com"]') && q('[data-sitekey]'))) type = 'hcaptcha';
  else if (q('.cf-turnstile, [data-turnstile-sitekey], script[src*="challenges.cloudflare.com"]')) type = 'turnstile';
  else if (q('#challenge-form, #challenge-stage, #cf-challenge-running')
           || q('script[src*="/cdn-cgi/challenge-platform/"][src*="orchestrate"]')
           || /^\\s*(just a moment|attention required|(solo )?un momento)/i.test(document.title)) type = 'cloudflare';
  else {
    const v3 = q('script[src*="recaptcha"][src*="render="]');
    const key = v3 && (v3.src.match(/render=([^&]+)/) || [])[1];
    if (key && key !== 'explicit') type = 'recaptcha_v3';
    else if (q('.g-recaptcha') || (q('script[src*="recaptcha"]') && q('[data-sitekey]'))) type = 'recaptcha_v2';
    else if (q('#FunCaptcha, [data-pkey], .funcaptcha')) type = 'funcaptcha';
    else if (q('#px-captcha')) type = 'perimeterx';
  }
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
