import { expect, test } from "@playwright/test"

const total = (value: number, change: number | null = null) => ({
  value,
  change,
})
const FULL = {
  days: 30,
  totals: {
    jobs: total(42, 5),
    pertinent: total(12, -2),
    applications: total(4, 1),
  },
  todo: [
    { kind: "fonte", text: "Fonte «Sito rotto» in errore", link: "/annunci" },
  ],
  top_jobs: [
    { job_id: "j1", title: "Magazziniere", company: "Ditta", score: 91 },
  ],
  trend: [
    { day: "2026-11-08", jobs: 3, pertinent: 1, applications: 1 },
    { day: "2026-11-09", jobs: 4, pertinent: 2, applications: 0 },
  ],
  funnel: { inviate: 4, risposte: 2, colloqui: 1, offerte: 0 },
  occupations: {
    with_requirements: [
      {
        label: "magazziniere",
        count: 8,
        requirements: [
          { tipo: "patente", valore: "B", pct: 75, status: "ok" },
          {
            tipo: "abilitazione",
            valore: "carrello elevatore",
            pct: 50,
            status: "unknown",
          },
        ],
      },
    ],
    without_requirements: [{ label: "cameriere", count: 3, requirements: [] }],
  },
  system: {
    last_search: "2026-11-09T08:00:00Z",
    next_search: "2026-11-10T08:00:00Z",
    tokens_month: 12000,
    cost_month_eur: null,
  },
}
const EMPTY = {
  ...FULL,
  totals: { jobs: total(0), pertinent: total(0), applications: total(0) },
  todo: [],
  top_jobs: [],
  trend: [],
  funnel: { inviate: 0, risposte: 0, colloqui: 0, offerte: 0 },
  occupations: { with_requirements: [], without_requirements: [] },
}
const JOB = (id: string, label: string) => ({
  job: {
    id,
    profile_id: "p",
    source: "adzuna",
    status: "pronto",
    occupation_label: label,
    created_at: new Date().toISOString(),
    data: {
      title: label === "magazziniere" ? "Magazziniere" : "Cameriere",
      company: "X",
    },
  },
  match: {
    job_id: id,
    profile_id: "p",
    score: 80,
    status: "nuovo",
    excluded_reasons: [],
  },
})

test("/ è la Dashboard e una mansione apre gli Annunci filtrati", async ({
  page,
}) => {
  await page.route("**/api/v1/dashboard?*", (r) => r.fulfill({ json: FULL }))
  for (const path of ["sources", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: [JOB("a", "magazziniere"), JOB("b", "cameriere")] }),
  )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
  await page.goto("/")
  await expect(page.getByTestId("totali")).toContainText("42")
  await expect(page.getByTestId("totali")).toContainText(
    "+5 rispetto al periodo precedente",
  )
  await expect(page.getByTestId("mansioni")).toContainText("✓ B 75%")
  await expect(page.getByTestId("mansioni")).toContainText(
    "? carrello elevatore 50%",
  )
  await expect(page.getByTestId("stato-sistema")).toContainText("12000")
  await page
    .getByTestId("mansioni")
    .getByRole("link", { name: "magazziniere" })
    .click()
  await expect(page).toHaveURL(/annunci\?.*mansione=magazziniere/)
  await expect(
    page.getByRole("heading", { name: "Annunci proposti · magazziniere" }),
  ).toBeVisible()
  await expect(page.getByText("Cameriere", { exact: true })).toHaveCount(0)
})

test("periodo ricordato e stati vuoti", async ({ page }) => {
  const asked: string[] = []
  await page.route("**/api/v1/dashboard?*", (r) => {
    asked.push(r.request().url())
    return r.fulfill({ json: EMPTY })
  })
  await page.goto("/")
  await expect(page.getByTestId("dashboard-vuota")).toContainText(
    "Avvia la prima ricerca",
  )
  await expect(page.getByTestId("da-fare")).toContainText("Tutto in ordine")
  await page.getByRole("button", { name: "7 giorni" }).click()
  await expect.poll(() => asked.some((u) => u.includes("days=7"))).toBe(true)
  await page.reload()
  await expect(page.getByRole("button", { name: "7 giorni" })).toHaveAttribute(
    "aria-pressed",
    "true",
  )
})

test("il Profilo è su /profilo", async ({ page }) => {
  await page.goto("/profilo")
  const profile = page.getByTestId("pagina-profilo")
  await expect(
    profile.or(page.getByRole("button", { name: "Crea profilo" })),
  ).toBeVisible()
})
