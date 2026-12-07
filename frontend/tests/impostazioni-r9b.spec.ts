// Impostazioni R9b: Valutazione con i quattro livelli, registro delle modifiche con Annulla, vecchi indirizzi, testo grande.
import { expect, type Page, test } from "@playwright/test"

const km = (page: Page) =>
  page.getByRole("radiogroup", { name: "Quanto conta: Troppo lontano" })

test("un livello cambia, un toast lo dice con Annulla e il registro lo ricorda", async ({
  page,
}) => {
  const bodies: unknown[] = []
  await page.route("**/api/v1/settings/app", (route) => {
    if (route.request().method() === "PUT")
      bodies.push(route.request().postDataJSON())
    return route.continue()
  })
  await page.goto("/settings/valutazione")
  await km(page).waitFor()
  await expect(km(page).getByRole("radio", { name: /^Molto/ })).toHaveAttribute(
    "aria-checked",
    "true",
  )
  await km(page).getByRole("radio", { name: /^Poco/ }).click()
  await expect
    .poll(() => bodies.at(-1))
    .toEqual({ criteria_levels: { "w.km": 1 } })
  await expect(
    page.getByText("Salvato: Troppo lontano Molto → Poco"),
  ).toBeVisible()
  await expect(page.getByTestId("ultima-modifica")).toContainText(
    "Troppo lontano Molto → Poco",
  )
  await page.goto("/settings/registro")
  const row = page.getByRole("row", { name: /Troppo lontano/ }).first()
  await row.waitFor()
  await expect(row).toContainText("Molto → Poco")
  await row.getByRole("button", { name: "Annulla" }).click()
  await expect(
    page.getByRole("row", { name: /Troppo lontano/ }).first(),
  ).toContainText("Annullata")
  await page.goto("/settings/valutazione")
  await km(page).waitFor()
  await expect(km(page).getByRole("radio", { name: /^Molto/ })).toHaveAttribute(
    "aria-checked",
    "true",
  )
})

test("il tetto al punteggio mostra «max» e «—»", async ({ page }) => {
  await page.goto("/settings/valutazione")
  const tetto = page.getByRole("radiogroup", {
    name: "Quanto conta: Requisito obbligatorio mancante",
  })
  await tetto.waitFor()
  await expect(tetto).toContainText("max 70")
  await expect(tetto).toContainText("—")
})

test("filtro per sezione e stato vuoto con «Mostra tutte le sezioni»", async ({
  page,
}) => {
  await page.goto("/settings/registro")
  const filter = page.getByLabel("Sezione")
  await filter.waitFor()
  await filter.click() // componente Select del progetto, non un <select> nativo
  await page.getByRole("option", { name: "Notifiche" }).click()
  await expect(
    page.getByText("Nessuna modifica in questa sezione negli ultimi 30 giorni"),
  ).toBeVisible()
  await page.getByRole("button", { name: "Mostra tutte le sezioni" }).click()
  await expect(filter).toContainText("Tutte le sezioni")
})

test("importare un file mostra prima cosa cambia e non scrive finché non si applica", async ({
  page,
}) => {
  let applied = 0
  await page.route("**/api/v1/settings/import", (route) => {
    const body = route.request().postDataJSON() as { apply: boolean }
    if (body.apply) applied++
    return route.continue()
  })
  await page.goto("/settings/registro")
  const input = page.locator("input[type=file]")
  await input.waitFor({ state: "attached" })
  await input.setInputFiles({
    name: "impostazioni.json",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify({ search_every_hours: 12, inventato: 1 }),
    ),
  })
  const preview = page.getByTestId("anteprima-importazione")
  await preview.waitFor()
  await expect(preview).toContainText("Ricerca ogni (ore)")
  await expect(preview).toContainText("→ 12")
  expect(applied).toBe(0)
  await preview.getByRole("button", { name: "Lascia stare" }).click()
  await expect(preview).toHaveCount(0)
})

test("un file che non è delle impostazioni dà un errore in italiano", async ({
  page,
}) => {
  await page.goto("/settings/registro")
  const input = page.locator("input[type=file]")
  await input.waitFor({ state: "attached" })
  await input.setInputFiles({
    name: "x.json",
    mimeType: "application/json",
    buffer: Buffer.from("non è json"),
  })
  await expect(
    page.getByText("Il file non è un'esportazione delle impostazioni"),
  ).toBeVisible()
})

test("i vecchi indirizzi portano alla sezione giusta, senza pagina vuota", async ({
  page,
}) => {
  await page.goto("/settings/connettori")
  await page.waitForURL(/\/collegamenti/)
  await page.goto("/settings/chiavi")
  await page.waitForURL(/\/settings\/ai$/)
  await page.goto("/settings/inesistente")
  await page.getByText("Pagina non trovata").waitFor()
})

test("testo grande: si applica subito e resta dopo il ricarico", async ({
  page,
}) => {
  await page.goto("/settings/generale")
  const group = page.getByRole("radiogroup", { name: "Dimensione del testo" })
  await group.waitFor()
  await group.getByRole("radio", { name: "Grande", exact: true }).click()
  await expect(page.locator("html")).toHaveAttribute("data-testo", "grande")
  await page.reload()
  await page.getByRole("radiogroup", { name: "Dimensione del testo" }).waitFor()
  await expect(page.locator("html")).toHaveAttribute("data-testo", "grande")
  await page
    .getByRole("radiogroup", { name: "Dimensione del testo" })
    .getByRole("radio", { name: "Normale" })
    .click()
  await expect(page.locator("html")).not.toHaveAttribute("data-testo", /.+/)
})

test("cornice: menu a colonna, Generale con profilo e chiusura, Sicurezza con documenti d'identità", async ({
  page,
}) => {
  await page.goto("/settings/generale")
  const menu = page.getByRole("navigation", {
    name: "Sezioni delle impostazioni",
  })
  await menu.waitFor()
  await expect(menu.getByRole("link")).toHaveCount(10)
  await expect(
    page.getByRole("heading", { name: "Impostazioni", level: 1 }),
  ).toHaveCount(0)
  await page.getByLabel("Chiedi prima di chiudere").check()
  await page.reload()
  await page.getByLabel("Chiedi prima di chiudere").waitFor()
  await expect(page.getByLabel("Chiedi prima di chiudere")).toBeChecked()
  await page.getByLabel("Chiedi prima di chiudere").click()
  await expect(page.getByLabel("Chiedi prima di chiudere")).not.toBeChecked()
  await expect(page.locator("#profilo-in-uso")).toBeVisible()
  await page.goto("/settings/sicurezza")
  await page.getByText("Un documento d'identità va a un'AI nel cloud").waitFor()
  await expect(
    page.getByText("Un documento d'identità va a un'AI nel cloud"),
  ).toBeVisible()
})
