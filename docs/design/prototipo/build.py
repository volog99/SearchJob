"""Ricostruisce index.html del prototipo da index.src.html, preciso.css, sprite.txt e fonts/.

I caratteri (Inter e Geist Mono, OFL, in fonts/) entrano come data URI: l'artefatto non carica file esterni.
Uso: py -3 -I build.py  (i percorsi sono relativi alla cartella di questo file)
"""

import base64
import pathlib
import re

d = pathlib.Path(__file__).resolve().parent
s = (d / "index.src.html").read_text(encoding="utf-8")
css = (d / "preciso.css").read_text(encoding="utf-8")


def font_uri(m: re.Match) -> str:
    data = base64.b64encode((d / "fonts" / m.group(1)).read_bytes()).decode("ascii")
    return "url(data:font/woff2;base64," + data + ")"


css = re.sub(r"url\(fonts/([\w.-]+\.woff2)\)", font_uri, css)
sp = (d / "sprite.txt").read_text(encoding="utf-8").strip()
sp = re.sub(r"^<svg\b(?![^>]*\bid=)", '<svg id="sprite"', sp, count=1)
s = s.replace("/*PRECISO*/", css).replace("<!--SPRITE-->", sp)
(d / "index.html").write_text(s, encoding="utf-8")
print(len(s))
