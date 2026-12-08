import { expect, type Page, test } from "@playwright/test"

const JOB = {
  job: {
    id: "33333333-3333-3333-3333-333333333333",
    profile_id: "p",
    source: "adzuna",
    url: "https://example.com/annuncio",
    status: "pronto",
    data: {
      title: "Magazziniere notturno",
      company: "Deposito Finto",
      comune: "Bergamo",
    },
  },
  match: {
    job_id: "33333333-3333-3333-3333-333333333333",
    profile_id: "p",
    score: 82,
    ai_fit: 85,
    ats_score: 70,
    pros: [],
    gaps: [],
    scam_flags: [],
    excluded_reasons: [],
    status: "nuovo",
  },
}

const RUN = {
  id: "r1",
  profile_id: "p",
  started_at: "2026-11-09T08:00:00Z",
  finished_at: "2026-11-09T08:01:00Z",
  collected: 40,
  new: 12,
  merged: 5,
  excluded: 3,
  scored: 9,
  above_threshold: 2,
  errors: [
    "Jooble: Jooble: inserisci la chiave API nelle impostazioni delle fonti",
  ],
  status: "completata",
}

const SOURCES = [
  {
    id: "s-prop",
    profile_id: "p",
    kind: "ats",
    name: "acmefinta (lever)",
    config: { url: "https://jobs.lever.co/acmefinta" },
    status: "proposta",
    last_error: null,
  },
  {
    id: "s-err",
    profile_id: "p",
    kind: "jooble",
    name: "Jooble (serve una chiave gratuita)",
    config: {},
    status: "errore",
    last_error:
      "Jooble: inserisci la chiave API nelle impostazioni delle fonti",
  },
]

async function mockSearchPage(page: Page) {
  let started = false
  const patched: string[] = []
  const statuses: unknown[] = []
  await page.route("**/api/v1/profiles/*/search/last", (route) =>
    route.fulfill({ json: started ? RUN : null }),
  )
  await page.route("**/api/v1/profiles/*/search", (route) => {
    started = true
    return route.fulfill({
      json: { id: "t-s", kind: "search.run", status: "queued", payload: {} },
    })
  })
  await page.route("**/api/v1/tasks/t-*", (route) =>
    route.fulfill({
      json: { id: "t", kind: "x", status: "done", payload: {} },
    }),
  )
  await page.route("**/api/v1/profiles/*/sources", (route) =>
    route.fulfill({ json: SOURCES }),
  )
  await page.route("**/api/v1/sources/*", (route) => {
    patched.push(route.request().postData() ?? "")
    return route.fulfill({ json: { ...SOURCES[0], status: "attiva" } })
  })
  await page.route("**/api/v1/profiles/*/sources/discover", (route) =>
    route.fulfill({
      json: { id: "t-d", kind: "discovery.run", status: "queued", payload: {} },
    }),
  )
  await page.route("**/api/v1/profiles/*/jobs", (route) =>
    route.fulfill({ json: [JOB] }),
  )
  await page.route("**/api/v1/jobs/*/status", (route) => {
    statuses.push(route.request().postDataJSON())
    return route.fulfill({ json: { ...JOB.match, status: "scartato" } })
  })
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.goto("/annunci")
  return { patched, statuses }
}

test("avvia ricerca mostra riepilogo", async ({ page }) => {
  await mockSearchPage(page)
  await page.getByRole("button", { name: "Avvia ricerca" }).click()
  const summary = page.getByTestId("riepilogo-ricerca")
  await expect(summary).toContainText("40 raccolti")
  await expect(summary).toContainText("2 sopra soglia")
  await expect(summary).toContainText("inserisci la chiave API")
})

test("attiva fonte proposta", async ({ page }) => {
  const { patched } = await mockSearchPage(page)
  await page.getByRole("tab", { name: /Fonti/ }).click()
  await expect(page.getByTestId("proposte-fonti")).toContainText("acmefinta")
  await expect(
    page.getByText("inserisci la chiave API nelle impostazioni delle fonti"),
  ).toBeVisible()
  await page.getByRole("button", { name: "Attiva acmefinta (lever)" }).click()
  await expect.poll(() => patched.length).toBe(1)
  expect(JSON.parse(patched[0])).toEqual({ status: "attiva" })
})

test("scarta con motivo", async ({ page }) => {
  const { statuses } = await mockSearchPage(page)
  await page
    .getByTestId("riga-annuncio")
    .first()
    .getByRole("button")
    .first()
    .click() // apre il dettaglio
  await page.getByRole("button", { name: "Scarta", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Troppo lontano").check()
  await dialog.getByLabel("Nota (facoltativa)").fill("Più di un'ora di strada")
  await dialog.getByRole("button", { name: "Scarta annuncio" }).click()
  await expect.poll(() => statuses.length).toBe(1)
  expect(statuses[0]).toEqual({
    status: "scartato",
    reason: "troppo lontano",
    note: "Più di un'ora di strada",
  })
})

test("filtri degli annunci", async ({ page }) => {
  await mockSearchPage(page)
  // primo caricamento della pagina: su Windows in CI il server Vite supera i 5 secondi (errori 320, 420)
  await expect(page.getByText("Magazziniere notturno")).toBeVisible({
    timeout: 30_000,
  })
  await page.getByRole("tab", { name: "Salvati" }).click()
  await expect(page.getByText("Magazziniere notturno")).toHaveCount(0)
  await page.getByRole("tab", { name: "Sopra la soglia" }).click()
  await expect(page.getByText("Magazziniere notturno")).toBeVisible()
})

test("lacune con corsi nel profilo", async ({ page }) => {
  let saved: unknown = null
  await page.route("**/api/v1/profiles/*/improvements", (route) =>
    route.fulfill({
      json: [
        {
          id: "lacuna:patentino-muletto",
          kind: "lacuna",
          title: "Patentino muletto",
          why: "Richiesto in 4 annunci degli ultimi 60 giorni e non è nella tua scheda.",
          weight: "medio",
          weight_text: "Pesa abbastanza",
          action: "corsi",
          gap: "patentino muletto",
          courses: [
            {
              name: "Patentino muletto (corso sicurezza Accordo Stato-Regioni)",
              url: "https://duckduckgo.com/?q=corso+patentino+muletto",
            },
          ],
        },
      ],
    }),
  )
  await page.route("**/api/v1/profiles/*/suggestions", (route) =>
    route.fulfill({
      json: [
        {
          kind: "raggio",
          message:
            "Hai scartato 3 annunci perché troppo lontani: vuoi ridurre il raggio a 25 km?",
          change: { radius_km: 25 },
        },
      ],
    }),
  )
  await page.route("**/api/v1/profiles/*/preferences", (route) => {
    if (route.request().method() === "PUT") {
      saved = route.request().postDataJSON()
      return route.fulfill({ json: saved })
    }
    return route.fulfill({ json: { zone: "Bergamo", radius_km: 60 } })
  })
  await page.goto("/profilo")
  const sugg = page.getByTestId("suggerimenti")
  await sugg.waitFor()
  await expect(sugg).toContainText("Patentino muletto")
  await expect(sugg).toContainText("4 annunci")
  await sugg.getByRole("button", { name: "Corsi", exact: true }).click()
  await expect(
    sugg.getByRole("link", { name: /Patentino muletto \(corso/ }),
  ).toHaveAttribute("href", /duckduckgo/)
  const box = page.getByTestId("consigli-preferenze")
  await box.waitFor()
  await box.getByRole("button", { name: "Applica" }).click()
  await expect.poll(() => saved).toEqual({ zone: "Bergamo", radius_km: 25 })
})
