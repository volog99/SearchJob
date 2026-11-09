import { expect, test } from "@playwright/test"

test("aggiunge un provider locale e mostra Verificato", async ({ page }) => {
  await page.route("**/api/v1/ai/connections/*/verify", (route) =>
    route.fulfill({ json: { ok: true, models: ["qwen3:14b"], error: null } }),
  )
  await page.goto("/settings")
  await expect(
    page.getByRole("heading", { name: "Impostazioni" }),
  ).toBeVisible()
  const label = `PC di casa ${Date.now()}`
  await page.getByLabel("Provider", { exact: true }).click()
  await page.getByRole("option", { name: /Ollama/ }).click()
  await page.getByLabel("Nome (facoltativo)").fill(label)
  await page.getByRole("button", { name: "Collega" }).click()
  const card = page.locator("div.rounded-lg", { hasText: label }).first()
  await expect(card).toBeVisible()
  await card.getByRole("button", { name: "Verifica" }).click()
  await expect(card.getByText("Verificato · 1 modelli")).toBeVisible()
  // il test non lascia dati: il collegamento creato si elimina (errore n. 46)
  await page.getByRole("button", { name: `Elimina ${label}` }).click()
  await expect(page.getByText(label)).toHaveCount(0)
})

test("cambia il livello dei ruoli AI", async ({ page }) => {
  await page.goto("/settings")
  await page.getByRole("tab", { name: "Ruoli AI" }).click()
  await page.getByLabel("Massima qualità").check()
  await expect(page.getByLabel("Massima qualità")).toBeChecked()
})
