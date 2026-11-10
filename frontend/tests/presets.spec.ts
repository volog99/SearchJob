import { expect, test } from "@playwright/test"

// Tendine con preselezioni e «Altro…» (spec Fase 10 §10.4).
test("frequenza della ricerca: valore consigliato o «Altro…» scritto a mano", async ({
  page,
}) => {
  const bodies: Record<string, unknown>[] = []
  await page.route("**/api/v1/settings/app", (route) => {
    if (route.request().method() === "GET") return route.continue()
    bodies.push(route.request().postDataJSON())
    return route.fulfill({ json: {} })
  })
  await page.goto("/settings/ricerca")
  const field = page.getByLabel("Ricerca ogni (ore)")
  await field.selectOption("12")
  await expect.poll(() => bodies.at(-1)).toEqual({ search_every_hours: 12 })
  await field.selectOption("altro")
  const typed = page.getByLabel("Ricerca ogni (ore)")
  await typed.fill("36")
  await typed.blur()
  await expect.poll(() => bodies.at(-1)).toEqual({ search_every_hours: 36 })
})
