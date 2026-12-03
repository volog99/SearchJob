import { expect, test } from "@playwright/test"

// Aggiornamento con un clic (spec otto funzioni §2.7): risposta finta del backend, nessun git e nessuna uscita vera.
const STATUS = {
  enabled: true,
  available: true,
  can_update: true,
  behind: 2,
  commits: ["Nuova fonte di annunci", "Correzione del CV"],
  problem: null,
  checked_at: "2026-12-03T09:00:00Z",
  failed_at: null,
  updating: false,
}

test("versione nuova: avviso, novità in Sistema e «Aggiorna» con conferma", async ({
  page,
}) => {
  let applied = 0
  await page.route("**/api/v1/updates/", (route) =>
    route.fulfill({ json: STATUS }),
  )
  await page.route("**/api/v1/updates/apply", (route) => {
    applied += 1
    return route.fulfill({ json: { ...STATUS, updating: true } })
  })
  await page.goto("/")
  const banner = page.locator("[data-slot=update-banner]")
  await banner.waitFor()
  await expect(banner).toContainText("C'è una versione nuova di SearchJob")
  await banner.getByRole("link", { name: "Vedi le novità e aggiorna" }).click()
  await page.waitForURL("**/settings/sistema")
  const card = page.getByTestId("aggiornamenti")
  await expect(card.getByTestId("novita-aggiornamento")).toContainText(
    "Nuova fonte di annunci",
  )
  await card.getByRole("button", { name: "Aggiorna", exact: true }).click()
  const dialog = page.getByRole("alertdialog")
  await expect(dialog).toContainText("Aggiornare SearchJob adesso?")
  await dialog.getByRole("button", { name: "Aggiorna", exact: true }).click()
  await expect(card).toContainText("SearchJob si sta aggiornando")
  expect(applied).toBe(1)
  await expect(banner).toHaveCount(0) // durante l'aggiornamento l'avviso sparisce
})

test("aggiornamento non riuscito: avviso che si chiude", async ({ page }) => {
  let failed: string | null = "2026-12-03T10:00:00"
  await page.route("**/api/v1/updates/", (route) =>
    route.fulfill({
      json: { ...STATUS, available: false, failed_at: failed },
    }),
  )
  await page.route("**/api/v1/updates/failure", (route) => {
    failed = null
    return route.fulfill({
      json: { ...STATUS, available: false, failed_at: null },
    })
  })
  await page.goto("/")
  const banner = page.locator("[data-slot=update-banner]")
  await banner.waitFor()
  await expect(banner).toContainText("Aggiornamento non riuscito")
  await banner.getByRole("button", { name: "Chiudi" }).click()
  await expect(banner).toHaveCount(0)
})
