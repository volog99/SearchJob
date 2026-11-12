import { test as setup } from "@playwright/test"
import { firstSuperuser, firstSuperuserPassword } from "./config.ts"

const authFile = "playwright/.auth/user.json"
const API = process.env.VITE_API_URL ?? "http://localhost:8000"
const VAULT_PASSWORD = process.env.E2E_VAULT_PASSWORD ?? "password-e2e-123"

setup("authenticate", async ({ page }) => {
  // utente unico (spec 2026-11-12): si entra senza password; con «più utenti» acceso si passa dal modulo
  await page.goto("/login")
  await page.waitForLoadState("networkidle")
  if (page.url().includes("/login")) {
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
  await page.goto("/")
  await page.waitForURL("/")
  await page.context().storageState({ path: authFile })
})
