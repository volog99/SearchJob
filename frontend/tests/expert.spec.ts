import { expect, test } from "@playwright/test"

import { withExpert } from "./utils/expert"

// Modalità esperta (spec Fase 10 §10.5): i dettagli tecnici si vedono solo se accesi.
test("senza dettagli tecnici la scheda Sviluppo non c'è", async ({ page }) => {
  await page.goto("/errori")
  await page.getByTestId("regole-attive").waitFor()
  await expect(
    page.getByRole("tab", { name: "Agenti AI dell'app" }),
  ).toHaveCount(0)
  await expect(page.getByRole("tab", { name: "Sviluppo" })).toHaveCount(0)
})

test("con i dettagli tecnici accesi compare la scheda Sviluppo", async ({
  page,
}) => {
  await withExpert(page)
  await page.goto("/errori")
  await page.getByRole("tab", { name: "Sviluppo" }).waitFor()
})
