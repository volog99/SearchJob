import { expect, test } from "@playwright/test"

// Barra di avanzamento con i dettagli (spec Fase 9 §5b): la ricerca mostra fase e percentuale,
// e il pannello «Attività» nell'intestazione elenca il lavoro in corso.
const RUNNING = {
  id: "t-p",
  kind: "search.run",
  label: "Ricerca annunci",
  status: "running",
  progress: 40,
  detail: "Fonte 2 di 3: leggo Indeed",
  steps: [
    {
      at: "2026-11-10T08:00:00Z",
      progress: 5,
      detail: "Fonte 1 di 3: leggo InfoJobs",
    },
    {
      at: "2026-11-10T08:00:05Z",
      progress: 40,
      detail: "Fonte 2 di 3: leggo Indeed",
    },
  ],
  payload: {},
}

test("la ricerca mostra la barra con la fase e il pannello Attività", async ({
  page,
}) => {
  let polls = 0
  let started = false
  await page.route("**/api/v1/profiles/*/search/last", (route) =>
    route.fulfill({ json: null }),
  )
  await page.route("**/api/v1/profiles/*/search", (route) => {
    started = true
    return route.fulfill({
      json: { ...RUNNING, status: "queued", progress: 0 },
    })
  })
  await page.route("**/api/v1/tasks/t-p", (route) => {
    polls += 1
    return route.fulfill({
      json: polls < 4 ? RUNNING : { ...RUNNING, status: "done", progress: 100 },
    })
  })
  await page.route("**/api/v1/tasks/active", (route) =>
    route.fulfill({ json: started && polls < 4 ? [RUNNING] : [] }),
  )
  for (const path of ["sources", "jobs", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (route) =>
      route.fulfill({ json: [] }),
    )
  await page.goto("/annunci")
  await page.getByRole("button", { name: "Avvia ricerca" }).click()
  const bar = page.getByTestId("avanzamento").first()
  await expect(bar).toContainText("Fonte 2 di 3: leggo Indeed")
  await expect(bar).toContainText("40%")
  await expect(bar).toContainText("Fonte 1 di 3: leggo InfoJobs")
  await page.getByRole("button", { name: /Attività in corso \(1\)/ }).click()
  await expect(
    page.getByRole("dialog").getByText("Ricerca annunci", { exact: true }), // nel pannello; la barra di stato lo annuncia a parte (A3)
  ).toBeVisible()
  await expect(page.getByRole("button", { name: "Avvia ricerca" })).toBeVisible(
    {
      timeout: 15000,
    },
  )
})

test("una ricerca partita da sola mostra la barra e blocca il pulsante", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/search/last", (route) =>
    route.fulfill({ json: null }),
  )
  await page.route("**/api/v1/tasks/active", (route) =>
    route.fulfill({ json: [RUNNING] }),
  )
  for (const path of ["sources", "jobs", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (route) =>
      route.fulfill({ json: [] }),
    )
  await page.goto("/annunci")
  const running = page.getByRole("button", { name: "Ricerca in corso…" })
  await running.waitFor()
  await expect(running).toBeDisabled()
  await expect(page.getByTestId("avanzamento").first()).toContainText(
    "Fonte 2 di 3: leggo Indeed",
  )
})
