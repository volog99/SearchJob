// E3b estrazione locale: «Dal tuo elenco», «Leggi con l'AI invece della ricetta», tetto nei Limiti, note del giro, guida
// all'installazione di NuExtract. Tutte le API simulate (URL da src/client/sdk.gen.ts).
import { expect, type Page, test } from "@playwright/test"

const SITES = [
  {
    id: "acme",
    name: "Acme Lavoro",
    address: "acme.it",
    category: "Generalisti",
    outcome: "jsonld_ats",
    checked_on: "2026-12-03",
    source_status: null,
  },
  {
    id: "giornale",
    name: "Giornale Lavoro",
    address: "giornale.it",
    category: "Generalisti",
    outcome: "layout",
    checked_on: "2026-12-03",
    page: "https://giornale.it/annunci/lavoro",
    reason: "Nessun dato strutturato: serve imparare il layout della pagina",
    source_status: "proposta",
  },
  {
    id: "chiuso",
    name: "Sito chiuso",
    address: "chiuso.it",
    category: "Volontariato",
    outcome: null,
    checked_on: "2026-12-03",
    reason: "risponde HTTP 403",
    source_status: null,
  },
]
const RECIPE = {
  id: "s-ricetta",
  profile_id: "p",
  kind: "recipe_page",
  name: "Magazzini Bianchi",
  status: "attiva",
  config: { url: "https://bianchi.it/lavora", domain: "bianchi.it" },
  last_error: null,
  last_run_at: null,
  created_at: "2026-12-01T08:00:00Z",
}

const TOKENS = {
  input_tokens: 0,
  output_tokens: 0,
  requests: 0,
  calls: 0,
  cost_eur: 0,
}

async function quietJobsPage(page: Page, run: object | null = null) {
  for (const path of ["applications", "jobs"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: run }),
  )
}

test("Dal tuo elenco: attiva i selezionati, i siti da imparare restano tra le proposte", async ({
  page,
}) => {
  await quietJobsPage(page)
  const calls: { url: string; body: unknown }[] = []
  await page.route("**/api/v1/profiles/*/sources", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/sources/user-sites", (r) =>
    r.fulfill({ json: SITES }),
  )
  await page.route("**/api/v1/profiles/*/sources/manual", (r) => {
    const body = r.request().postDataJSON() as { url: string }
    calls.push({ url: r.request().url(), body })
    const domain = new URL(body.url).hostname
    return r.fulfill({
      json: {
        id: `s-${domain}`,
        profile_id: "p",
        kind: "sito",
        name: domain,
        status: "proposta",
        config: {
          domain,
          url: body.url,
          classe: domain === "acme.it" ? "jsonld_ats" : "layout",
        },
      },
    })
  })
  await page.route("**/api/v1/profiles/*/sources/activate", (r) => {
    calls.push({ url: r.request().url(), body: r.request().postDataJSON() })
    return r.fulfill({
      json: [{ domain: "acme.it", status: "attiva", source_id: "s-acme.it" }],
    })
  })
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  const card = page.getByTestId("dal-tuo-elenco")
  await card.getByRole("button", { name: "Mostra il tuo elenco" }).click()
  await expect(card.getByTestId("elenco-siti")).toContainText("Acme Lavoro")
  // una proposta si vede anche con il filtro, si seleziona e lo dice
  await expect(card.getByTestId("elenco-siti")).toContainText("Tra le proposte")
  // di serie solo quelli da attivare: il sito non letto si vede togliendo il filtro, ma non si seleziona
  await expect(card).not.toContainText("Sito chiuso")
  await card.getByRole("switch", { name: "Solo quelli da attivare" }).click()
  await expect(card).toContainText("risponde HTTP 403") // il motivo vero della verifica
  await expect(card.getByLabel("Seleziona Sito chiuso")).toBeDisabled()
  await card.getByLabel("Seleziona Acme Lavoro").click()
  await card.getByLabel("Seleziona Giornale Lavoro").click()
  await card.getByRole("button", { name: "Attiva selezionati (2)" }).click()
  await expect(card.getByTestId("esito-elenco")).toContainText(
    "Attivati: Acme Lavoro",
  )
  await expect(card.getByTestId("esito-elenco")).toContainText(
    "Da imparare (li trovi tra le proposte: l'AI chiede prima il costo): Giornale Lavoro",
  )
  // la sezione lavoro usata nella verifica, non la home
  expect(calls.map((c) => c.body)).toEqual([
    { url: "https://acme.it/" },
    { items: [{ domain: "acme.it", kind: "jsonld_ats" }], confirmed: false },
    { url: "https://giornale.it/annunci/lavoro" },
  ])
})

test("Dal tuo elenco vuoto", async ({ page }) => {
  await quietJobsPage(page)
  await page.route("**/api/v1/profiles/*/sources", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/sources/user-sites", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  const card = page.getByTestId("dal-tuo-elenco")
  await card.getByRole("button", { name: "Mostra il tuo elenco" }).click()
  await expect(card).toContainText("Il tuo elenco è vuoto.")
})

const AI_SWITCH = "Leggi con l'AI invece della ricetta"

test("Leggi con l'AI invece della ricetta, con il provider accanto", async ({
  page,
}) => {
  await quietJobsPage(page)
  let source: typeof RECIPE = RECIPE
  const patches: unknown[] = []
  await page.route("**/api/v1/ai/estimate*", (r) =>
    r.fulfill({
      json: {
        eur: 0.01,
        local: false,
        available: true,
        text: "circa 1 centesimo",
        provider: "Claude finto",
        model: "claude-haiku-4-5",
        choice_pending: false,
      },
    }),
  )
  await page.route("**/api/v1/profiles/*/sources", (r) =>
    r.fulfill({ json: [source] }),
  )
  await page.route("**/api/v1/sources/s-ricetta", (r) => {
    const body = r.request().postDataJSON() as { ai_reading: boolean }
    patches.push(body)
    source = {
      ...RECIPE,
      config: { ...RECIPE.config, modello_locale: body.ai_reading },
    } as typeof RECIPE
    return r.fulfill({ json: source })
  })
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  const box = page.getByRole("switch", { name: AI_SWITCH })
  await box.waitFor()
  await expect(box).not.toBeChecked()
  await expect(page.getByTestId("scheda-fonti")).toContainText(
    "usa la scheda video",
  )
  await expect(page.getByTestId("lettura-ai-con")).toContainText(
    "Con Claude finto (claude-haiku-4-5), cloud, pseudonimizzato",
  )
  await expect(
    page.getByTestId("lettura-ai-con").getByRole("link"),
  ).toHaveAttribute("href", "/settings/ai")
  await box.click()
  await expect(box).toBeChecked()
  await expect.poll(() => patches).toEqual([{ ai_reading: true }])
})

test("Leggi con l'AI: salvataggio fallito, l'interruttore torna com'era", async ({
  page,
}) => {
  await quietJobsPage(page)
  let patches = 0
  await page.route("**/api/v1/profiles/*/sources", (r) =>
    r.fulfill({ json: [RECIPE] }),
  )
  await page.route("**/api/v1/sources/s-ricetta", (r) => {
    patches += 1
    return r.fulfill({ status: 500, json: { detail: "Errore del server" } })
  })
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  const box = page.getByRole("switch", { name: AI_SWITCH })
  await box.waitFor()
  await box.click()
  await expect.poll(() => patches).toBe(1)
  await expect(box).not.toBeChecked()
})

test("note del giro sotto il riepilogo, non come errore", async ({ page }) => {
  await quietJobsPage(page, {
    id: "r",
    profile_id: "p",
    started_at: "2026-12-04T08:00:00Z",
    finished_at: "2026-12-04T08:10:00Z",
    collected: 4,
    new: 1,
    merged: 0,
    excluded: 0,
    scored: 1,
    above_threshold: 0,
    errors: [],
    notes: ["3 pagine rinviate al giro dopo: tetto del modello locale"],
    status: "completata",
  })
  await page.goto("/annunci")
  await page.getByTestId("nota-ricerca").waitFor()
  await expect(page.getByTestId("nota-ricerca")).toContainText(
    "3 pagine rinviate",
  )
  await expect(page.getByTestId("nota-ricerca")).not.toHaveClass(/text-warning/)
})

test("tetto del modello locale nei Limiti", async ({ page }) => {
  const state = {
    moderate_rate: true,
    confirm_cost: true,
    respect_robots: true,
    blocked_list: true,
    local_pages_per_run: 10,
  }
  const bodies: unknown[] = []
  await page.route("**/api/v1/settings/sources-limits", (r) => {
    if (r.request().method() === "GET") return r.fulfill({ json: state })
    const body = r.request().postDataJSON()
    bodies.push(body)
    if (body.local_pages_per_run === 7)
      return r.fulfill({ status: 500, json: { detail: "Errore del server" } })
    Object.assign(state, body)
    return r.fulfill({ json: state })
  })
  await page.goto("/settings/ricerca")
  const field = page.getByLabel(
    "Pagine lette con il modello locale a ogni giro",
  )
  await field.waitFor()
  await expect(field).toHaveValue("10")
  await field.fill("500")
  await field.blur()
  await expect(page.getByText("Il valore massimo è 200")).toBeVisible()
  await field.fill("4")
  await field.blur()
  await expect.poll(() => bodies).toEqual([{ local_pages_per_run: 4 }])
  await expect(field).toHaveValue("4")
  // errore del server (non la conferma 409): il campo torna al valore salvato
  await field.fill("7")
  await field.blur()
  await expect
    .poll(() => bodies)
    .toEqual([{ local_pages_per_run: 4 }, { local_pages_per_run: 7 }])
  await expect(field).toHaveValue("4")
})

test("guida a NuExtract: comandi e modello non installato", async ({
  page,
}) => {
  await page.route("**/api/v1/keys", (r) =>
    r.request().method() === "GET"
      ? r.fulfill({
          json: [
            {
              id: "k-ollama",
              kind: "ai",
              service: "ollama",
              service_name: "Ollama (locale)",
              group: "ai",
              label: "Ollama",
              local: true,
              checked_at: "2026-12-04T08:00:00Z",
              ok: true,
              offers: [{ id: "qwen3:8b", label: "qwen3:8b", ok: true }],
              balance: { source: null },
              usage: { month: TOKENS, total: TOKENS },
            },
          ],
        })
      : r.continue(),
  )
  await page.goto("/settings/ai")
  const guide = page.getByTestId("guida-modello-locale")
  await guide.waitFor()
  await expect(guide).toContainText("ollama pull numind/nuextract3:q4_k_m")
  await expect(guide).toContainText(
    "ollama create nuextract3-searchjob -f roles/estrattore/nuextract.Modelfile",
  )
  await expect(page.getByTestId("stato-modello-locale")).toContainText(
    "Non ancora installato",
  )
})
