import { expect, test } from "@playwright/test"

// Controllo di ogni azione (spec Fase 9 §M): un'azione che fallisce → avviso subito → «Indaga» → spiegazione.
test("azione non riuscita: avviso con Indaga e spiegazione dell'Assistente", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/search", (route) =>
    route.fulfill({
      status: 500,
      json: { detail: "Servizio di ricerca non raggiungibile" },
    }),
  )
  await page.route("**/api/v1/actions/*/investigate", (route) =>
    route.fulfill({
      json: {
        causa: "Il servizio di ricerca non ha risposto.",
        soluzione: "1. Controlla Internet\n2. Riprova tra poco",
        azione: "riprova",
        fonti: [{ titolo: "Guida", url: "https://esempio.it/guida" }],
      },
    }),
  )
  await page.goto("/annunci")
  await page.getByRole("button", { name: "Avvia ricerca" }).click()
  const toast = page.getByText("Non riuscito: Avvia ricerca")
  await expect(toast).toBeVisible()
  await page.getByRole("button", { name: "Indaga" }).first().click()
  await page.getByRole("button", { name: /^Indaga \(/ }).click() // con la stima del costo
  await expect(page.getByTestId("indagine")).toContainText(
    "Il servizio di ricerca non ha risposto.",
  )
  await expect(
    page.getByTestId("indagine").getByRole("link", { name: "Guida" }),
  ).toBeVisible()
  await page.getByRole("button", { name: "Chiudi e riprova" }).click()
  await expect(page.getByTestId("indagine")).toHaveCount(0)
})
