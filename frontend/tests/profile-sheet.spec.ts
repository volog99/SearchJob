import { expect, type Page, test } from "@playwright/test"

// Profilo completo e dati entrati da soli (spec Fase 9 §2-§3).
async function newProfile(page: Page, name: string) {
  await page.goto("/profilo")
  const create = page.getByRole("button", { name: "Crea profilo" })
  await expect(create.or(page.getByLabel("Profilo attivo"))).toBeVisible()
  if (await create.isVisible()) {
    await page.getByLabel("Nome e cognome").fill(name)
    await create.click()
  } else {
    page.once("dialog", (d) => d.accept(name))
    await page.getByLabel("Profilo attivo").selectOption("__new__")
  }
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible()
}

test("scheda completa anche vuota e «Annulla» su un dato entrato da solo", async ({
  page,
}) => {
  let undone = false
  await page.route(
    "**/api/v1/profiles/*/proposals?status=automatica",
    (route) =>
      route.fulfill({
        json: undone
          ? []
          : [
              {
                id: "a1",
                profile_id: "p",
                patch: {
                  op: "add",
                  path: "skills",
                  value: { name: "Muletto" },
                },
                status: "automatica",
              },
            ],
      }),
  )
  await page.route("**/api/v1/proposals/a1/undo", (route) => {
    undone = true
    return route.fulfill({ json: { id: "p", name: "x", sheet: {} } })
  })
  await newProfile(page, `Scheda ${Date.now()}`)
  const sheet = page.getByTestId("scheda-completa")
  for (const title of [
    "Dati personali",
    "Esperienze",
    "Istruzione",
    "Lingue",
    "Patenti",
    "Disponibilità",
  ])
    await expect(sheet.getByRole("heading", { name: title })).toBeVisible()
  const recent = page.getByTestId("ultimi-dati")
  await expect(recent).toContainText("Muletto")
  await recent.getByRole("button", { name: "Annulla" }).click()
  await expect(recent).toHaveCount(0)
  expect(undone).toBe(true)
})
