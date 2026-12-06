// R8: finestra «Aggiungi» (candidatura fatta fuori), titolo e lettera modificabili prima di «Conferma», «Elimina
// bozza». API simulate: nessuna email esce, nessun dato vero.
import { expect, type Page, test } from "@playwright/test"

const JOB_ID = "33333333-3333-3333-3333-333333333333"
const APP_ID = "44444444-4444-4444-4444-444444444444"
const OLD_ID = "55555555-5555-5555-5555-555555555555"
const NEW_ID = "66666666-6666-6666-6666-666666666666"

const DRAFT = {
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
  self_reported: false,
  preview: {
    id: OLD_ID,
    channel: "email",
    recipient: "hr@logistica-finta.example",
    subject: "Candidatura: Carrellista turno giornaliero",
    body: "Gentili responsabili, sono un carrellista finto.",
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

async function openCandidature(page: Page, apps: unknown[]) {
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: apps }),
  )
  await page.route("**/api/v1/profiles/*/notifications*", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.goto("/candidature")
}

test("Aggiungi: la candidatura fatta fuori si salva con canale e data", async ({
  page,
}) => {
  const saved: unknown[] = []
  await page.route("**/api/v1/profiles/*/applications/outside", (route) => {
    saved.push(route.request().postDataJSON())
    return route.fulfill({
      json: {
        ...DRAFT,
        status: "inviata",
        channel: "fuori:passaparola",
        self_reported: true,
        sent_at: "2026-11-20T12:00:00Z",
        preview: null,
      },
    })
  })
  await openCandidature(page, [])
  await page.getByRole("button", { name: "Aggiungi", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await expect(dialog.getByRole("tab")).toHaveText([
    "Link",
    "Testo",
    "Foto",
    "Candidatura fatta fuori",
  ])
  const save = dialog.getByRole("button", { name: "Salva la candidatura" })
  await expect(save).toBeDisabled() // campi vuoti: nessun errore, solo il motivo scritto
  await expect(dialog).toContainText("Scrivi almeno l'azienda o la mansione.")
  await dialog.getByLabel("Azienda").fill("Trattoria Finta")
  await dialog.getByRole("radio", { name: "Passaparola" }).click()
  await dialog.getByLabel("Data").fill("2026-11-20")
  await dialog.getByLabel("Nota (facoltativa)").fill("Mi ha segnalato Anna")
  await save.click()
  await expect(page.getByText("Candidatura segnata")).toBeVisible()
  expect(saved).toEqual([
    {
      title: "",
      company: "Trattoria Finta",
      channel: "passaparola",
      day: "2026-11-20",
      note: "Mi ha segnalato Anna",
    },
  ])
})

test("la lettera si modifica prima di «Conferma» e parte l'anteprima salvata", async ({
  page,
}) => {
  const sent: unknown[] = []
  await page.route(`**/api/v1/applications/${APP_ID}/preview`, (route) =>
    route.fulfill({
      json: {
        ...DRAFT,
        preview: {
          ...DRAFT.preview,
          id: NEW_ID,
          ...route.request().postDataJSON(),
        },
      },
    }),
  )
  await page.route(`**/api/v1/applications/${APP_ID}/send`, (route) => {
    sent.push(route.request().postDataJSON())
    return route.fulfill({
      json: { ...DRAFT, status: "inviata", sent_at: "2026-12-06T10:00:00Z" },
    })
  })
  await openCandidature(page, [DRAFT])
  await page.getByRole("button", { name: "Controlla e invia" }).click()
  const dialog = page.getByTestId("anteprima-invio")
  await dialog
    .getByRole("button", { name: "Modifica titolo e lettera" })
    .click()
  await expect(dialog.getByRole("button", { name: "Conferma" })).toBeDisabled()
  await dialog.getByLabel("Oggetto dell'email").fill("Il mio titolo")
  await dialog.getByLabel("Lettera di presentazione").fill("La mia lettera.")
  await dialog.getByRole("button", { name: "Salva le modifiche" }).click()
  await expect(dialog.getByTestId("anteprima-testo")).toContainText(
    "La mia lettera.",
  )
  expect(sent).toEqual([]) // salvare non invia
  await dialog.getByRole("button", { name: "Conferma" }).click()
  await expect.poll(() => sent.length).toBe(1)
  expect(sent[0]).toEqual({ preview_id: NEW_ID })
})

test("Elimina bozza chiede conferma e cancella solo la bozza", async ({
  page,
}) => {
  const deleted: string[] = []
  await page.route(`**/api/v1/applications/${APP_ID}`, (route) => {
    if (route.request().method() === "DELETE") {
      deleted.push(route.request().url())
      return route.fulfill({ json: { message: "Bozza eliminata" } })
    }
    return route.continue()
  })
  await page.route(`**/api/v1/applications/${APP_ID}/events`, (route) =>
    route.fulfill({ json: [] }),
  )
  await openCandidature(page, [DRAFT])
  const detail = page.getByTestId("dettaglio-candidatura")
  await detail.getByRole("button", { name: "Elimina bozza" }).click()
  expect(deleted).toEqual([]) // un clic solo non cancella
  await detail.getByRole("button", { name: "Sì, elimina la bozza" }).click()
  await expect(page.getByText("Bozza eliminata")).toBeVisible()
  expect(deleted).toHaveLength(1)
})
