import { expect, test } from "@playwright/test"

// Menu a gruppi (spec Fase 10 §10.2): Risultati e Offerte sono schede di Candidature, Errori solo nell'icona.
test("menu a gruppi e schede di Candidature", async ({ page }) => {
  await page.goto("/")
  const menu = page.locator("[data-sidebar='sidebar']")
  for (const group of [
    "Oggi",
    "La mia ricerca",
    "Io",
    "Persone e scadenze",
    "Sistema",
  ])
    await menu.getByText(group, { exact: true }).waitFor()
  await expect(menu.getByRole("link", { name: "Obblighi" })).toBeVisible()
  await expect(menu.getByRole("link", { name: "Collegamenti" })).toBeVisible()
  for (const gone of ["Risultati", "Errori"])
    await expect(menu.getByRole("link", { name: gone })).toHaveCount(0)
  await menu.getByRole("link", { name: "Candidature" }).click()
  // grafica M5: Risultati e Offerte sono linguette della pagina Candidature
  const tabs = page.getByRole("tablist", { name: "Vista delle candidature" })
  await tabs.getByRole("tab", { name: "Risultati" }).click()
  await expect(page).toHaveURL(/\/risultati$/)
  await expect(tabs.getByRole("tab", { name: "Risultati" })).toHaveAttribute(
    "aria-selected",
    "true",
  )
  await tabs.getByRole("tab", { name: "Offerte" }).click()
  await expect(page.getByText("Nessuna offerta da confrontare")).toBeVisible()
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
