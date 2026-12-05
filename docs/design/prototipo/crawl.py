"""Crawler del prototipo: clicca ogni elemento cliccabile da stato pulito e segnala i guasti.
Uso: py -3 -I crawl.py <dir prototipo> [solo_rotta] [--out <dir>]
Scrive crawl-test.html e crawl-out.json in --out (predefinita: <temp>/searchjob-prototipo), mai nel repo."""

import sys
import asyncio
import json
import re
import pathlib
import tempfile
from playwright.async_api import async_playwright

ARGS = sys.argv[1:]
OUTDIR = pathlib.Path(tempfile.gettempdir()) / "searchjob-prototipo"
if "--out" in ARGS:
    i = ARGS.index("--out")
    OUTDIR = pathlib.Path(ARGS[i + 1])
    del ARGS[i : i + 2]
OUTDIR.mkdir(parents=True, exist_ok=True)
D = pathlib.Path(ARGS[0])
ONLY = ARGS[1] if len(ARGS) > 1 else None
src = (D / "index.html").read_text(encoding="utf-8")
i = src.rfind("render();\n}")
src = src[:i] + "render();\nwindow.__T={AN,S,COI,CTI,C,CT,G,cands,TITLE,ALIAS};\n}" + src[i + len("render();\n}") :]
T = OUTDIR / "crawl-test.html"
T.write_text(src, encoding="utf-8")
URL = T.resolve().as_uri()

ENUM = r"""(scope)=>{const root=scope?document.querySelector(scope):document;if(!root)return [];
const vis=e=>{if(!e.getClientRects().length)return false;const s=getComputedStyle(e);return s.visibility!=='hidden'&&s.display!=='none'};
const sel='a,button,[role=button],[role=tab],[role=radio],[role=menuitem],[role=option],[role=switch],[role=checkbox],[onclick],summary,[data-act],[data-g],[data-z]';
let L=[...root.querySelectorAll(sel)].filter(e=>vis(e)&&!e.disabled&&!e.closest('#sprite'));
L=L.filter(e=>!L.some(o=>o!==e&&o.contains(e))&&!e.matches('.skip'));
return L.map((e,i)=>{e.setAttribute('data-crawl',(scope?'o':'p')+i);const r=e.getBoundingClientRect();
 const da=[...e.attributes].filter(a=>a.name.startsWith('data-')&&a.name!=='data-crawl').map(a=>a.name+'='+a.value).join(' ');
 return {id:(scope?'o':'p')+i,tag:e.tagName.toLowerCase(),txt:(e.innerText||e.getAttribute('aria-label')||e.title||'').trim().replace(/\s+/g,' ').slice(0,60),
 href:e.getAttribute('href'),da,reg:e.closest('#side')?'side':e.closest('header,.hd,#hd')?'head':e.closest('#overlay')?'ov':'page',tgt:e.getAttribute('target')}})}"""

STATE = r"""()=>{const r=document.querySelector('#root');const ov=document.querySelector('#overlay');
let h=0;const s=document.body.innerHTML;for(let i=0;i<s.length;i+=7)h=(h*31+s.charCodeAt(i))|0;
const mn=document.querySelector('#ai-menu');return {hash:location.hash,ov:(ov?ov.innerHTML.length:0)+(mn?100000:0),toasts:document.querySelectorAll('#toasts .toast').length,dom:h,len:s.length,
 focus:document.activeElement&&(document.activeElement.id||document.activeElement.tagName),
 scroll:(document.querySelector('#page')||{}).scrollTop||0,wy:scrollY,
 toastTxt:[...document.querySelectorAll('#toasts .toast')].map(t=>t.innerText).join(' | ')}}"""

CHECK = r"""()=>{const h=location.hash.slice(1);if(!h)return null;const T=window.__T;const r=parse();
if(r.base==='pannello'&&!/^pannello$/.test(h))return 'rotta inesistente → pannello: #'+h;
if(r.arg){if(/^(profilo|preferenze|obblighi|admin|impostazioni-.+)$/.test(r.base)){if(!document.getElementById(r.base+'-'+r.arg)&&!document.getElementById(T.ALIAS[r.base+'-'+r.arg]||'@@'))return 'ancora inesistente: #'+h}
 else{const ok={annunci:T.AN,cv:T.AN,aziende:T.COI,contatti:T.CTI}[r.base];if(ok&&!ok[r.arg])return 'id inesistente: #'+h;
 if(r.base==='candidature'&&!T.cands().some(c=>c.id===r.arg))return 'candidatura inesistente: #'+h}}
const pg=document.querySelector('#page');if(pg&&/Da disegnare/.test(pg.innerText))return 'segnaposto «Da disegnare»: #'+h;return null}"""


PT = r"""(id)=>{const e=document.querySelector('[data-crawl="'+id+'"]');const r=e.getBoundingClientRect();
for(let y=r.top+4;y<r.bottom;y+=24)for(let x=r.left+4;x<r.right;x+=24){const h=document.elementFromPoint(x,y);if(h&&(h===e||e.contains(h)))return [x,y]}return null}"""


async def fresh(ctx, route):
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:160]))
    pg.on("console", lambda m: m.type == "error" and "net::" not in m.text and errs.append("console: " + m.text[:160]))
    await pg.goto(URL + "#" + route)
    await pg.wait_for_timeout(120)
    return pg, errs


async def click_and_diff(ctx, pg, errs, el, route):
    before = await pg.evaluate(STATE)
    loc = pg.locator('[data-crawl="%s"]' % el["id"])
    pops = []
    ctx.on("page", lambda p: pops.append(p))
    try:
        await loc.scroll_into_view_if_needed(timeout=800)
        await pg.wait_for_timeout(60)
        await loc.click(timeout=1200)
    except Exception as ex:
        pt = await pg.evaluate(PT, el["id"])
        if not pt:
            return {"fault": "clic impossibile: " + str(ex).split("\n")[0][:120]}
        await pg.mouse.click(pt[0], pt[1])
    await pg.wait_for_timeout(260)
    if pops:
        u = pops[0].url
        await pops[0].close()
        return {"effect": "nuova scheda " + u[:60]}
    after = await pg.evaluate(STATE)
    eff = []
    if after["hash"] != before["hash"]:
        eff.append("hash " + after["hash"])
    if after["ov"] != before["ov"]:
        eff.append("overlay %d→%d" % (before["ov"], after["ov"]))
    if after["toasts"] > before["toasts"]:
        eff.append("toast «%s»" % after["toastTxt"][:90])
    if after["dom"] != before["dom"] and not eff:
        eff.append("DOM cambiato")
    if not eff and (after["scroll"] != before["scroll"] or after["wy"] != before["wy"]):
        eff.append("scroll")
    if not eff and after["focus"] != before["focus"]:
        eff.append("focus→" + str(after["focus"]))
    res = {"effect": ", ".join(eff)}
    if not eff:
        res["fault"] = "nessun effetto"
    if after["hash"] != before["hash"]:
        bad = await pg.evaluate(CHECK)
        if bad:
            res["fault"] = bad
    if el["href"] == "#":
        res["fault"] = "link «#» vuoto"
    if el["tag"] == "a" and el["href"] and el["href"].startswith("#") and len(el["href"]) > 1 and not eff:
        if after["hash"] == before["hash"] and el["href"] != before["hash"]:
            res["fault"] = "link %s senza cambio di hash" % el["href"]
    if errs:
        res["fault"] = (res.get("fault", "") + " " + "; ".join(errs)).strip()
    return res


async def crawl_route(ctx, route, seen_global, out):
    pg, errs = await fresh(ctx, route)
    bad = await pg.evaluate(CHECK)
    if bad:
        out.append({"route": route, "el": "pagina", "fault": bad})
    els = await pg.evaluate(ENUM, None)
    await pg.close()
    for el in els:
        key = (el["reg"], el["tag"], el["txt"], el["href"], el["da"])
        if el["reg"] in ("side", "head"):
            if key in seen_global:
                continue
            seen_global.add(key)
        async def one(el):
            pg, errs = await fresh(ctx, route)
            await pg.evaluate(ENUM, None)
            r = await click_and_diff(ctx, pg, errs, el, route)
            rec = {"route": route, "el": el, **r}
            out.append(rec)
            # secondo livello: elementi dentro la finestra appena aperta
            if "overlay 0→" in r.get("effect", ""):
                scope = "#ai-menu" if await pg.evaluate("!!document.querySelector('#ai-menu')") else "#overlay"
                sub = await pg.evaluate(ENUM, scope)
                await pg.close()
                for s in sub:
                    pg2, errs2 = await fresh(ctx, route)
                    await pg2.evaluate(ENUM, None)
                    l0 = pg2.locator('[data-crawl="%s"]' % el["id"])
                    await l0.scroll_into_view_if_needed()
                    await pg2.wait_for_timeout(60)
                    await l0.click()
                    await pg2.wait_for_timeout(200)
                    sub2 = await pg2.evaluate(ENUM, scope)
                    m = [x for x in sub2 if x["id"] == s["id"]]
                    if not m:
                        out.append({"route": route, "el": s, "via": el["txt"], "fault": "elemento non ritrovato"})
                        await pg2.close()
                        continue
                    r2 = await click_and_diff(ctx, pg2, errs2, m[0], route)
                    out.append({"route": route, "el": s, "via": el["txt"], **r2})
                    await pg2.close()
            else:
                await pg.close()

        for attempt in (1, 2):
            try:
                await one(el)
                break
            except Exception as ex:
                # Un crash di Chromium (memoria, dopo ~400 pagine nello stesso contesto) non è un guasto
                # del prototipo: contesto nuovo e si riprova una volta
                m = str(ex).lower()
                if not ("crash" in m or "has been closed" in m) or attempt == 2:
                    raise
                ctx = await ctx.browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="reduce")
                await ctx.route(re.compile(r"https?://.*"), lambda q: q.abort())


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg0 = None
        ctx0 = await b.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="reduce")
        await ctx0.route(re.compile(r"https?://.*"), lambda r: r.abort())
        pg0, _ = await fresh(ctx0, "pannello")
        base = await pg0.evaluate("()=>Object.keys(__T.TITLE)")
        sets = await pg0.evaluate(
            "()=>[...document.querySelectorAll('a')].length&&['impostazioni-generale','impostazioni-fonti','impostazioni-valutazione','impostazioni-candidature','impostazioni-notifiche','impostazioni-ai','impostazioni-ai-ruoli','impostazioni-ai-modelli','impostazioni-sicurezza','impostazioni-manutenzione','impostazioni-registro','impostazioni-avanzate']"
        )
        params = await pg0.evaluate(
            "()=>[...Object.keys(__T.AN).map(x=>'annunci-'+x),...__T.cands().map(c=>'candidature-'+c.id),'cv-rossi','colloquio-gardini','offerta-coop',...Object.keys(__T.COI).map(x=>'aziende-'+x),...Object.keys(__T.CTI).map(x=>'contatti-'+x)]"
        )
        await pg0.close()
        routes = base + sets + params
        if ONLY:
            routes = [r for r in routes if re.fullmatch(ONLY, r)]
        print("rotte", len(routes), flush=True)
        seen = set()
        out = []
        sem = asyncio.Semaphore(8)

        async def run(r):
            async with sem:
                ctx = await b.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="reduce")
                await ctx.route(re.compile(r"https?://.*"), lambda q: q.abort())
                try:
                    await crawl_route(ctx, r, seen, out)
                except Exception as ex:
                    out.append({"route": r, "el": "crawler", "fault": "eccezione " + str(ex)[:200]})
                await ctx.close()
                print("fatto", r, flush=True)

        await asyncio.gather(*[run(r) for r in routes])
        await b.close()
    (OUTDIR / "crawl-out.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    faults = [o for o in out if o.get("fault")]
    print("controllati", len(out), "su", len(routes), "rotte; guasti", len(faults))
    for f in faults:
        el = (
            f["el"]
            if isinstance(f["el"], str)
            else "%s «%s» %s %s" % (f["el"]["tag"], f["el"]["txt"], f["el"]["href"] or "", f["el"]["da"][:60])
        )
        print(
            "-",
            f["route"],
            "|",
            ("via «%s» | " % f["via"]) if f.get("via") else "",
            el,
            "|",
            f["fault"],
            "|",
            f.get("effect", ""),
        )


asyncio.run(main())
