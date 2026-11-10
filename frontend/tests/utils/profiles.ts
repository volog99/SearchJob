import { expect, type Page } from "@playwright/test"

/** Crea un profilo dalla finestra «Gestisci profili» (spec 2026-11-10 §2): il nuovo profilo diventa attivo. */
export async function createFromSwitcher(page: Page, name: string) {
  await page.getByLabel("Profilo attivo").selectOption("__manage__")
  const dialog = page.getByRole("dialog", { name: "Gestisci profili" })
  await dialog.getByLabel("Nome del nuovo profilo").fill(name)
  await dialog.getByRole("button", { name: "Crea profilo" }).click()
  await expect(dialog.getByText(name, { exact: true })).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
}
