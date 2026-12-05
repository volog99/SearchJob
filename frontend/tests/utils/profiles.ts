import { expect, type Page } from "@playwright/test"

/** Crea un profilo dalla finestra «Gestisci profili» (spec 2026-11-10 §2): il nuovo profilo diventa attivo. */
export async function createFromSwitcher(page: Page, name: string) {
  await page.getByLabel("Profilo attivo").selectOption("__manage__")
  const dialog = page.getByRole("dialog", { name: "Gestisci profili" })
  await dialog.getByLabel("Nome del nuovo profilo").fill(name)
  // Invio dal campo: con molti profili di prova la finestra è lunga e il pulsante in fondo non è mai «stabile»
  await dialog.getByLabel("Nome del nuovo profilo").press("Enter")
  await expect(dialog.getByText(name, { exact: true })).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
}

/**
 * Nuovo profilo attivo da /profilo: dal modulo se non ce n'è nessuno, altrimenti dal selettore.
 * Deterministico: si aspetta che la pagina abbia caricato i profili (compare uno dei due), e i due stati si
 * escludono perché vengono dalla stessa richiesta (errore 199). Prima era copiata in 6 file.
 */
export async function newProfile(page: Page, name: string) {
  await page.goto("/profilo")
  const create = page.getByRole("button", { name: "Crea profilo" })
  await create.or(page.getByLabel("Profilo attivo")).waitFor()
  const first = await create.isVisible() // e2e-schemi: ok, dopo il waitFor qui sopra
  if (first) {
    await page.getByLabel("Nome e cognome").fill(name)
    await create.click()
  } else {
    await createFromSwitcher(page, name) // senza nome completo: «Usa "<nome>"» nei Dati personali
  }
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible()
}
