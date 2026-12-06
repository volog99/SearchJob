import { expect, type Page, test } from "@playwright/test"
import { withExpert } from "./utils/expert"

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

test("/ è il Pannello e una mansione apre gli Annunci filtrati", async ({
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
  await withExpert(page)
  await page.goto("/")
  await page.getByTestId("totali").waitFor()
  await expect(page.getByTestId("totali")).toContainText("42")
  await expect(page.getByTestId("totali")).toContainText(
    "+5 rispetto al periodo precedente",
  )
  await expect(page.getByTestId("mansioni")).toContainText("✓ B 75%")
  await expect(page.getByTestId("mansioni")).toContainText(
    "? carrello elevatore 50%",
  )
  await page
    .getByTestId("mansioni")
    .getByRole("link", { name: "magazziniere" })
    .click()
  await expect(page).toHaveURL(/annunci\?.*mansione=magazziniere/)
  // Da M5 il titolo è solo «Annunci»: il filtro per mansione si vede dalla lista.
  await expect(page.getByRole("heading", { name: "Annunci" })).toBeVisible()
  await expect(page.getByText("Magazziniere", { exact: true })).toBeVisible()
  await expect(page.getByText("Cameriere", { exact: true })).toHaveCount(0)
})

test("periodo ricordato e stati vuoti", async ({ page }) => {
  const asked: string[] = []
  await page.route("**/api/v1/dashboard?*", (r) => {
    asked.push(r.request().url())
    return r.fulfill({ json: EMPTY })
  })
  await page.goto("/")
  await page.getByTestId("dashboard-vuota").waitFor()
  await expect(page.getByTestId("dashboard-vuota")).toContainText(
    "Avvia la prima ricerca",
  )
  await expect(page.getByTestId("da-fare")).toContainText("Tutto in ordine")
  await page.getByRole("button", { name: "7 giorni" }).click()
  await expect.poll(() => asked.some((u) => u.includes("days=7"))).toBe(true)
  await page.reload()
  await page.getByRole("button", { name: "7 giorni" }).waitFor()
  await expect(page.getByRole("button", { name: "7 giorni" })).toHaveAttribute(
    "aria-pressed",
    "true",
  )
})

test("il Profilo è su /profilo", async ({ page }) => {
  await page.goto("/profilo")
  const profile = page.getByTestId("pagina-profilo")
  await profile.or(page.getByRole("button", { name: "Crea profilo" })).waitFor()
})

const ME = (is_superuser: boolean) => ({
  id: "u1",
  email: "prova@example.com",
  full_name: "Prova",
  is_active: true,
  is_superuser,
})
const KEYS = [
  {
    id: "k1",
    label: "Personale",
    service_name: "Anthropic",
    balance: { source: "stima", value: 8, unit: "EUR" },
    input_tokens: 8600,
    output_tokens: 1200,
  },
  {
    id: "k2",
    label: "Fonte",
    service_name: "Jooble",
    balance: {},
    input_tokens: 0,
    output_tokens: 0,
  },
]

type Reply = { status?: number; json: unknown }

async function mockKeys(page: Page, admin: boolean, reply: () => Reply) {
  await page.route("**/api/v1/users/me", (r) => r.fulfill({ json: ME(admin) }))
  await page.route(/\/api\/v1\/profiles\/(\?.*)?$/, (r) =>
    r.fulfill({ json: [{ id: "p1", name: "Prova", sheet: {} }] }),
  )
  await page.route("**/api/v1/dashboard?*", (r) => r.fulfill(reply()))
}

// Grafica M4: le chiavi vivono in Impostazioni › Sistema; nel Pannello resta un solo avviso se mancano.
test("avviso «Manca la chiave AI» solo per l'amministratore senza chiavi", async ({
  page,
}) => {
  let reply: Reply = { json: { ...EMPTY, keys: [] } }
  await mockKeys(page, true, () => reply)
  await page.goto("/")
  const warn = page.getByTestId("avviso-chiave")
  await warn.waitFor()
  await expect(warn).toContainText("Manca la chiave AI")
  await expect(
    warn.getByRole("link", { name: "Aggiungi in Impostazioni" }),
  ).toHaveAttribute("href", "/settings/sistema")
  await expect(page.getByTestId("dashboard-chiavi")).toHaveCount(0)
  await expect(page.getByTestId("stato-sistema")).toHaveCount(0)

  reply = { json: { ...EMPTY, keys: KEYS } }
  await page.reload()
  await page.getByTestId("totali").waitFor()
  await expect(warn).toHaveCount(0)
})

test("nessun avviso sulle chiavi per chi non è amministratore", async ({
  page,
}) => {
  await mockKeys(page, false, () => ({ json: { ...EMPTY, keys: null } }))
  await page.goto("/")
  await page.getByTestId("totali").waitFor()
  await expect(page.getByTestId("avviso-chiave")).toHaveCount(0)
})

test("Pannello vuoto: invita ad avviare la prima ricerca", async ({ page }) => {
  await mockKeys(page, false, () => ({ json: { ...EMPTY, keys: null } }))
  await page.goto("/")
  await page.getByTestId("dashboard-vuota").waitFor()
  await expect(page.getByTestId("dashboard-vuota")).toContainText(
    "Avvia la prima ricerca",
  )
  await expect(page.getByTestId("da-fare")).toContainText("Tutto in ordine.")
})

test("agenda nel Pannello e spesa AI nella barra di stato (R9)", async ({
  page,
}) => {
  await page.route("**/api/v1/dashboard?*", (r) => r.fulfill({ json: FULL }))
  await page.route("**/api/v1/profiles/*/agenda", (r) =>
    r.fulfill({
      json: {
        next: {
          kind: "colloquio",
          when: new Date(Date.now() + 3_600_000).toISOString(),
          all_day: false,
          title: "Magazziniere – Ditta Finta",
          link: "/candidature?app=prova",
          place: null,
        },
        later: [],
      },
    }),
  )
  await page.route("**/api/v1/ai/spend", (r) =>
    r.fulfill({
      json: {
        month: "2026-12",
        month_name: "dicembre",
        spent_eur: 0.38,
        capped_eur: 0.38,
        uncapped_eur: 0,
        cap_eur: 5,
        percent_of_cap: 7.6,
        pace_percent: 10,
        under_pace: true,
        per_provider: [],
      },
    }),
  )
  await page.goto("/")
  await page.getByTestId("agenda").waitFor()
  await expect(page.getByTestId("agenda")).toContainText("Prossimo impegno")
  await expect(page.getByTestId("agenda")).toContainText("Magazziniere")
  await expect(page.getByTestId("spesa-ai")).toContainText(
    "Spesa AI di dicembre 0,38 € di 5 €",
  )
  await page.getByTestId("spesa-ai").click()
  await expect(page).toHaveURL(/settings\/ai/)
})

test("senza spesa né tetto la barra non mostra la spesa AI, e l'agenda è vuota", async ({
  page,
}) => {
  await page.route("**/api/v1/dashboard?*", (r) => r.fulfill({ json: EMPTY }))
  await page.route("**/api/v1/profiles/*/agenda", (r) =>
    r.fulfill({ json: { next: null, later: [] } }),
  )
  await page.route("**/api/v1/ai/spend", (r) =>
    r.fulfill({
      json: {
        month: "2026-12",
        month_name: "dicembre",
        spent_eur: 0,
        capped_eur: 0,
        uncapped_eur: 0,
        cap_eur: null,
        percent_of_cap: null,
        pace_percent: 10,
        under_pace: null,
        per_provider: [],
      },
    }),
  )
  await page.goto("/")
  await page.getByTestId("agenda-vuota").waitFor()
  await expect(page.getByTestId("agenda-vuota")).toBeVisible()
  await expect(page.getByTestId("spesa-ai")).toHaveCount(0)
})
