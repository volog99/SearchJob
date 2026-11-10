import { expect, type Page, test } from "@playwright/test"

import { createFromSwitcher } from "./utils/profiles"

// Supporto Formazione e Lavoro in Obblighi (lavori rimandati R4): non più nelle Preferenze.
async function newProfile(page: Page, name: string) {
  await page.goto("/profilo")
  const create = page.getByRole("button", { name: "Crea profilo" })
  await expect(create.or(page.getByLabel("Profilo attivo"))).toBeVisible()
  if (await create.isVisible()) {
    await page.getByLabel("Nome e cognome").fill(name)
    await create.click()
  } else {
    await createFromSwitcher(page, name)
  }
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible()
}

test("SFL in Obblighi con la prossima scadenza; le Preferenze rimandano lì", async ({
  page,
}) => {
  await newProfile(page, `Sfl ${Date.now()}`)
  await page.goto("/preferenze")
  await expect(
    page.getByText("Ricevo il Supporto Formazione e Lavoro"),
  ).toHaveCount(0)
  await page.getByRole("link", { name: "Obblighi" }).last().click()
  const sfl = page.getByTestId("sfl")
  await sfl.getByLabel(/Ricevo il Supporto Formazione e Lavoro/).check()
  await sfl.getByLabel("Data dell'ultima conferma su SIISL").fill("2026-11-01")
  await expect(page.getByTestId("sfl-scadenza")).toContainText("30/01/2027")
  await page.reload()
  await expect(page.getByTestId("sfl-scadenza")).toContainText("30/01/2027")
})

test("una preferenza cambiata resta dopo il ricaricamento senza premere nulla", async ({
  page,
}) => {
  await newProfile(page, `Auto ${Date.now()}`)
  await page.goto("/preferenze")
  await page.getByLabel("Consumo (litri ogni 100 km)").fill("7")
  await expect(page.getByTestId("stato-salvataggio")).toContainText(
    "Salvato alle",
  )
  await page.reload()
  await expect(page.getByLabel("Consumo (litri ogni 100 km)")).toHaveValue("7")
})
