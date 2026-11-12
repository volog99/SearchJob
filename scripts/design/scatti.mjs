// Schermate di pagine a più larghezze, con l'utente delle prove. Uso: SCRIPT=scatti.mjs scripts/misure.sh
// PAGES=/annunci,/candidature  WIDTHS=390,1024,1366  OUT=cartella (default: /tmp/searchjob-scatti)
// Stampa una riga per schermata con la larghezza dello scorrimento orizzontale (0 = nessuno).
import { mkdirSync } from "node:fs"
import { createRequire } from "node:module"

const require = createRequire(`${process.cwd()}/`)
const { chromium } = require("@playwright/test")
const WEB = process.env.WEB ?? "http://localhost:5173"
const API = process.env.API ?? "http://localhost:8000"
const OUT = process.env.OUT ?? "/tmp/searchjob-scatti"
const pages = (process.env.PAGES ?? "/").split(",")
const widths = (process.env.WIDTHS ?? "390,1024,1366").split(",").map(Number)
mkdirSync(OUT, { recursive: true })

const body = new URLSearchParams({
  username: process.env.FIRST_SUPERUSER,
  password: process.env.FIRST_SUPERUSER_PASSWORD,
})
const t = (await (await fetch(`${API}/api/v1/login/access-token`, { method: "POST", body })).json()).access_token
{
  const headers = { Authorization: `Bearer ${t}`, "Content-Type": "application/json" }
  const st = await (await fetch(`${API}/api/v1/vault/status`, { headers })).json()
  const password = process.env.E2E_VAULT_PASSWORD ?? "password-e2e-123"
  if (!st.unlocked)
    await fetch(`${API}/api/v1/vault/${st.initialized ? "unlock" : "setup"}`, { method: "POST", headers, body: JSON.stringify({ password }) })
}
const browser = await chromium.launch(process.env.PW_CHROMIUM ? { executablePath: process.env.PW_CHROMIUM } : {})
for (const w of widths) {
  const ctx = await browser.newContext({ viewport: { width: w, height: 900 } })
  await ctx.addInitScript((v) => localStorage.setItem("access_token", v), t)
  const page = await ctx.newPage()
  for (const path of pages) {
    await page.goto(`${WEB}${path}`, { waitUntil: "networkidle" })
    await page.waitForTimeout(500)
    // contenitori con scorrimento orizzontale interno o pagina più larga della finestra
    const over = await page.evaluate(() => {
      const els = [...document.querySelectorAll("main *")].filter(
        (e) => e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflowX !== "visible",
      )
      // il primo elemento che esce a destra della finestra (per trovare chi allarga la pagina)
      const wide = [...document.querySelectorAll("body *")].find((e) => e.getBoundingClientRect().right > innerWidth + 2)
      const tag = (e) => `${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""}[${(e.getAttribute("class") ?? "").slice(0, 50)}]`
      const who = wide ? `${tag(wide)} < ${tag(wide.parentElement)} right=${Math.round(wide.getBoundingClientRect().right)}` : ""
      return { page: document.documentElement.scrollWidth - innerWidth, inner: els.length, wide: who }
    })
    const file = `${OUT}/${path.replace(/\W+/g, "_") || "home"}-${w}.png`
    await page.screenshot({ path: file, fullPage: false })
    console.log(w, path, JSON.stringify(over), file)
  }
  await ctx.close()
}
await browser.close()
