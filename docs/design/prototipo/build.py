"""Ricostruisce index.html del prototipo da index.src.html, preciso.css e sprite.txt.

Uso: py -3 -I build.py  (i percorsi sono relativi alla cartella di questo file)
"""

import pathlib
import re

d = pathlib.Path(__file__).resolve().parent
s = (d / "index.src.html").read_text(encoding="utf-8")
css = (d / "preciso.css").read_text(encoding="utf-8")
sp = (d / "sprite.txt").read_text(encoding="utf-8").strip()
sp = re.sub(r"^<svg\b(?![^>]*\bid=)", '<svg id="sprite"', sp, count=1)
s = s.replace("/*PRECISO*/", css).replace("<!--SPRITE-->", sp)
(d / "index.html").write_text(s, encoding="utf-8")
print(len(s))
