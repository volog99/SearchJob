import { test as setup } from "@playwright/test"
import { firstSuperuser, firstSuperuserPassword } from "./config.ts"

const authFile = "playwright/.auth/user.json"
const API = process.env.VITE_API_URL ?? "http://localhost:8000"
const VAULT_PASSWORD = process.env.E2E_VAULT_PASSWORD ?? "password-e2e-123"

setup("authenticate", async ({ page }) => {
  // utente unico (spec 2026-11-12): si entra senza password; con «più utenti» acceso si passa dal modulo
  await page.goto("/login")
  // il modulo compare solo se l'accesso automatico non riesce (più utenti acceso); altrimenti arriva il token.
  // Niente "networkidle": con una richiesta lenta o in attesa la rete non si ferma mai e il setup scadeva
  const state = await page.waitForFunction(() =>
    localStorage.getItem("access_token") !== null
      ? "token"
      : document.querySelector('[data-testid="email-input"]')
        ? "form"
        : null,
  )
  if ((await state.jsonValue()) === "form") {
    await page.getByTestId("email-input").fill(firstSuperuser)
    await page.getByTestId("password-input").fill(firstSuperuserPassword)
    await page.getByRole("button", { name: "Accedi", exact: true }).click()
  }
  await page.waitForFunction(
    () => localStorage.getItem("access_token") !== null,
  )
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  const headers = { Authorization: `Bearer ${token}` }
  // La cassaforte deve essere pronta e sbloccata perché le pagine siano utilizzabili
  const status = await (
    await page.request.get(`${API}/api/v1/vault/status`, { headers })
  ).json()
  const action = status.initialized ? "unlock" : "setup"
  if (!status.unlocked) {
    const res = await page.request.post(`${API}/api/v1/vault/${action}`, {
      headers,
      data: { password: VAULT_PASSWORD },
    })
    if (!res.ok())
      throw new Error(
        `Cassaforte: ${action} fallito (${res.status()}). Imposta E2E_VAULT_PASSWORD.`,
      )
  }
  // database nuovo di scripts/e2e.sh: giro iniziale già fatto, come per un utente che usa l'app (S3)
  const done = await page.request.put(`${API}/api/v1/settings/app`, {
    headers,
    data: { onboarding_done: true },
  })
  if (!done.ok())
    throw new Error(`Giro iniziale non chiuso (${done.status()}).`)
  // e almeno un profilo: le pagine che lo richiedono (appunti, annunci…) non dipendono dall'ordine dei test
  const profiles = await (
    await page.request.get(`${API}/api/v1/profiles/`, { headers })
  ).json()
  if (profiles.length === 0) {
    const made = await page.request.post(`${API}/api/v1/profiles/`, {
      headers,
      data: { name: "Profilo E2E", full_name: "Profilo E2E" },
    })
    if (!made.ok())
      throw new Error(`Profilo di base non creato (${made.status()}).`)
  }
  await page.goto("/")
  await page.waitForURL("/")
  await page.context().storageState({ path: authFile })
})
