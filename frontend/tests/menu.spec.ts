import { expect, test } from "@playwright/test"

// Menu a gruppi (spec Fase 10 §10.2): Risultati e Offerte sono schede di Candidature, Errori solo nell'icona.
test("menu a gruppi e schede di Candidature", async ({ page }) => {
  await page.goto("/")
  const menu = page.locator("[data-sidebar='sidebar']")
  for (const group of ["Oggi", "La mia ricerca", "Io", "Persone e scadenze"])
    await expect(menu.getByText(group, { exact: true })).toBeVisible()
  await expect(menu.getByRole("link", { name: "Obblighi" })).toBeVisible()
  await expect(menu.getByRole("link", { name: "Collegamenti" })).toBeVisible()
  for (const gone of ["Risultati", "Errori"])
    await expect(menu.getByRole("link", { name: gone })).toHaveCount(0)
  await menu.getByRole("link", { name: "Candidature" }).click()
  const tabs = page.getByRole("navigation", { name: "Sezione candidature" })
  await tabs.getByRole("link", { name: "Risultati" }).click()
  await expect(page).toHaveURL(/\/risultati$/)
  await expect(tabs.getByRole("link", { name: "Risultati" })).toHaveAttribute(
    "aria-current",
    "page",
  )
  await tabs.getByRole("link", { name: "Offerte" }).click()
  await expect(page.getByText("Nessuna offerta da confrontare")).toBeVisible()
})
