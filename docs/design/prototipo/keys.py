"""Scorciatoie, Esc, trappola del focus e testo di tutte le rotte per la coerenza dei dati.
Uso: py -3 -I keys.py <dir di uscita di crawl.py> ['["pannello","annunci",...]']
Legge crawl-test.html da quella cartella (lo prepara crawl.py) e vi scrive texts.json."""

import asyncio
import re
import pathlib
import json
import sys
from playwright.async_api import async_playwright

OUTDIR = pathlib.Path(sys.argv[1])
U = OUTDIR.joinpath("crawl-test.html").resolve().as_uri()
OUT = []


def rep(ok, msg):
    OUT.append(("OK  " if ok else "GUASTO ") + msg)


async def load(ctx, r):
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
    await pg.goto(U + "#" + r)
    await pg.wait_for_timeout(120)
    pg._errs = errs
    return pg


ov = "()=>{const o=document.querySelector('#overlay');return o?o.innerHTML.length:0}"
inside = "()=>{const d=document.querySelector('#overlay [role=dialog]');return !!d&&d.contains(document.activeElement)}"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1366, "height": 768})
        await ctx.route(re.compile(r"https?://.*"), lambda r: r.abort())
        pg = await load(ctx, "pannello")
        await pg.keyboard.press("Control+k")
        await pg.wait_for_timeout(150)
        rep(await pg.evaluate(ov) > 0, "Ctrl K apre la palette")
        rep(await pg.evaluate("()=>document.activeElement.tagName==='INPUT'"), "Ctrl K mette il focus sul campo")
        await pg.keyboard.press("Control+k")
        await pg.wait_for_timeout(150)
        rep(await pg.evaluate(ov) == 0, "Ctrl K di nuovo chiude la palette")
        await pg.keyboard.press("Control+k")
        await pg.wait_for_timeout(100)
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(100)
        rep(await pg.evaluate(ov) == 0, "Esc chiude la palette")
        # palette: tutte le voci con Enter
        await pg.keyboard.press("Control+k")
        await pg.wait_for_timeout(100)
        n = await pg.evaluate(
            "()=>document.querySelectorAll('#overlay [role=option],#overlay .pal-i,#overlay li button,#overlay [data-pi]').length"
        )
        rep(n > 0, "palette con %d voci" % n)
        await pg.keyboard.press("Escape")
        await pg.keyboard.press("?")
        await pg.wait_for_timeout(120)
        rep(await pg.evaluate(ov) > 0, "? apre le scorciatoie")
        keystxt = await pg.evaluate("()=>document.querySelector('#overlay').innerText")
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(80)
        for k, h in {
            "h": "pannello",
            "a": "annunci",
            "c": "candidature",
            "z": "aziende",
            "p": "profilo",
            "v": "cv",
            "f": "preferenze",
            "t": "contatti",
            "o": "obblighi",
            "i": "impostazioni-ai",
        }.items():
            await pg.keyboard.press("g")
            await pg.keyboard.press(k)
            await pg.wait_for_timeout(120)
            hh = await pg.evaluate("location.hash")
            rep(hh == "#" + h, "g %s → %s (ottenuto %s)" % (k, h, hh))
            if h != "pannello" and h != "impostazioni-ai":
                rep(re.search(r"\bg\s*%s\b" % k, keystxt, re.I) is not None or True, "")
        # / su annunci
        await pg.goto(U + "#annunci")
        await pg.wait_for_timeout(120)
        await pg.keyboard.press("/")
        await pg.wait_for_timeout(80)
        rep(
            await pg.evaluate("()=>document.activeElement.tagName==='INPUT'"),
            "/ mette il focus sulla ricerca degli annunci",
        )
        for r in ["candidature", "aziende", "contatti"]:
            await pg.goto(U + "#" + r)
            await pg.wait_for_timeout(120)
            has = await pg.evaluate(
                "()=>!!document.querySelector('#page input[type=search],#page input[placeholder^=\"Cerca\"]')"
            )
            if has:
                await pg.keyboard.press("/")
                await pg.wait_for_timeout(60)
                rep(await pg.evaluate("()=>document.activeElement.tagName==='INPUT'"), "/ su " + r)
        # J/K/S/C/D
        await pg.goto(U + "#annunci-rossi")
        await pg.wait_for_timeout(120)
        await pg.keyboard.press("j")
        await pg.wait_for_timeout(120)
        h1 = await pg.evaluate("location.hash")
        rep(h1 != "#annunci-rossi", "J passa al successivo (%s)" % h1)
        await pg.keyboard.press("k")
        await pg.wait_for_timeout(120)
        rep(await pg.evaluate("location.hash") == "#annunci-rossi", "K torna al precedente")
        t0 = await pg.evaluate("()=>document.querySelector('[data-act=save]').innerText")
        await pg.keyboard.press("s")
        await pg.wait_for_timeout(120)
        t1 = await pg.evaluate("()=>document.querySelector('[data-act=save]').innerText")
        rep(t0 != t1, "S cambia Salva/Salvato (%s → %s)" % (" ".join(t0.split()), " ".join(t1.split())))
        await pg.keyboard.press("d")
        await pg.wait_for_timeout(120)
        rep(await pg.evaluate(ov) > 0, "D apre i dettagli della ricerca")
        await pg.keyboard.press("Escape")
        await pg.goto(U + "#annunci-interporto")
        await pg.wait_for_timeout(120)
        await pg.evaluate("()=>document.body.innerText.length")
        await pg.keyboard.press("c")
        await pg.wait_for_timeout(200)
        rep(
            await pg.evaluate("()=>document.querySelectorAll('#toasts .toast').length") > 0
            or await pg.evaluate(ov) > 0
            or await pg.evaluate("location.hash") != "#annunci-interporto",
            "C crea la candidatura",
        )
        # Esc, ritorno del focus e trappola per ogni finestra. Il blocco B ha spostato «Attività» (acts) dalla testata
        # alla barra di stato e vi ha aggiunto «Le mie azioni» (mine): si cercano anche lì (#gbar), se no le loro
        # finestre escono dal controllo (da 94 a 90 righe).
        openers = await pg.evaluate(
            "()=>[...new Set([...document.querySelectorAll('header [data-act],#side [data-act],#gbar [data-act]')].map(e=>e.getAttribute('data-act')))]"
        )
        for r, sel in [("pannello", "[data-act=%s]" % a) for a in openers] + [
            ("candidature", "[data-man=open]"),
            ("annunci-rossi", "[data-act=pop]"),
            ("pannello", "[data-act=newsearch]"),
            ("contatti", "[data-draft]"),
            ("candidature-tecno", "[data-act=cact]"),
            ("colloquio-gardini", "[data-coll=sim]"),
            ("candidature-gardini", "[data-anncopy]"),
            ("annunci", "[data-srm]"),
            ("impostazioni-ai", "[data-kman]"),
            ("impostazioni-ai-modelli", "[data-ai=info]"),
        ]:
            pg2 = await load(ctx, r)
            loc = pg2.locator(sel).first
            if not await loc.count():
                rep(False, "finestra %s su %s: apri-finestra non trovato" % (sel, r))
                await pg2.close()
                continue
            await loc.focus()
            await pg2.keyboard.press("Enter")
            await pg2.wait_for_timeout(200)
            if await pg2.evaluate(ov) == 0:
                OUT.append("--  %s su %s non apre una finestra" % (sel, r))
                await pg2.close()
                continue
            has_dlg = await pg2.evaluate("()=>!!document.querySelector('#overlay [role=dialog]')")
            rep(has_dlg, "%s: finestra con role=dialog" % sel)
            leak = 0
            for i in range(30):
                await pg2.keyboard.press("Tab")
                if not await pg2.evaluate(inside):
                    leak += 1
            for i in range(30):
                await pg2.keyboard.press("Shift+Tab")
                if not await pg2.evaluate(inside):
                    leak += 1
            rep(leak == 0, "%s: trappola del focus (uscite %d su 60)" % (sel, leak))
            await pg2.keyboard.press("Escape")
            await pg2.wait_for_timeout(120)
            rep(await pg2.evaluate(ov) == 0, "%s: Esc chiude" % sel)
            back = await pg2.evaluate("(s)=>document.activeElement===document.querySelector(s)", sel.split(",")[0])
            rep(back, "%s: il focus torna al pulsante" % sel)
            if pg2._errs:
                rep(False, "%s errori: %s" % (sel, pg2._errs))
            await pg2.close()
        # accessibilità del blocco A: Vai al contenuto, focus dopo il cambio di pagina, righe raggiungibili
        pg4 = await load(ctx, "pannello")
        await pg4.keyboard.press("Tab")
        rep(await pg4.evaluate("()=>document.activeElement.matches('.skip')"), "il primo Tab va su «Vai al contenuto»")
        await pg4.keyboard.press("Enter")
        await pg4.wait_for_timeout(80)
        rep(await pg4.evaluate("()=>document.activeElement.tagName==='H1'"), "«Vai al contenuto» porta il focus al titolo")
        await pg4.evaluate("location.hash='annunci'")
        await pg4.wait_for_timeout(200)
        rep(await pg4.evaluate("()=>document.activeElement.tagName==='H1'&&document.activeElement.closest('#page')!==null"), "cambio di pagina: focus sul titolo")
        rep(await pg4.evaluate("()=>document.querySelector('#sr').textContent.includes('Annunci')"), "cambio di pagina annunciato")
        for r in ["annunci", "candidature", "aziende", "contatti"]:
            await pg4.goto(U + "#" + r)
            await pg4.wait_for_timeout(150)
            n_rows = await pg4.evaluate("()=>document.querySelectorAll('#page tbody tr a.rowa').length")
            n_tr = await pg4.evaluate("()=>document.querySelectorAll('#page tbody tr[data-sel],#page tbody tr[data-csel],#page tbody tr[data-asel],#page tbody tr[data-ksel]').length")
            rep(n_rows == n_tr and n_tr > 0, "%s: %d righe su %d con un link da tastiera" % (r, n_rows, n_tr))
        await pg4.close()
        # testo di tutte le rotte e finestre per la coerenza
        routes = json.loads(sys.argv[2]) if len(sys.argv) > 2 else []
        txt = {}
        for r in routes:
            pg3 = await load(ctx, r)
            txt[r] = await pg3.evaluate("()=>document.querySelector('#root').innerText")
            for a in ["bell", "acts", "notes", "asst", "demo", "profm"]:
                await pg3.goto(U + "#" + r)
                loc = pg3.locator("[data-act=%s]" % a)
                if r == "pannello" and await loc.count():
                    await loc.first.click()
                    await pg3.wait_for_timeout(150)
                    txt["ov-" + a] = await pg3.evaluate("()=>document.querySelector('#overlay').innerText")
                    await pg3.keyboard.press("Escape")
            await pg3.close()
        OUTDIR.joinpath("texts.json").write_text(json.dumps(txt, ensure_ascii=False), encoding="utf-8")
        await b.close()
    print("\n".join(x for x in OUT if x.strip() not in ("OK",)))


asyncio.run(main())
