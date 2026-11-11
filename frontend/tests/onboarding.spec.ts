import { expect, test } from "@playwright/test"

test("completa wizard saltando provider e cv arriva al profilo", async ({
  page,
}) => {
  let initialized = false
  await page.route("**/api/v1/vault/status", (route) =>
    route.fulfill({ json: { initialized, unlocked: initialized } }),
  )
  await page.route("**/api/v1/vault/setup", (route) => {
    initialized = true
    return route.fulfill({ json: { initialized: true, unlocked: true } })
  })
  await page.goto("/")
  await expect(page.getByText("Iniziamo con SearchJob")).toBeVisible()
  await page
    .getByLabel("Master password (almeno 8 caratteri)")
    .fill("password-sicura-1")
  await page.getByLabel("Ripeti la master password").fill("password-sicura-1")
  await page.getByRole("button", { name: "Continua" }).click()
  await expect(page.getByText("Passo 2 di 5: Collega l'AI")).toBeVisible()
  await page.getByRole("button", { name: "Salta" }).click()
  const name = `Wizard ${Date.now()}`
  await page.getByLabel("Nome e cognome").fill(name)
  await page.getByRole("button", { name: "Crea profilo" }).click()
  await expect(page.getByText("Passo 4 di 5: Cosa cerchi e dove")).toBeVisible()
  await page.getByLabel("Mansioni (separate da virgola)").fill("Magazziniere")
  // la zona è un comune scelto con la ricerca delle Preferenze; Invio sceglie la voce evidenziata
  const zone = page.getByRole("combobox", { name: "Zona (comune)" })
  await zone.click()
  await page.getByLabel("Cerca", { exact: true }).fill("Bergamo")
  // Invio vale solo sulla voce evidenziata, cioè quando i risultati sono della ricerca appena scritta
  await expect(
    page.getByRole("option", { name: /Bergamo/ }).first(),
  ).toHaveAttribute("aria-selected", "true")
  await page.keyboard.press("Enter")
  await expect(zone).toContainText("Bergamo")
  await page.getByRole("button", { name: "Continua" }).click()
  await expect(page.getByText("Passo 5 di 5: Il tuo CV")).toBeVisible()
  await page.getByRole("button", { name: "Salta" }).click()
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible()
})

test("cassaforte chiusa: schermo di blocco e «Apri»", async ({ page }) => {
  let unlocked = false
  await page.route("**/api/v1/vault/status", (route) =>
    route.fulfill({ json: { initialized: true, unlocked } }),
  )
  await page.route("**/api/v1/vault/unlock", (route) => {
    unlocked = true
    return route.fulfill({ json: { initialized: true, unlocked: true } })
  })
  await page.goto("/")
  await expect(page.getByText("Cassaforte chiusa")).toBeVisible()
  await page.getByLabel("Master password").fill("password-sicura-1")
  await page.getByRole("button", { name: "Apri", exact: true }).click()
  await expect(
    page
      .getByTestId("dashboard")
      .or(page.getByTestId("dashboard-senza-profilo")),
  ).toBeVisible()
})
