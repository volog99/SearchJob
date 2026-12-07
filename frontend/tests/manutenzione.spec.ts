// Manutenzione del database (spec otto funzioni §2.6): riquadro in Impostazioni → Sistema, pulizia solo con
// conferma, avviso con il ripristino quando il controllo trova un problema.
import { expect, test } from "@playwright/test"

const PROBLEM = {
  database_bytes: 1_048_576,
  files_bytes: 0,
  backup_bytes: 0,
  last_at: "2026-12-01T03:00:00Z",
  ok: false,
  problem: "database disk image is malformed",
  error: null,
  freed_bytes: 0,
  backup: null,
  restore_pending: false,
}

test("il riquadro mostra lo spazio e il controllo aggiorna la data", async ({
  page,
}) => {
  test.slow() // ha un'attesa da 30 s nel test: il tetto di 30 s la taglierebbe (triplica il tetto, non allunga l'attesa)
  await page.goto("/settings/sistema")
  const last = page.getByTestId("ultima-manutenzione")
  await last.waitFor()
  await expect(page.getByTestId("spazio-usato")).toContainText("Database")
  await page.getByRole("button", { name: "Controlla e compatta ora" }).click()
  await expect(last).not.toHaveText("mai", { timeout: 30_000 })
  await expect(last).toContainText(/\d{2}\/\d{2}\/\d{4}/)
})

test("la pulizia mostra cosa cancella e senza conferma non cancella nulla", async ({
  page,
}) => {
  let applied = false
  await page.route("**/api/v1/maintenance/cleanup**", (route) => {
    if (route.request().method() === "POST") {
      applied = true
      return route.fulfill({ json: { months: 6, jobs: 0, files: 0, bytes: 0 } })
    }
    return route.fulfill({
      json: { months: 6, jobs: 12, files: 3, bytes: 5_242_880 },
    })
  })
  await page.goto("/settings/sistema")
  await page.getByRole("button", { name: "Pulisci dati vecchi…" }).waitFor()
  await page.getByRole("button", { name: "Pulisci dati vecchi…" }).click()
  const dialog = page.getByTestId("conferma")
  await expect(dialog).toContainText("12 annunci")
  await expect(dialog).toContainText("3 file")
  await expect(dialog).toContainText("5,0 MB")
  await expect(dialog).toContainText("Prima faccio un backup")
  await expect(dialog).toContainText("torna come nuovo")
  await dialog.getByRole("button", { name: "Annulla" }).click()
  await expect(dialog).toBeHidden()
  expect(applied).toBe(false)
})

test("con un problema nel database compare l'avviso con il ripristino", async ({
  page,
}) => {
  await page.route("**/api/v1/maintenance", (route) =>
    route.fulfill({ json: PROBLEM }),
  )
  await page.goto("/")
  const banner = page.locator('[data-slot="maintenance-banner"]')
  await banner.waitFor()
  await banner
    .getByRole("button", { name: "Ripristina l'ultimo backup buono" })
    .click()
  const dialog = page.getByTestId("conferma")
  await expect(dialog).toContainText("le modifiche fatte dopo si perdono")
  await dialog.getByRole("button", { name: "Annulla" }).click()
  await expect(banner).toBeVisible()
})
