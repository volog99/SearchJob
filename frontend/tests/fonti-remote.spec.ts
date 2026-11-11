// Fonti nuove (T8): Arbeitnow, Remotive e Remote OK compaiono nella scheda Fonti, spente di serie.
import { expect, test } from "@playwright/test"

test("le fonti da remoto ci sono e sono spente finché non le accendi", async ({
  page,
}) => {
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  for (const name of ["Arbeitnow", "Remotive", "Remote OK"]) {
    const toggle = page.getByRole("switch", {
      name: new RegExp(`Leggi ${name}`),
    })
    await expect(toggle).toBeVisible()
    await expect(toggle).not.toBeChecked()
  }
})
