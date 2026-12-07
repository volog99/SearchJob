import { expect, type Page, test } from "@playwright/test"

import { newProfile } from "./utils/profiles"

// R7: Suggerimenti del Profilo, elimina documento con Annulla, Preferenze con i campi per altri profili.

// l'indicatore del modulo, non «Salvato alle …» della barra di stato: quella resta dal salvataggio
// precedente, e il reload perde la modifica ancora in attesa
const saved = (page: Page) =>
  expect(page.getByTestId("stato-salvataggio")).toHaveAttribute(
    "data-state",
    "saved",
  )

test("profilo vuoto: Suggerimenti non rompe la pagina e «Non mi interessa» ha Annulla", async ({
  page,
}) => {
  await newProfile(page, `Suggerimenti ${Date.now()}`)
  const box = page.getByTestId("suggerimenti")
  await expect(box).toBeVisible()
  // profilo vuoto: l'unico suggerimento è che il CV è vuoto (controllo senza AI)
  const first = box.getByTestId("suggerimento").first()
  await expect(first).toContainText("vuoto")
  await first.getByRole("button", { name: "Non mi interessa" }).click()
  await expect(box.getByTestId("suggerimento")).toHaveCount(0)
  await page
    .getByRole("region", { name: /Notifications/ })
    .getByRole("button", { name: "Annulla" })
    .click()
  await expect(box.getByTestId("suggerimento")).toHaveCount(1)
})

test("elimina documento: sparisce subito e «Annulla» lo riporta", async ({
  page,
}) => {
  test.slow() // ha attese da 20 s nel test: il tetto di 30 s le taglierebbe (triplica il tetto, non allunga le attese)
  await newProfile(page, `Annulla doc ${Date.now()}`)
  const name = `nota-annulla-${Date.now()}.txt`
  await page.getByTestId("file-input").setInputFiles({
    name,
    mimeType: "text/plain",
    buffer: Buffer.from("Magazziniere con patentino del muletto"),
  })
  const found = page.getByRole("dialog", { name: "Dati trovati nei documenti" })
  await expect(found).toBeVisible({ timeout: 20_000 })
  await expect(found).toContainText(/e archiviat/, { timeout: 20_000 }) // la finestra si apre già durante la lettura
  await found.getByRole("button", { name: "Ho capito" }).click()
  const view = page.getByRole("button", { name: `Visualizza ${name}` })
  await view.click()
  await page
    .getByTestId("anteprima-documento")
    .getByRole("button", { name: "Elimina" })
    .click()
  await page
    .getByTestId("elimina-documento")
    .getByRole("button", { name: "Elimina" })
    .click()
  await expect(view).toHaveCount(0)
  await page
    .getByRole("region", { name: /Notifications/ })
    .getByRole("button", { name: "Annulla" })
    .click()
  await expect(view).toBeVisible()
})

test("Preferenze: ufficio, fuso, paesi e livello si salvano e si rileggono", async ({
  page,
}) => {
  await newProfile(page, `Prefs estero ${Date.now()}`)
  await page.goto("/preferenze")
  await page.getByLabel("Ibrido").check()
  await saved(page) // un salvataggio a metà compilazione: ciò che segue deve salvarsi lo stesso
  await page.getByLabel("Da remoto").check()
  await page.getByLabel("Giorni in ufficio al massimo").fill("2")
  await page.getByLabel("Differenza di fuso massima (ore)").fill("3")
  await page.getByLabel("Livello", { exact: true }).selectOption("senior")
  await saved(page)
  await page.reload()
  await page.getByLabel("Giorni in ufficio al massimo").waitFor()
  await expect(page.getByLabel("Giorni in ufficio al massimo")).toHaveValue("2")
  await expect(page.getByLabel("Da remoto")).toBeChecked()
  await expect(page.getByLabel("Differenza di fuso massima (ore)")).toHaveValue(
    "3",
  )
  await expect(page.getByLabel("Livello", { exact: true })).toHaveValue(
    "senior",
  )
})

test("Profilo a 1366×768: testata, scheda e Suggerimenti si vedono senza scorrere", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await newProfile(page, `Primo schermo ${Date.now()}`)
  const page_ = page.getByTestId("pagina-profilo")
  await expect(
    page_.getByRole("heading", { name: "Profilo", level: 1 }),
  ).toBeVisible()
  await expect(page_.getByRole("link", { name: "Apri il CV" })).toBeVisible()
  await expect(
    page_.getByRole("button", { name: "Carica documento" }),
  ).toBeVisible()
  await expect(page.getByText("Il tuo profilo").first()).toBeInViewport()
  await expect(page.getByTestId("suggerimento").first()).toBeInViewport()
})

test("Suggerimenti: dopo «Non mi interessa» il focus passa a una voce o al riquadro", async ({
  page,
}) => {
  await newProfile(page, `Focus sugg ${Date.now()}`)
  const box = page.getByTestId("suggerimenti")
  await box
    .getByTestId("suggerimento")
    .first()
    .getByRole("button", { name: "Non mi interessa" })
    .click()
  await expect(box.getByTestId("suggerimento")).toHaveCount(0)
  await expect(box).toBeFocused()
})

test("Preferenze: la valuta è un menu e il cambio compare solo fuori dall'euro", async ({
  page,
}) => {
  await newProfile(page, `Valuta ${Date.now()}`)
  await page.goto("/preferenze")
  const currency = page.getByLabel("Valuta degli stipendi")
  await currency.waitFor()
  await expect(currency).toHaveValue("EUR")
  await expect(page.getByLabel(/^Cambio/)).toHaveCount(0)
  await currency.selectOption("CHF")
  await page.getByLabel(/^Cambio/).fill("1,05")
  await saved(page)
  await page.reload()
  await currency.waitFor()
  await expect(page.getByLabel("Valuta degli stipendi")).toHaveValue("CHF")
  await expect(page.getByLabel(/^Cambio/)).toHaveValue("1,05")
})
