import { expect, test } from "@playwright/test"

// Obblighi NASpI (spec Obblighi §7): attivazione → calendario → «fatto» → registro esportato. Poi si ripulisce.
test.describe.configure({ mode: "serial" })

test("attivazione NASpI → calendario → fatto → registro CSV", async ({
  page,
}) => {
  await page.goto("/obblighi")
  // un giro interrotto può aver lasciato la NASpI attiva: si riparte da pulito (il salvataggio è automatico)
  await page.getByLabel("NASpI").waitFor() // isChecked non aspetta il caricamento (errore 324)
  if (await page.getByLabel("NASpI").isChecked()) {
    await page.getByLabel("NASpI").click()
    await expect(page.getByLabel("NASpI")).not.toBeChecked()
    await expect(
      page.getByTestId("sostegni").getByText(/Salvato/),
    ).toBeVisible()
  }
  await page.getByLabel("NASpI").check()
  await page.locator("#naspi-domanda").fill("2026-11-01")
  // si salva da solo (G30): niente pulsante, l'indicatore dice «Salvato»
  await expect(
    page.getByRole("button", { name: "Salva sostegni" }),
  ).toHaveCount(0)
  await expect(page.getByTestId("sostegni").getByText(/Salvato/)).toBeVisible()
  const row = page
    .getByRole("row")
    .filter({ hasText: "Patto di servizio" })
    .first()
  await expect(row).toContainText("16/11/2026")
  await row.getByRole("button", { name: "Segna fatto" }).click()
  await expect(row.getByText("fatto", { exact: true })).toBeVisible()
  await expect(page.getByRole("link", { name: "Obblighi" })).toBeVisible() // voce del menu
  const download = page.waitForEvent("download")
  await page.getByRole("button", { name: "Scarica CSV" }).click()
  expect((await download).suggestedFilename()).toBe("registro-attivita.csv")
  // pulizia (errore n. 46): nessun sostegno resta nel profilo di prova
  await row.getByRole("button", { name: "Annulla" }).click()
  await page.getByLabel("NASpI").click()
  await expect(page.getByLabel("NASpI")).not.toBeChecked()
  await expect(page.getByText("Nessuna scadenza")).toBeVisible()
})
