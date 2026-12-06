// Fonti da remoto nella scheda Fonti: Arbeitnow, Remotive e Remote OK (T8) spente di serie; EURES e le fonti
// remote di T10-T11 accese di serie (richiesta dell'utente, 03/12/2026). Il backend delle prove non le legge
// davvero (SOURCES_ONLINE=false in scripts/e2e.sh).
import { expect, test } from "@playwright/test"

test("le fonti da remoto ci sono e sono spente finché non le accendi", async ({
  page,
}) => {
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  await page.getByRole("button", { name: "Mostra", exact: true }).click()
  for (const name of ["Arbeitnow", "Remotive", "Remote OK"]) {
    const toggle = page.getByRole("switch", {
      name: new RegExp(`Leggi ${name}`),
    })
    await expect(toggle).toBeVisible()
    await expect(toggle).not.toBeChecked()
  }
})

test("EURES e le fonti remote nuove sono accese di serie", async ({ page }) => {
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  await page.getByRole("button", { name: "Mostra", exact: true }).click()
  for (const name of [
    "EURES",
    "Jobicy",
    "Himalayas",
    "We Work Remotely",
    "Hacker News",
  ]) {
    const toggle = page.getByRole("switch", {
      name: new RegExp(`Leggi ${name}`),
    })
    await expect(toggle).toBeVisible()
    await expect(toggle).toBeChecked()
  }
})
