// R5: con una ricerca in corso l'elenco degli Annunci resta in alto (riga compatta, non un riquadro alto), i dettagli
// stanno nel pulsante «Dettagli della ricerca» e «Le mie ricerche» è una finestra con il badge «In corso».
// API simulate: nessuna fonte esterna.
import { expect, test } from "@playwright/test"

const SAVED = "5a5a5a5a-5a5a-4a5a-8a5a-5a5a5a5a5a5a"
const RUNNING = {
  id: "t-r5",
  kind: "search.run",
  label: "Ricerca annunci",
  status: "running",
  progress: 40,
  detail: "Fonte 2 di 3: leggo Indeed",
  steps: [
    {
      at: "2026-11-10T08:00:00Z",
      progress: 5,
      detail: "Fonte 1 di 3: leggo A",
    },
    {
      at: "2026-11-10T08:00:05Z",
      progress: 40,
      detail: "Fonte 2 di 3: leggo B",
    },
  ],
  saved_search_id: SAVED,
}

function job(n: number) {
  const id = `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`
  return {
    job: {
      id,
      profile_id: "p",
      source: "adzuna",
      url: "https://example.com/annuncio",
      status: "pronto",
      data: {
        title: `Annuncio finto ${n}`,
        company: "Ditta Finta",
        comune: "Bergamo",
      },
    },
    match: {
      job_id: id,
      profile_id: "p",
      score: 90 - n * 2,
      pros: [],
      gaps: [],
      labels: [],
      requirements: [],
      scam_flags: [],
      excluded_reasons: [],
      status: "nuovo",
    },
    vote: Math.max(1, 9 - Math.floor(n / 2)),
    home_score: 90 - n * 2,
  }
}

test("con la ricerca in corso l'elenco parte in alto e i dettagli sono a richiesta", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({
      json: {
        id: "r",
        profile_id: "p",
        saved_search_id: SAVED,
        started_at: "2026-11-12T08:00:00Z",
        finished_at: null,
        collected: 5,
        new: 2,
        merged: 0,
        excluded: 0,
        scored: 2,
        above_threshold: 1,
        errors: [],
        status: "in_corso",
      },
    }),
  )
  await page.route("**/api/v1/tasks/active", (r) =>
    r.fulfill({ json: [RUNNING] }),
  )
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: Array.from({ length: 14 }, (_, i) => job(i + 1)) }),
  )
  await page.route("**/api/v1/profiles/*/saved-searches", (r) =>
    r.fulfill({
      json: [
        {
          id: SAVED,
          name: "Magazzinieri",
          filters: {},
          frequency: "giornaliera",
          alert: true,
        },
        {
          id: "altra",
          name: "Altra ricerca",
          filters: {},
          frequency: "manuale",
          alert: false,
        },
      ],
    }),
  )
  for (const path of ["sources", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.goto("/annunci")

  const strip = page.getByTestId("ricerca-in-corso")
  await strip.waitFor()
  await expect(strip).toBeVisible()
  expect((await strip.boundingBox())?.height ?? 999).toBeLessThan(60) // una riga, non un riquadro
  const rows = page.getByTestId("riga-annuncio")
  await expect(rows.first()).toBeVisible()
  const first = await rows.first().boundingBox()
  expect(first?.y ?? 999).toBeLessThan(400) // la lista parte in alto (era a 585; su Linux i caratteri sono un po' più larghi e la testata può andare a capo)
  const boxes = await rows.evaluateAll((els) =>
    els.map((e) => e.getBoundingClientRect().bottom),
  )
  expect(boxes.filter((bottom) => bottom <= 745).length).toBeGreaterThanOrEqual(
    5,
  ) // sopra la barra di stato (con la ricerca ferma, prima, ne restavano 3)

  // i dettagli (fasi, fonti) stanno nella finestra, non in pagina
  await expect(page.getByTestId("avanzamento")).toHaveCount(0)
  await page.getByRole("button", { name: "Dettagli della ricerca" }).click()
  const details = page.getByRole("dialog", { name: "Dettagli della ricerca" })
  await expect(details.getByTestId("avanzamento")).toContainText("40%")
  await page.keyboard.press("Escape")
  await expect(details).toBeHidden()

  // «Le mie ricerche» è una finestra e la ricerca che gira ha il badge «In corso»
  await page.getByRole("button", { name: /Le mie ricerche/ }).click()
  const saved = page.getByRole("dialog", { name: "Le mie ricerche" })
  await expect(saved).toBeVisible()
  const running = saved
    .getByTestId("ricerca-salvata")
    .filter({ hasText: "Magazzinieri" })
  await expect(running.getByTestId("badge-in-corso")).toHaveText("In corso")
  await expect(
    saved
      .getByTestId("ricerca-salvata")
      .filter({ hasText: "Altra ricerca" })
      .getByTestId("badge-in-corso"),
  ).toHaveCount(0)
})

test("la ricerca in coda di un altro profilo non compare in questo", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
  await page.route("**/api/v1/tasks/active", (r) =>
    r.fulfill({
      json: [
        {
          ...RUNNING,
          profile_id: "00000000-0000-4000-8000-0000000000ff",
        },
      ],
    }),
  )
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: [job(1)] }),
  )
  for (const path of ["sources", "applications", "saved-searches"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.goto("/annunci")
  await page.getByTestId("riga-annuncio").first().waitFor()
  await expect(page.getByTestId("ricerca-in-corso")).toHaveCount(0)
  await expect(
    page.getByRole("button", { name: "Avvia ricerca" }),
  ).toBeEnabled()
})
