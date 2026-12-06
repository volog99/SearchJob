// Misure di velocità della tappa T4 (spec 2026-11-11 §3). Uso: scripts/misure.sh (avvia build, preview e backend).
// Stampa una riga JSON: JS del primo caricamento del Pannello, richieste al minuto sul Profilo fermo, richieste
// al ritorno su una pagina già letta da meno di 30 s.
import { createRequire } from "node:module"
import { gzipSync } from "node:zlib"

const require = createRequire(`${process.cwd()}/`)
const { chromium } = require("@playwright/test")
const WEB = process.env.WEB ?? "http://localhost:5173"
const API = process.env.API ?? "http://localhost:8000"
const IDLE_MS = Number(process.env.IDLE_MS ?? 60000)

async function token() {
  const body = new URLSearchParams({
    username: process.env.FIRST_SUPERUSER,
    password: process.env.FIRST_SUPERUSER_PASSWORD,
  })
  const r = await fetch(`${API}/api/v1/login/access-token`, { method: "POST", body })
  if (!r.ok) throw new Error(`login ${r.status}`)
  const t = (await r.json()).access_token
  const headers = { Authorization: `Bearer ${t}`, "Content-Type": "application/json" }
  const st = await (await fetch(`${API}/api/v1/vault/status`, { headers })).json()
  if (!st.unlocked) {
    const action = st.initialized ? "unlock" : "setup"
    const password = process.env.E2E_VAULT_PASSWORD ?? "password-e2e-123"
    await fetch(`${API}/api/v1/vault/${action}`, { method: "POST", headers, body: JSON.stringify({ password }) })
  }
  return t
}

const isApi = (u) => u.startsWith(API)
const browser = await chromium.launch(
  process.env.PW_CHROMIUM ? { executablePath: process.env.PW_CHROMIUM } : {},
)
const t = await token()
const ctx = await browser.newContext()
await ctx.addInitScript((v) => localStorage.setItem("access_token", v), t)
const page = await ctx.newPage()

// 1. JS del primo caricamento del Pannello
let js = 0
let jsGz = 0
page.on("response", async (res) => {
  if (res.request().resourceType() !== "script") return
  try {
    const b = await res.body()
    js += b.length
    jsGz += gzipSync(b).length
    if (process.env.VERBOSE && b.length > Number(process.env.VERBOSE))
      console.error(Math.round(b.length / 1024), res.url().split("/").pop())
  } catch {}
})
await page.goto(`${WEB}/`, { waitUntil: "networkidle" })
if (process.env.ONLY_JS) { console.log(JSON.stringify({ firstJs: { kB: Math.round(js / 1024), gzipKB: Math.round(jsGz / 1024) } })); process.exit(0) }
const firstJs = { kB: Math.round(js / 1024), gzipKB: Math.round(jsGz / 1024) }

// 2. Richieste al minuto sul Profilo fermo (dopo 5 s di assestamento)
await page.goto(`${WEB}/profilo`, { waitUntil: "networkidle" })
await page.waitForTimeout(5000)
let idle = 0
const idleUrls = {}
const countIdle = (req) => {
  if (!isApi(req.url())) return
  idle++
  const u = req.url().slice(API.length).split("?")[0]
  idleUrls[u] = (idleUrls[u] ?? 0) + 1
}
page.on("request", countIdle)
if (process.env.VERBOSE) {
  page.on("framenavigated", (f) => f === page.mainFrame() && console.error("navigata:", f.url()))
  page.on("console", (m) => m.type() === "error" && console.error("console:", m.text().slice(0, 200)))
}
await page.waitForTimeout(IDLE_MS)
page.off("request", countIdle)
const perMinute = Math.round((idle * 60000) / IDLE_MS)
if (process.env.VERBOSE) console.error(idleUrls)

// 3. Ritorno su una pagina letta da meno di 30 s (navigazione interna, senza ricaricare)
await page.goto(`${WEB}/annunci`, { waitUntil: "networkidle" })
await page.locator('a[href="/"]').first().click()
await page.waitForLoadState("networkidle")
await page.waitForTimeout(1000)
let back = 0
const countBack = (req) => {
  if (!isApi(req.url()) || req.method() !== "GET") return
  back++
  if (process.env.VERBOSE) console.error("ritorno:", req.url().slice(API.length))
}
page.on("request", countBack)
await page.locator('a[href="/annunci"]').first().click()
await page.waitForTimeout(3000)
page.off("request", countBack)

// 4. Tempo di caricamento per pagina (mediana di PAGE_RUNS giri, da goto a rete ferma). Tappa 0 della pulizia.
const PAGE_RUNS = Number(process.env.PAGE_RUNS ?? 5)
const pageLoadMs = {}
for (const path of ["/", "/annunci", "/profilo", "/candidature", "/settings"]  // Impostazioni) {
  const times = []
  for (let i = 0; i < PAGE_RUNS; i++) {
    const t0 = Date.now()
    await page.goto(`${WEB}${path}`, { waitUntil: "networkidle" })
    times.push(Date.now() - t0)
  }
  times.sort((a, b) => a - b)
  pageLoadMs[path] = times[Math.floor(times.length / 2)]
}

console.log(JSON.stringify({ firstJs, profileRequestsPerMinute: perMinute, revisitRequests: back, pageLoadMs }))
await browser.close()
