// Screenshot di ogni route × 1366/390 (profilo pieno, o vuoto con --vuoto) con l'ambiente di prova di env-design.sh.
// Uso: source scripts/design/env-design.sh && node scripts/design/screenshot.mjs --out=<cartella> [--only=/annunci,/cv] [--vuoto]
// --only accetta anche pagine fuori elenco (es. /componenti, che richiede «dettagli tecnici» attivi).
// Per ogni schermata stampa overflow, testi tagliati senza `title`, altezza, errori in console e caratteri Plex caricati.
import { createRequire } from "node:module"
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { inspect } from "./inspect.mjs"

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..")
const require = createRequire(path.join(REPO, "frontend", "package.json"))
const { chromium } = require("playwright")
const WEB = process.env.WEB ?? "http://localhost:5174"
const API = process.env.API ?? "http://localhost:8010"
const USER = process.env.FIRST_SUPERUSER
const PASS = process.env.FIRST_SUPERUSER_PASSWORD
const VAULT = process.env.VAULT_PASSWORD
if (!USER || !PASS || !VAULT) { console.error("Prima: source scripts/design/env-design.sh (con AUDIT_PASSWORD)"); process.exit(1) }

const args = Object.fromEntries(process.argv.slice(2).map((a) => a.replace(/^--/, "").split("=")))
const OUT = path.resolve(args.out ?? path.join(REPO, "data/design/screenshot"))
fs.mkdirSync(OUT, { recursive: true })
const only = args.only ? args.only.split(",") : null
const vuoto = "vuoto" in args

const PUBLIC = ["/login", "/signup", "/recover-password"]
const LAYOUT = ["/", "/annunci", "/risultati", "/candidature", "/offerte", "/aziende", "/contatti", "/obblighi",
  "/profilo", "/cv", "/preferenze", "/collegamenti", "/connettori", "/settings", "/settings/sicurezza", "/settings/ai",
  "/settings/ricerca", "/admin", "/errori", "/pagina-che-non-esiste"]
const VIEWPORTS = { desktop: { width: 1366, height: 768 }, phone: { width: 390, height: 844 } }
const slug = (r) => (r === "/" ? "pannello" : r.replace(/^\//, "").replace(/[/?=&#]/g, "_"))

async function settle(page) {
  await page.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {})
  await page.waitForTimeout(800)
}

async function login(context) {
  const page = await context.newPage()
  await page.goto(`${WEB}/login`)
  await page.getByTestId("email-input").fill(USER)
  await page.getByTestId("password-input").fill(PASS)
  await page.getByRole("button", { name: "Accedi", exact: true }).click()
  await page.waitForFunction(() => localStorage.getItem("access_token") !== null, null, { timeout: 15000 })
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  const headers = { Authorization: `Bearer ${token}` }
  const st = await (await page.request.get(`${API}/api/v1/vault/status`, { headers })).json()
  if (!st.unlocked) await page.request.post(`${API}/api/v1/vault/${st.initialized ? "unlock" : "setup"}`, { headers, data: { password: VAULT } })
  let profiles = await (await page.request.get(`${API}/api/v1/profiles/`, { headers })).json()
  profiles = Array.isArray(profiles) ? profiles : profiles.data
  let profile = profiles.find((p) => p.name.startsWith("Mario Finti")) ?? profiles[0]
  if (vuoto) {
    // profilo senza dati: nessun campo del profilo o delle preferenze è obbligatorio
    const name = `Vuoto ${Date.now().toString(36)}`
    const res = await page.request.post(`${API}/api/v1/profiles/`, { headers, data: { name } })
    if (res.ok()) profile = await res.json()
    else console.log(`profilo vuoto non creato (${res.status()}): si usa «${profile?.name}»`)
  }
  await page.close()
  return profile
}

// caratteri davvero caricati (document.fonts) e famiglia del body
const fonts = () => ({
  body: getComputedStyle(document.body).fontFamily.split(",")[0].replace(/"/g, ""),
  loaded: [...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family).filter((v, i, a) => a.indexOf(v) === i),
})

const results = []
async function shot(page, errors, name, vp, route) {
  const file = path.join(OUT, `${name}-${vp}.png`)
  await page.screenshot({ path: file, fullPage: true })
  const info = await page.evaluate(inspect, vp === "phone").catch((e) => ({ err: String(e) }))
  const f = await page.evaluate(fonts).catch(() => ({ body: "?", loaded: [] }))
  const height = await page.evaluate(() => document.documentElement.scrollHeight)
  const plex = f.loaded.some((x) => /IBM Plex Sans/.test(x)) && /IBM Plex Sans/.test(f.body)
  const rec = { route, vp, overflow: info.overflow, truncated: (info.truncated ?? []).slice(0, 8), small: (info.small ?? []).slice(0, 5),
    height, console: errors.splice(0), fonts: f, plex }
  results.push(rec)
  console.log(`${name} ${vp}: overflow: ${rec.overflow ? "SI" : "no"} trunc=${rec.truncated.length} altezza=${height} console=${rec.console.length} plex=${plex ? "ok" : "NO"}`)
}

function watch(page, errors) {
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text().slice(0, 200)) })
  page.on("pageerror", (e) => errors.push(String(e).slice(0, 200)))
}

const browser = await chromium.launch({ headless: true, args: ["--disable-gpu", "--no-first-run"] })
try {
  for (const [vp, viewport] of Object.entries(VIEWPORTS)) {
    const phone = vp === "phone"
    const anon = await browser.newContext({ viewport, isMobile: phone, hasTouch: phone, locale: "it-IT" })
    const ap = await anon.newPage()
    const aerr = []
    watch(ap, aerr)
    for (const r of PUBLIC) if (!only || only.includes(r)) {
      await ap.goto(WEB + r, { waitUntil: "load", timeout: 30000 }); await settle(ap); await shot(ap, aerr, slug(r), vp, r)
    }
    await anon.close()

    const ctx = await browser.newContext({ viewport, isMobile: phone, hasTouch: phone, locale: "it-IT" })
    const profile = await login(ctx)
    const page = await ctx.newPage()
    const errors = []
    watch(page, errors)
    await page.goto(WEB + "/"); await settle(page)
    if (profile) await page.evaluate((id) => localStorage.setItem("searchjob.activeProfile", id), profile.id)
    // Con --only si possono chiedere anche pagine fuori elenco (es. /componenti, visibile solo con «dettagli tecnici»).
    const extra = (only ?? []).filter((r) => !PUBLIC.includes(r) && !LAYOUT.includes(r))
    for (const r of LAYOUT.concat(extra)) if (!only || only.includes(r)) {
      try {
        await page.goto(WEB + r, { waitUntil: "load", timeout: 30000 }); await settle(page); await shot(page, errors, slug(r), vp, r)
        if (r === "/annunci") {
          const first = page.locator("main a[href*='/annunci?'], main [data-testid=job-row], main table tbody tr, main [role=listitem]").first()
          if (await first.count()) { await first.click({ timeout: 3000 }).catch(() => {}); await settle(page); await shot(page, errors, "annunci-dettaglio", vp, r) }
        }
        if (r === "/" && phone) {
          const trig = page.getByRole("button", { name: /menu|barra laterale|sidebar/i }).first()
          if (await trig.count()) { await trig.click(); await page.waitForTimeout(600); await shot(page, errors, "barra-laterale-aperta", vp, r); await page.keyboard.press("Escape") }
        }
      } catch (e) { console.log(`${r} ${vp}: ERRORE ${String(e).slice(0, 160)}`) }
    }
    await ctx.close()
  }
} finally {
  await browser.close()
}
fs.writeFileSync(path.join(OUT, "ispezione.json"), JSON.stringify(results, null, 1))
const bad = results.filter((r) => r.overflow || r.console.length || !r.plex)
console.log(`fatto: ${results.length} schermate in ${OUT}; da guardare: ${bad.length}`)
