// Registro delle attività completo (spec otto funzioni §2.5): annunci salvati su richiesta, link dalle Candidature.
import { expect, test } from "@playwright/test"

test("dalle Candidature al Registro, con gli annunci salvati su richiesta", async ({
  page,
}) => {
  const asked: string[] = []
  await page.route("**/api/v1/profiles/*/journal*", (r) => {
    asked.push(r.request().url())
    return r.continue()
  })
  await page.goto("/candidature")
  await page.getByRole("link", { name: "Registro delle attività" }).click()
  await expect(page).toHaveURL(/\/obblighi#registro/)
  const toggle = page.getByLabel("Mostra anche gli annunci salvati")
  await expect(toggle).not.toBeChecked() // spento: il PDF per il CPI resta essenziale
  await toggle.click()
  await expect
    .poll(() => asked.some((u) => u.includes("saved_jobs=true")))
    .toBe(true)
})
