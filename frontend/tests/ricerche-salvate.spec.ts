// Ricerche salvate negli Annunci (ridisegno R5): filtri nell'URL e nei chip, «Nuova ricerca» a gruppi, salva,
// duplica, ripeti/apri e elimina da «Le mie ricerche». Non avvia ricerche vere: nessuna fonte esterna.
import { expect, test } from "@playwright/test"

test("filtri nell'URL e nei chip, con «Togli tutti»", async ({ page }) => {
  const word = `magazziniere${Date.now()}` // unico: non dipende da dati rimasti nel database di prova
  await page.goto("/annunci")
  await page.getByLabel("Cerca negli annunci").fill(word)
  await expect(page).toHaveURL(new RegExp(`q=${word}`))
  await page.reload() // i filtri restano
  await page.getByLabel("Cerca negli annunci").waitFor()
  await expect(page.getByLabel("Cerca negli annunci")).toHaveValue(word)

  await page.goto("/annunci?contratto=indeterminato")
  const chips = page.getByTestId("filtri-attivi")
  await chips.waitFor()
  await expect(chips).toContainText(/indeterminato/i)
  await chips.getByRole("button", { name: "Togli tutti" }).click()
  await expect(page.getByTestId("filtri-attivi")).toHaveCount(0)
})

test("Nuova ricerca: si salva con un nome, si duplica e si elimina", async ({
  page,
}) => {
  const name = `Prova ${Date.now()}`
  await page.goto("/annunci")
  await page.getByRole("button", { name: "Nuova ricerca" }).first().click()
  const dialog = page.getByRole("dialog", { name: "Nuova ricerca" })
  await expect(dialog.getByText("Ogni campo è facoltativo")).toBeVisible()
  await dialog.getByLabel("Comune di partenza").fill("Imola")
  await dialog.getByLabel("Nome").fill(name)
  await dialog.getByRole("radio", { name: "Ogni giorno" }).click()
  await dialog.getByRole("button", { name: "Salva ricerca" }).click()
  await expect(dialog).toBeHidden()

  await page.getByRole("button", { name: /Le mie ricerche/ }).click()
  const list = page.getByRole("list", { name: "Ricerche salvate" })
  const row = list.getByTestId("ricerca-salvata").filter({ hasText: name })
  await expect(row).toHaveCount(1)
  await expect(row).toContainText("Ogni giorno")

  await row.getByRole("button", { name: "Duplica" }).click()
  const copy = list
    .getByTestId("ricerca-salvata")
    .filter({ hasText: `${name} (copia)` })
  await expect(copy).toHaveCount(1)
  await expect(copy).toContainText("Solo a mano") // la copia non si ripete da sola

  await copy.getByRole("button", { name: "Elimina" }).click()
  await expect(copy).toHaveCount(0)
  await row.getByRole("button", { name: "Elimina" }).click()
  await expect(
    list.getByTestId("ricerca-salvata").filter({ hasText: name }),
  ).toHaveCount(0) // il test non lascia dati
})
