// R8b (scelta A del capo, 06/12/2026): «Candidati» crea solo la bozza e resta dov'è, con un avviso che porta alla
// candidatura. La finestra «Confermi l'invio?» si apre da «Controlla e invia» nel dettaglio della candidatura e l'invio
// parte solo da «Conferma»; «Annulla», Esc e un clic fuori non inviano nulla. API simulate: nessuna email esce.
import { expect, type Page, test } from "@playwright/test"
import { gate } from "./utils/held"

const JOB_ID = "33333333-3333-3333-3333-333333333333"
const APP_ID = "44444444-4444-4444-4444-444444444444"
const PREVIEW_ID = "55555555-5555-5555-5555-555555555555"

const PREVIEW_APP = {
  id: APP_ID,
  job_id: JOB_ID,
  title: "Carrellista turno giornaliero",
  company: "Logistica Finta",
  recipient: "hr@logistica-finta.example",
  channel: "email",
  status: "anteprima",
  reason: null,
  sent_at: null,
  attachments: [],
  followup_draft: null,
  followup_sent_at: null,
  interview_at: null,
  interview_location: null,
  status_manual: false,
  kind: "job",
  preview: {
    id: PREVIEW_ID,
    channel: "email",
    recipient: "hr@logistica-finta.example",
    subject: "Candidatura: Carrellista turno giornaliero — Marco Finto",
    body: "Gentili responsabili,\n\nsono un carrellista con patente B.\n\nMarco Finto",
    attachments: ["CV_Marco_Finto.pdf"],
    cv_document_id: null,
    files: [
      {
        name: "CV_Marco_Finto.pdf",
        kind: "cv",
        mime: "application/pdf",
        document_id: null,
      },
    ],
    fields: [],
  },
}

const JOB = {
  job: {
    id: JOB_ID,
    profile_id: "p",
    source: "manuale",
    url: null,
    status: "pronto",
    data: {
      title: "Carrellista turno giornaliero",
      company: "Logistica Finta",
      comune: "Dalmine",
      apply_channel: "email",
    },
  },
  match: {
    job_id: JOB_ID,
    profile_id: "p",
    score: 87,
    ai_fit: 90,
    ats_score: 80,
    pros: ["Patentino muletto"],
    gaps: [],
    scam_flags: [],
    excluded_reasons: [],
    status: "nuovo",
  },
}

/** Le chiamate a «Invia davvero» (`POST /applications/{id}/send`) con il corpo inviato. */
async function mockSend(page: Page) {
  const sent: unknown[] = []
  await page.route(`**/api/v1/applications/${APP_ID}/send`, (route) => {
    sent.push(route.request().postDataJSON())
    return route.fulfill({
      json: {
        ...PREVIEW_APP,
        status: "inviata",
        sent_at: "2026-12-05T10:00:00Z",
        attachments: ["CV_Marco_Finto.pdf"],
        preview: null,
      },
    })
  })
  return sent
}

/** Annunci con il dettaglio aperto; `apply` risponde con l'anteprima quando `held` (se c'è) lo lascia passare. */
async function openJob(page: Page, held?: ReturnType<typeof gate>) {
  let applied = 0
  await page.route("**/api/v1/profiles/*/jobs", (route) =>
    route.fulfill({ json: [JOB] }),
  )
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/jobs/*/apply", async (route) => {
    applied++
    if (held) await held.wait()
    await route.fulfill({ json: PREVIEW_APP })
  })
  await page.goto("/annunci")
  const row = page.getByTestId("riga-annuncio").first()
  await row.waitFor()
  await row.getByRole("button").first().click() // apre il dettaglio
  return () => applied
}

/** La pagina Candidature con la sola bozza dell'anteprima. */
async function openApplications(page: Page) {
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [PREVIEW_APP] }),
  )
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/notifications*", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.goto("/candidature")
  await page.getByTestId("dettaglio-candidatura").waitFor()
}

test("«Candidati» crea solo la bozza: nessuna finestra, nessun invio; l'avviso porta alla candidatura", async ({
  page,
}) => {
  const sent = await mockSend(page)
  const held = gate() // la bozza si prepara: il clic non apre nulla nemmeno nell'attesa
  const applied = await openJob(page, held)
  await page.getByRole("button", { name: "Candidati", exact: true }).click()
  await expect(page.getByTestId("anteprima-invio")).toHaveCount(0)
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [PREVIEW_APP] }),
  )
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: [] }),
  )
  held.release()
  await expect(page.getByText(/Bozza pronta per «Carrellista/)).toBeVisible()
  await expect(page.getByText(/Non è partito nulla/)).toBeVisible()
  await expect(page.getByTestId("anteprima-invio")).toHaveCount(0)
  expect(applied()).toBe(1)
  expect(sent).toEqual([]) // senza «Conferma» non parte nessun invio

  // l'avviso porta alla candidatura, dove si controlla e si conferma
  await page.getByRole("button", { name: "Apri la candidatura" }).click()
  await expect(page).toHaveURL(/\/candidature\?app=/)
  await page.getByRole("button", { name: "Controlla e invia" }).click()
  const dialog = page.getByTestId("anteprima-invio")
  await expect(
    dialog.getByRole("heading", { name: "Confermi l'invio?" }),
  ).toBeVisible()
  await expect(dialog).toContainText("hr@logistica-finta.example")
  await expect(dialog).toContainText(PREVIEW_APP.preview.subject)
  await expect(dialog.getByTestId("anteprima-testo")).toContainText(
    "sono un carrellista con patente B.",
  )
  await expect(dialog).toContainText("CV_Marco_Finto.pdf")
  await expect(dialog).toContainText("CV · PDF")
  expect(sent).toEqual([]) // aperta la finestra, nessun invio

  await dialog.getByRole("button", { name: "Conferma" }).click()
  await expect.poll(() => sent).toEqual([{ preview_id: PREVIEW_ID }])
  await expect(dialog).toBeHidden()
})

test("dal dettaglio della candidatura: «Annulla», Esc e un clic fuori non inviano", async ({
  page,
}) => {
  const sent = await mockSend(page)
  await openApplications(page)
  const review = page.getByRole("button", { name: "Controlla e invia" })
  await review.click()
  const dialog = page.getByTestId("anteprima-invio")
  await expect(dialog).toContainText("hr@logistica-finta.example")
  await page.mouse.click(5, 5) // fuori dalla finestra: resta aperta (un doppio clic non la chiude)
  await expect(dialog).toBeVisible()
  await dialog.getByRole("button", { name: "Annulla" }).click()
  await expect(dialog).toBeHidden()

  await review.click()
  await expect(dialog).toContainText("hr@logistica-finta.example")
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
  expect(sent).toEqual([])
})

test("la bozza dell'elenco si apre a destra: «Annulla» chiude senza inviare", async ({
  page,
}) => {
  const sent = await mockSend(page)
  await openApplications(page)
  // la prima candidatura è già scelta a destra
  await expect(page.getByTestId("dettaglio-candidatura")).toContainText(
    "Carrellista turno giornaliero",
  )
  await page.getByRole("button", { name: "Controlla e invia" }).click()
  const dialog = page.getByTestId("anteprima-invio")
  await dialog.getByRole("button", { name: "Annulla" }).click()
  await expect(dialog).toBeHidden()
  expect(sent).toEqual([])
})
