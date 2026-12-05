"""Controllo delle tinte delle zone (regola 1 in cima alla variante F di preciso.css).

Ghiaccio (f-ice) = tempo e scadenze, salvia (f-sage) = valutazione, sabbia (f-sand) = ricerche e fonti.
Su tutte le rotte del prototipo ogni elemento con una tinta deve:
  - essere un riquadro .box di pagina, mai una finestra (.pop) né stare dentro una finestra;
  - avere un titolo (h2 o aria-label) presente nel CATALOGO qui sotto, con la tinta del suo significato.
Un riquadro nuovo con tinta fa fallire il controllo finché non entra nel catalogo: così il significato si decide
una volta, qui, e non pagina per pagina. Controlla anche il sorgente: nessuna finestra con tinta.

Uso (dalla cartella backend/, che ha Playwright): uv run python <prototipo>/tinte.py <prototipo>
Esce con 1 se trova errori.
"""

import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

TINTA = {"tempo": "f-ice", "valutazione": "f-sage", "ricerca": "f-sand"}

# Titolo del riquadro → significato. Un titolo che inizia con una di queste voci vale come la voce.
CATALOGO = {
    # tempo e scadenze
    "Poi, in agenda": "tempo",
    "Le 3 cose da fare oggi": "tempo",
    "Calendario della NASpI": "tempo",
    "Convocazioni": "tempo",
    "Solleciti e scadenze": "tempo",
    "Riepilogo settimanale": "tempo",
    # valutazione
    "Nuovi annunci migliori": "valutazione",
    "Annuncio selezionato": "valutazione",
    "Confronto": "valutazione",
    "Soglia di affinità": "valutazione",
    "Soglia": "valutazione",
    "Criteri e pesi": "valutazione",
    "Annunci poco affidabili": "valutazione",
    "Prefiltro sul tuo PC": "valutazione",
    # ricerche e fonti
    "Ricerche": "ricerca",
    "Prima ricerca": "ricerca",
    "Registro delle ricerche": "ricerca",
    "Ricerca automatica": "ricerca",
    "Fonti": "ricerca",
    "Quando una fonte non risponde": "ricerca",
    "Regole di lettura dei siti": "ricerca",
    "Siti da imparare": "ricerca",
    "Ruoli": "ricerca",
    "Zona e tragitto": "ricerca",
    "Parole da escludere": "ricerca",
    # Statistiche (pagina rifatta dall'utente, 05/12/2026): colori per area come nella sua legenda
    "Ricerca di oggi, per fonte": "ricerca",
    "Annunci nuovi, ultimi 7 giorni": "ricerca",
    "Punteggi degli annunci": "valutazione",
    "Perché perdono punti": "valutazione",
    "Contratti, tragitti e stipendi": "valutazione",
    "Candidature: dall'invio all'offerta": "tempo",
    "Cosa porta risposte": "tempo",
    "Tempi": "tempo",
    "Obblighi": "tempo",
}

FIND = r"""()=>[...document.querySelectorAll('.f-ice,.f-sage,.f-sand')].filter(e=>e.getClientRects().length).map(e=>{
const h=e.querySelector('h2');const t=(e.getAttribute('aria-label')||(h?h.textContent:'')||'').trim().replace(/\s+/g,' ');
return {cls:[...e.classList].filter(c=>/^f-(ice|sage|sand)$/.test(c)),box:e.classList.contains('box'),
pop:e.classList.contains('pop')||!!e.closest('.pop'),t}})"""


def meaning(title: str):
    for k in sorted(CATALOGO, key=len, reverse=True):
        if title == k or title.startswith(k + " "):
            return CATALOGO[k]
    return None


async def main() -> int:
    d = pathlib.Path(sys.argv[1]).resolve()
    src = (d / "index.src.html").read_text(encoding="utf-8")
    errs = []
    for m in re.finditer(r'class=\\?"pop[^"]*\bf-(ice|sage|sand)\b', src):
        errs.append("sorgente: finestra con tinta: " + m.group(0))
    url = (d / "index.html").as_uri()
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="reduce")
        await ctx.route(re.compile(r"https?://.*"), lambda q: q.abort())
        pg = await ctx.new_page()
        await pg.goto(url + "#pannello")
        await pg.wait_for_timeout(200)
        routes = await pg.evaluate(
            "()=>[...new Set([...document.querySelectorAll('#side a[href^=\"#\"]')].map(a=>a.getAttribute('href').slice(1)))]"
        )
        routes += [
            "settimana", "risultati", "sistemare", "colloquio-gardini", "offerta-coop", "cv-rossi",
            "impostazioni-generale", "impostazioni-fonti", "impostazioni-valutazione", "impostazioni-candidature",
            "impostazioni-notifiche", "impostazioni-ai", "impostazioni-ai-ruoli", "impostazioni-ai-modelli",
            "impostazioni-sicurezza", "impostazioni-manutenzione", "impostazioni-registro", "impostazioni-avanzate",
            "annunci-rossi", "candidature-gardini",
        ]
        seen = 0
        for r in dict.fromkeys(routes):
            await pg.goto(url + "#" + r)
            await pg.wait_for_timeout(150)
            for e in await pg.evaluate(FIND):
                seen += 1
                where = "#%s «%s»" % (r, e["t"])
                if len(e["cls"]) != 1:
                    errs.append(where + ": più tinte " + str(e["cls"]))
                    continue
                if e["pop"] or not e["box"]:
                    errs.append(where + ": tinta fuori da un riquadro di pagina")
                    continue
                m = meaning(e["t"])
                if m is None:
                    errs.append(where + ": titolo non nel catalogo di tinte.py (decidi il significato)")
                elif TINTA[m] != e["cls"][0]:
                    errs.append("%s: %s ma il significato è «%s» (%s)" % (where, e["cls"][0], m, TINTA[m]))
        await b.close()
    print("riquadri con tinta controllati:", seen, "su", len(dict.fromkeys(routes)), "rotte; errori:", len(errs))
    for x in errs:
        print("-", x)
    return 1 if errs else 0


sys.exit(asyncio.run(main()))
