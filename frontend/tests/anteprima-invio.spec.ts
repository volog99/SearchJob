// Collaudo C0c (decisione del capo del 05/12/2026): «Candidatura veloce» apre l'anteprima; l'invio parte solo da
// «Invia davvero», «Annulla» non invia nulla. API simulate: nessuna email esce.
import { expect, type Page, test } from "@playwright/test"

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

test("candidatura veloce: anteprima, poi invio solo con «Invia davvero»", async ({
  page,
}) => {
  const sent = await mockSend(page)
  let applied = 0
  await page.route("**/api/v1/profiles/*/jobs", (route) =>
    route.fulfill({ json: [JOB] }),
  )
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/jobs/*/apply", (route) => {
    applied++
    return route.fulfill({ json: PREVIEW_APP })
  })
  await page.goto("/annunci")
  const row = page.getByTestId("riga-annuncio").first()
  await row.waitFor()
  await row.getByRole("button").first().click() // apre il dettaglio
  await page.getByRole("button", { name: "Candidatura veloce" }).click()

  const dialog = page.getByTestId("anteprima-invio")
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText("hr@logistica-finta.example")
  await expect(dialog).toContainText(PREVIEW_APP.preview.subject)
  await expect(dialog.getByTestId("anteprima-testo")).toContainText(
    "sono un carrellista con patente B.",
  )
  await expect(dialog).toContainText("CV_Marco_Finto.pdf")
  expect(applied).toBe(1)
  expect(sent).toEqual([]) // aperta la finestra, nessun invio

  await dialog.getByRole("button", { name: "Invia davvero" }).click()
  await expect.poll(() => sent).toEqual([{ preview_id: PREVIEW_ID }])
  await expect(dialog).toBeHidden()
  await expect(
    page.getByText("Candidatura inviata", { exact: true }),
  ).toBeVisible()
})

test("«Annulla» chiude l'anteprima senza inviare", async ({ page }) => {
  const sent = await mockSend(page)
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [PREVIEW_APP] }),
  )
  await page.route("**/api/v1/profiles/*/notifications*", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.goto("/candidature")
  const review = page.getByRole("button", { name: "Rivedi e invia" })
  await review.waitFor()
  await review.click()
  const dialog = page.getByTestId("anteprima-invio")
  await expect(dialog).toContainText("hr@logistica-finta.example")
  await dialog.getByRole("button", { name: "Annulla" }).click()
  await expect(dialog).toBeHidden()

  await review.click() // anche «Esc» chiude senza inviare
  await expect(dialog).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
  expect(sent).toEqual([])
})
