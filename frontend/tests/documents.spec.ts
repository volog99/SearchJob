import { expect, type Page, test } from "@playwright/test"

// Documenti (spec Fase 9 §1): invio con avanzamento, anteprima nella pagina ed eliminazione con scelta sui dati.
async function newProfile(page: Page, name: string) {
  await page.goto("/profilo")
  const create = page.getByRole("button", { name: "Crea profilo" })
  await expect(create.or(page.getByLabel("Profilo attivo"))).toBeVisible()
  if (await create.isVisible()) {
    await page.getByLabel("Nome e cognome").fill(name)
    await create.click()
  } else {
    page.once("dialog", (d) => d.accept(name))
    await page.getByLabel("Profilo attivo").selectOption("__new__")
  }
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible()
}

test("carica, vede ed elimina un documento", async ({ page }) => {
  await newProfile(page, `Documenti ${Date.now()}`)
  const name = `nota-${Date.now()}.txt`
  await page.getByTestId("file-input").setInputFiles({
    name,
    mimeType: "text/plain",
    buffer: Buffer.from("Magazziniere con patentino del muletto"),
  })
  await page.getByRole("button", { name: `Visualizza ${name}` }).click()
  const panel = page.getByTestId("anteprima-documento")
  await expect(panel).toContainText("Magazziniere con patentino del muletto")
  await expect(panel).toContainText("Nessun dato del profilo")
  await panel.getByRole("button", { name: "Elimina" }).click()
  const dialog = page.getByTestId("elimina-documento")
  await expect(dialog).toContainText(`Eliminare «${name}»?`)
  await dialog.getByRole("button", { name: "Elimina" }).click()
  await expect(
    page.getByRole("button", { name: `Visualizza ${name}` }),
  ).toHaveCount(0)
  await expect(panel).toHaveCount(0)
})
