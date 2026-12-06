import { expect, test } from "@playwright/test"

// Menu a gruppi (spec Fase 10 §10.2): Risultati e Offerte sono schede di Candidature, Errori solo nell'icona.
test("menu a gruppi e schede di Candidature", async ({ page }) => {
  await page.goto("/")
  const menu = page.locator("[data-sidebar='sidebar']")
  // R2: tre gruppi come nel prototipo; «Statistiche» sta in Lavoro, «Obblighi» in Io
  for (const group of ["Lavoro", "Io", "Sistema"])
    await menu.getByText(group, { exact: true }).waitFor()
  for (const gone of ["Oggi", "La mia ricerca", "Persone e scadenze"])
    await expect(menu.getByText(gone, { exact: true })).toHaveCount(0)
  await expect(menu.getByRole("link", { name: "Statistiche" })).toBeVisible()
  await expect(
    menu.getByRole("link", { name: "CV", exact: true }),
  ).toBeVisible()
  await expect(menu.getByRole("link", { name: "Obblighi" })).toBeVisible()
  await expect(menu.getByRole("link", { name: "Collegamenti" })).toBeVisible()
  for (const gone of ["Risultati", "Errori"])
    await expect(menu.getByRole("link", { name: gone })).toHaveCount(0)
  await menu.getByRole("link", { name: "Candidature" }).click()
  // grafica M5: Risultati e Offerte sono linguette della pagina Candidature
  const tabs = page.getByRole("tablist", { name: "Vista delle candidature" })
  await expect(tabs.getByRole("tab")).toHaveText(["Elenco", "Bacheca"])
  // R8b: Risultati e Offerte non sono più linguette; i risultati sono la pagina «Statistiche»
  await menu.getByRole("link", { name: "Statistiche" }).click()
  await expect(page).toHaveURL(/\/statistiche$/)
  await expect(
    page.getByRole("heading", { name: "Statistiche", level: 1 }),
  ).toBeVisible()
  await page.goto("/risultati")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(page).toHaveURL(/\/statistiche$/)
  await menu.getByRole("link", { name: "Candidature" }).click()
  // /offerte senza una scelta rinvia all'elenco delle Candidature
  await page.goto("/offerte")
  await page.waitForURL(/\/candidature$/)
})

// Grafica M4 §5: la barra laterale cambia modo con la larghezza.
test("voce attiva evidenziata e barra intera sul desktop", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.goto("/annunci")
  const sidebar = page.locator("[data-slot='sidebar']")
  await sidebar.waitFor()
  await expect(sidebar).toHaveAttribute("data-state", "expanded")
  await expect(
    sidebar.getByRole("link", { name: "Annunci", exact: true }),
  ).toHaveAttribute("data-active", "true")
  await expect(
    sidebar.getByRole("link", { name: "Pannello", exact: true }),
  ).not.toHaveAttribute("data-active", "true")
})

test("sul tablet solo icone con il nome al passaggio del mouse", async ({
  page,
}) => {
  await page.setViewportSize({ width: 900, height: 768 })
  await page.goto("/")
  const sidebar = page.locator("[data-slot='sidebar']")
  await sidebar.waitFor()
  await expect(sidebar).toHaveAttribute("data-collapsible", "icon")
  await expect(page.locator("[data-sidebar='trigger']")).toHaveCount(0)
  await sidebar.getByRole("link", { name: "Annunci", exact: true }).hover()
  await expect(page.getByRole("tooltip", { name: "Annunci" })).toBeVisible()
})

test("sul telefono un cassetto che si chiude con Esc", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/")
  const trigger = page.locator("[data-sidebar='trigger']")
  await trigger.waitFor() // «nessuna barra laterale» vale solo a pagina caricata (errore 320)
  await expect(page.locator("[data-slot='sidebar']")).toHaveCount(0)
  await trigger.click()
  const drawer = page.locator("[data-mobile='true']")
  await expect(drawer).toBeVisible()
  await expect(drawer.getByRole("link", { name: "Annunci" })).toBeVisible()
  await expect(drawer.getByRole("button", { name: "Chiudi" })).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(drawer).toBeHidden()
  await expect(page.locator("[data-sidebar='trigger']")).toBeFocused()
})
