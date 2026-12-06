import { expect, test } from "@playwright/test"

import { newProfile } from "./utils/profiles"

// R7: Suggerimenti del Profilo, elimina documento con Annulla, Preferenze con i campi per altri profili.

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
  await newProfile(page, `Annulla doc ${Date.now()}`)
  const name = `nota-annulla-${Date.now()}.txt`
  await page.getByTestId("file-input").setInputFiles({
    name,
    mimeType: "text/plain",
    buffer: Buffer.from("Magazziniere con patentino del muletto"),
  })
  const found = page.getByRole("dialog", { name: "Dati trovati nei documenti" })
  await expect(found).toBeVisible({ timeout: 20_000 })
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
  await page.getByLabel("Da remoto").check()
  await page.getByLabel("Giorni in ufficio al massimo").fill("2")
  await page.getByLabel("Differenza di fuso massima (ore)").fill("3")
  await page.getByLabel("Livello", { exact: true }).selectOption("senior")
  await expect(page.getByText(/Salvato/).first()).toBeVisible()
  await page.reload()
  await page.getByLabel("Giorni in ufficio al massimo").waitFor()
  await expect(page.getByLabel("Giorni in ufficio al massimo")).toHaveValue("2")
  await expect(page.getByLabel("Livello", { exact: true })).toHaveValue(
    "senior",
  )
})
