// Analisi eseguita nella pagina (passata a page.evaluate): usata da sweep.mjs e onboarding.mjs.
// ---------- analisi eseguita nella pagina ----------
export function inspect(phone) {
  const vw = document.documentElement.clientWidth
  const devtools = (el) => el.closest?.("[class*=tsqd],[class*=TanStack],[id*=devtools]")
  const visible = (el) => {
    const r = el.getBoundingClientRect()
    if (r.width < 1 || r.height < 1) return false
    const st = getComputedStyle(el)
    return st.visibility !== "hidden" && st.display !== "none" && Number(st.opacity) > 0.05
  }
  const sel = (el) => {
    const parts = []
    let e = el
    for (let i = 0; e && e.nodeType === 1 && i < 4 && e !== document.body; i++, e = e.parentElement) {
      let p = e.tagName.toLowerCase()
      const tid = e.getAttribute("data-testid")
      if (e.id) p += `#${e.id}`
      else if (tid) p += `[data-testid=${tid}]`
      else {
        const slot = e.getAttribute("data-slot")
        if (slot) p += `[data-slot=${slot}]`
        else if (typeof e.className === "string" && e.className.trim())
          p += "." + e.className.trim().split(/\s+/).filter((c) => !c.includes(":") && !c.includes("[")).slice(0, 2).join(".")
      }
      parts.unshift(p)
      if (e.id || tid) break
    }
    return parts.join(" > ")
  }
  const txt = (el) => (el.innerText ?? el.textContent ?? "").replace(/\s+/g, " ").trim()
  const out = { overflow: null, truncated: [], noLabel: [], disabled: [], english: [], placeholders: [],
    small: [], links: [], blank: false, notFound: false, errorComp: false, textLen: 0 }

  out.textLen = txt(document.body).length
  out.blank = out.textLen < 15
  out.notFound = !!document.querySelector("[data-testid=not-found]")
  out.errorComp = !!document.querySelector("[data-testid=error-component]")

  // scroll orizzontale
  const sw = document.documentElement.scrollWidth
  if (sw > vw + 1) {
    const culprits = []
    for (const el of document.querySelectorAll("body *")) {
      if (devtools(el) || !visible(el)) continue
      const r = el.getBoundingClientRect()
      if (r.right > vw + 1 && r.width < sw + 5) {
        // salta se un antenato contiene lo scorrimento
        let a = el.parentElement, clipped = false
        while (a && a !== document.body) {
          const o = getComputedStyle(a).overflowX
          if (o !== "visible") { clipped = true; break }
          a = a.parentElement
        }
        if (!clipped) culprits.push({ el, sel: sel(el), right: Math.round(r.right), text: txt(el).slice(0, 60) })
      }
    }
        // si tengono i più esterni: un elemento il cui genitore sborda già è una conseguenza
    const set = new Set(culprits.map((c) => c.el))
    const top = culprits.filter((c) => !set.has(c.el.parentElement)).map(({ el, ...c }) => c)
    out.overflow = { scrollWidth: sw, viewport: vw, culprits: top.slice(0, 6) }
  }

  // testi tagliati, inglese, segnaposto
  const EN = /\b(Submit|Save|Cancel|Loading|Settings|Dashboard|Password|Sign ?in|Sign ?up|Sign ?out|Log ?in|Log ?out|Logout|Items?|Name|Email|Delete|Edit|Search|Close|Next|Previous|Back|Update|Create|Remove|Confirm|Error|Success|Welcome|Users?|Profile|Home|Upload|Download|Send|Reset|Forgot|Account|Admin|Toggle|Open|No results|Not Found|Select|Choose|Required|Optional|Add new|View|More|Show|Hide|Copy|Copied|Today|Yesterday|Untitled|Unknown|None|Actions|Status|Date)\b/
  const PH = /(arriv[ao] (nella|con la) Fase|Fase \d+|TODO|FIXME|Lorem ipsum|placeholder|in arrivo|prossimamente|non ancora disponibile|coming soon)/i
  const seenText = new Set()
  for (const el of document.querySelectorAll("body *")) {
    if (devtools(el) || ["SCRIPT", "STYLE", "NOSCRIPT", "SVG", "PATH", "CODE", "PRE"].includes(el.tagName)) continue
    const direct = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join(" ").replace(/\s+/g, " ").trim()
    const attrs = ["placeholder", "aria-label", "title"].map((a) => el.getAttribute(a)).filter(Boolean)
    if (!direct && !attrs.length) continue
    if (!visible(el)) continue
    for (const t of [direct, ...attrs]) {
      if (!t) continue
      const m = t.match(EN)
      if (m && !seenText.has("en" + t)) { seenText.add("en" + t); out.english.push({ word: m[0], text: t.slice(0, 90), sel: sel(el) }) }
      const p = t.match(PH)
      if (p && !seenText.has("ph" + t)) { seenText.add("ph" + t); out.placeholders.push({ match: p[0], text: t.slice(0, 120), sel: sel(el) }) }
    }
    if (!direct || ["TEXTAREA", "INPUT", "SELECT"].includes(el.tagName)) continue // i campi scorrono da soli
    const st = getComputedStyle(el)
    const rr = el.getBoundingClientRect()
    if ((typeof el.className === "string" && el.className.includes("sr-only")) || rr.width <= 2 || rr.height <= 2) continue // solo per lettori di schermo
    const hClip = el.scrollWidth > el.clientWidth + 1 && (st.overflowX !== "visible" || st.textOverflow === "ellipsis")
    const vClip = el.scrollHeight > el.clientHeight + 1 && (st.overflowY !== "visible" || st.webkitLineClamp !== "none")
    if ((hClip || vClip) && el.clientWidth > 0) {
      let titled = false
      for (let a = el, i = 0; a && i < 4; a = a.parentElement, i++)
        if (a.getAttribute?.("title") || a.getAttribute?.("data-state") === "closed" && a.getAttribute?.("data-slot")?.includes("tooltip")) titled = true
      if (!titled) out.truncated.push({ sel: sel(el), text: txt(el).slice(0, 100), how: hClip ? "orizzontale" : "verticale" })
    }
  }

  // pulsanti e target tattili
  const INTERACTIVE = "a[href],button,[role=button],[role=tab],[role=switch],[role=checkbox],[role=menuitem],[role=combobox],input:not([type=hidden]),select,textarea,summary"
  for (const el of document.querySelectorAll(INTERACTIVE)) {
    if (devtools(el) || !visible(el)) continue
    const label = (txt(el) || [...(el.labels ?? [])].map((l) => l.textContent).join(" ").trim() || el.getAttribute("aria-label") || el.getAttribute("title") || el.getAttribute("aria-labelledby") || "").trim()
    const isBtn = el.tagName === "BUTTON" || el.getAttribute("role") === "button"
    if (isBtn && !label && !el.querySelector("[aria-label],[title],.sr-only")) out.noLabel.push({ sel: sel(el), html: el.outerHTML.slice(0, 140) })
    if (isBtn && (el.disabled || el.getAttribute("aria-disabled") === "true")) {
      let why = el.getAttribute("title") || el.getAttribute("aria-describedby")
      for (let a = el.parentElement, i = 0; !why && a && i < 2; a = a.parentElement, i++) why = a.getAttribute("title")
      if (!why) out.disabled.push({ sel: sel(el), text: label.slice(0, 60) })
    }
    if (phone) {
      const r = el.getBoundingClientRect()
      const inlineText = el.tagName === "A" && getComputedStyle(el).display === "inline"
      if ((r.width < 32 || r.height < 32) && !inlineText && !(el.tagName === "INPUT" && ["checkbox", "radio"].includes(el.type) && el.closest("label")))
        out.small.push({ sel: sel(el), size: `${Math.round(r.width)}×${Math.round(r.height)}`, text: label.slice(0, 40) })
    }
    if (el.tagName === "A") {
      const href = el.getAttribute("href")
      if (href) out.links.push({ href, text: label.slice(0, 50), sel: sel(el) })
    }
  }
  return out
}

