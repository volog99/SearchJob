import { expect, test } from "@playwright/test"

// Fase 5: nessuna pagina bianca, errori sempre visibili, 403 non fa uscire.

test("menu laterale: «Preferenze» apre le preferenze di ricerca", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("link", { name: "Preferenze", exact: true }).click()
  await expect(page).toHaveURL(/\/preferenze/)
})

test("senza profilo le pagine mostrano l'invito a crearlo", async ({
  page,
}) => {
  await page.route(/\/api\/v1\/profiles\/(\?.*)?$/, (r) =>
    r.fulfill({ json: [] }),
  )
  for (const path of ["/aziende", "/contatti", "/risultati"]) {
    await page.goto(path)
    await expect(page.getByTestId("senza-profilo")).toBeVisible()
    await expect(
      page.getByRole("link", { name: "Crea il profilo" }),
    ).toBeVisible()
  }
})

test("un errore di lettura appare come avviso", async ({ page }) => {
  await page.route("**/api/v1/dashboard?*", (r) =>
    r.fulfill({ status: 500, json: { detail: "Errore di prova" } }),
  )
  await page.goto("/")
  await expect(
    page.getByText("Impossibile caricare i dati").first(),
  ).toBeVisible({
    timeout: 15_000, // gli errori del server si ritentano prima dell'avviso
  })
  await expect(page.getByText("Errore di prova")).toBeVisible()
})

test("un 403 mostra l'avviso senza far uscire l'utente", async ({ page }) => {
  await page.route("**/api/v1/dashboard?*", (r) =>
    r.fulfill({
      status: 403,
      json: { detail: "Non hai i permessi per questa operazione" },
    }),
  )
  await page.goto("/")
  await expect(
    page.getByText("Non hai i permessi per questa operazione"),
  ).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
})

test("un 401 (sessione non valida) riporta al login", async ({ page }) => {
  await page.route("**/api/v1/users/me", (r) =>
    r.fulfill({
      status: 401,
      json: { detail: "Sessione non valida: accedi di nuovo" },
    }),
  )
  await page.goto("/")
  await expect(page).toHaveURL(/\/login/)
})
