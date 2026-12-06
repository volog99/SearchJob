import { expect, type Page, test } from "@playwright/test"
import { gate } from "./utils/held"

const JOB = {
  job: {
    id: "22222222-2222-2222-2222-222222222222",
    profile_id: "p",
    source: "manuale",
    url: null,
    status: "pronto",
    data: {
      title: "Carrellista turno giornaliero",
      company: "Logistica Brembo",
      comune: "Dalmine",
      apply_channel: "email",
    },
  },
  match: {
    job_id: "22222222-2222-2222-2222-222222222222",
    profile_id: "p",
    score: 87,
    ai_fit: 90,
    ats_score: 80,
    pros: ["Patentino muletto"],
    gaps: ["Inglese B1"],
    scam_flags: [],
    excluded_reasons: [],
    status: "nuovo",
  },
}

async function setup(
  page: Page,
  apply: (route: import("@playwright/test").Route) => Promise<void>,
) {
  let added = false
  await page.route("**/api/v1/profiles/*/jobs", (route) => {
    if (route.request().method() !== "POST")
      return route.fulfill({ json: added ? [JOB] : [] })
    added = true
    return route.fulfill({
      json: { id: "t1", kind: "job.import", status: "queued", payload: {} },
    })
  })
  await page.route("**/api/v1/tasks/t1", (route) =>
    route.fulfill({
      json: { id: "t1", kind: "job.import", status: "done", payload: {} },
    }),
  )
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/jobs/*/apply", apply)
  await page.goto("/annunci")
  await page.getByRole("button", { name: "Aggiungi", exact: true }).click()
  await page.getByRole("tab", { name: "Testo" }).click()
  await page
    .getByLabel("Testo dell'annuncio")
    .fill("Cercasi carrellista a Dalmine, inviare CV a hr@brembo.it")
  await page.getByRole("button", { name: "Analizza annuncio" }).click()
  await expect(page.getByText("Annuncio analizzato")).toBeVisible()
  await page
    .getByTestId("riga-annuncio")
    .first()
    .getByRole("button")
    .first()
    .click() // apre il dettaglio
}

test("incolla annuncio mostra punteggio", async ({ page }) => {
  await setup(page, (r) => r.fulfill({ json: {} }))
  await expect(
    page.getByRole("img", { name: "Voto 9 su 10, Ottimo" }).first(),
  ).toBeVisible()
  await expect(page.getByText("Patentino muletto")).toBeVisible()
})

test("candidatura veloce senza email configurata mostra serve intervento", async ({
  page,
}) => {
  await setup(page, (r) =>
    r.fulfill({
      json: {
        id: "a1",
        job_id: JOB.job.id,
        title: "Carrellista",
        company: "x",
        channel: "email",
        status: "serve_intervento",
        reason: "Configura l'account email in Impostazioni",
        sent_at: null,
        attachments: [],
      },
    }),
  )
  await page.getByRole("button", { name: "Candidati", exact: true }).click()
  // R8b: il clic crea solo la bozza e l'avviso dice perché è ferma
  await expect(
    page.getByText(
      "Bozza per «Carrellista» ferma: Configura l'account email in Impostazioni",
    ),
  ).toBeVisible()
})

test("doppio click crea una sola candidatura", async ({ page }) => {
  let calls = 0
  const held = gate() // risposta in sospeso: il secondo clic arriva di sicuro durante la prima (errore 319)
  await setup(page, async (r) => {
    calls++
    await held.wait()
    await r.fulfill({
      json: {
        id: "a1",
        job_id: JOB.job.id,
        title: "Carrellista",
        company: "x",
        channel: "email",
        status: "inviata",
        reason: null,
        sent_at: "2026-11-08T10:00:00",
        attachments: ["CV.pdf"],
      },
    })
  })
  const button = page.getByRole("button", { name: "Candidati", exact: true })
  await button.waitFor()
  // due clic prima che React ridisegni: il secondo non deve partire
  await button.evaluate((b: HTMLElement) => {
    b.click()
    b.click()
  })
  held.release()
  await expect(
    page.getByText(/per «Carrellista» c'è già una candidatura/),
  ).toBeVisible()
  await expect(page.getByTestId("anteprima-invio")).toHaveCount(0) // nessuna finestra: è solo una bozza
  expect(calls).toBe(1)
})
