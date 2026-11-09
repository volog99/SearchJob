import { expect, test } from "@playwright/test"

const uniquePhone = () =>
  `333 ${String(Date.now() % 10_000_000).padStart(7, "0")}`

test("contatti: voce nel menu, contatto con il solo telefono, filtri", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("link", { name: "Contatti" }).click()
  await expect(page.getByRole("heading", { name: "Contatti" })).toBeVisible()
  const phone = uniquePhone()
  const e164 = `+39${phone.replace(/\s/g, "")}`
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await page.getByLabel("Telefono").fill(phone)
  await page.getByRole("button", { name: "Salva" }).click()
  const row = page.getByRole("row", { name: new RegExp(`\\${e164}`) })
  await expect(row).toBeVisible()
  await page.getByRole("button", { name: "Non contattare" }).click()
  await expect(row).toHaveCount(0)
  await page.getByRole("button", { name: "Tutti" }).click()
  await page.getByPlaceholder("Cerca nome, azienda, email…").fill(e164)
  await expect(page.getByRole("row")).toHaveCount(2) // intestazione + contatto
})
