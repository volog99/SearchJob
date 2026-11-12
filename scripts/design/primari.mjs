// Pulsanti primari visibili per pagina (G19: uno solo per vista). Uso: SCRIPT=primari.mjs PAGES=/a,/b scripts/misure.sh
import { createRequire } from "node:module"

const require = createRequire(`${process.cwd()}/`)
const { chromium } = require("@playwright/test")
const WEB = process.env.WEB ?? "http://localhost:5173"
const API = process.env.API ?? "http://localhost:8000"
const body = new URLSearchParams({ username: process.env.FIRST_SUPERUSER, password: process.env.FIRST_SUPERUSER_PASSWORD })
const t = (await (await fetch(`${API}/api/v1/login/access-token`, { method: "POST", body })).json()).access_token
const headers = { Authorization: `Bearer ${t}`, "Content-Type": "application/json" }
const st = await (await fetch(`${API}/api/v1/vault/status`, { headers })).json()
if (!st.unlocked)
  await fetch(`${API}/api/v1/vault/${st.initialized ? "unlock" : "setup"}`, { method: "POST", headers,
    body: JSON.stringify({ password: process.env.E2E_VAULT_PASSWORD ?? "password-e2e-123" }) })
const browser = await chromium.launch(process.env.PW_CHROMIUM ? { executablePath: process.env.PW_CHROMIUM } : {})
const ctx = await browser.newContext({ viewport: { width: 1366, height: 900 } })
await ctx.addInitScript((v) => localStorage.setItem("access_token", v), t)
const page = await ctx.newPage()
for (const path of (process.env.PAGES ?? "/").split(",")) {
  await page.goto(`${WEB}${path}`, { waitUntil: "networkidle" })
  await page.waitForTimeout(400)
  const names = await page.evaluate(() =>
    [...document.querySelectorAll("main button[data-variant=default], main a[data-variant=default]")]
      .filter((b) => b.getBoundingClientRect().width > 0)
      .map((b) => b.textContent?.trim().slice(0, 30)),
  )
  console.log(path, names.length, JSON.stringify(names))
}
await browser.close()
