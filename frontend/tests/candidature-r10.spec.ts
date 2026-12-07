// R10 Candidature: copia dell'annuncio (F26), «Chi conosco qui», conferma dalla posta (F24). API simulate, dati finti.
import { expect, type Page, test } from "@playwright/test"

test.use({ viewport: { width: 1366, height: 768 } })

const BASE = {
  job_id: "j1",
  title: "Magazziniere",
  company: "Ditta Finta",
  location: "Bologna",
  recipient: "hr@ditta-finta.example",
  channel: "email",
  reason: null,
  sent_at: "2026-11-03T08:00:00Z",
  created_at: "2026-11-02T08:00:00Z",
  attachments: ["CV_finto.pdf"],
  followup_draft: null,
  followup_sent_at: null,
  interview_at: null,
  interview_location: null,
  status_manual: false,
  kind: "job",
  self_reported: false,
}

async function mock(
  page: Page,
  app: Record<string, unknown>,
  events: unknown[] = [],
  posting: unknown = {
    title: "Magazziniere",
    company: "Ditta Finta",
    url: "https://esempio.example/lavoro/1",
    text: "Carico e scarico merci.",
    requirements: ["Patentino carrelli"],
    saved_at: "2026-11-02T08:00:00Z",
  },
) {
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [app] }),
  )
  await page.route("**/api/v1/profiles/*/notifications*", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: events }),
  )
  await page.route("**/api/v1/applications/*/posting", (route) =>
    route.fulfill({ json: posting }),
  )
  await page.route("**/api/v1/profiles/*/jobs/*/known-contacts", (route) =>
    route.fulfill({
      json: [
        {
          id: "k1",
          title: "Anna Finta",
          role: "Responsabile magazzino",
          email: "anna@ditta-finta.example",
          tie_strength: "forte",
          last_contact: null,
        },
      ],
    }),
  )
}

test("copia dell'annuncio e «Chi conosco qui» nel dettaglio", async ({
  page,
}) => {
  await mock(page, { ...BASE, id: "a1", status: "inviata" })
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(detail).toContainText("Chi conosco in questa azienda")
  await expect(detail).toContainText("Anna Finta")
  const copy = page.getByTestId("copia-annuncio")
  await copy.getByText("Copia dell'annuncio").click()
  await expect(copy).toContainText("Carico e scarico merci.")
  await expect(copy).toContainText("Patentino carrelli")
  await expect(copy).toContainText("Come era il")
  await expect(
    copy.getByRole("button", { name: "Copia il testo" }),
  ).toBeVisible()
})

test("annuncio senza testo salvato: lo dice e non finge", async ({ page }) => {
  await mock(page, { ...BASE, id: "a2", status: "inviata" }, [], {
    title: "Magazziniere",
    company: "Ditta Finta",
    url: null,
    text: null,
    requirements: [],
    saved_at: null,
  })
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const copy = page.getByTestId("copia-annuncio")
  await copy.getByText("Copia dell'annuncio").click()
  await expect(copy).toContainText("non è stato salvato il testo")
})

test("segnata da te: in attesa della posta, poi confermata", async ({
  page,
}) => {
  const outside = {
    ...BASE,
    id: "a3",
    status: "inviata",
    channel: "fuori:passaparola",
    self_reported: true,
  }
  await mock(page, outside)
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(detail).toContainText("segnata da te")
  await expect(detail).toContainText("Si chiude da sola")
  await expect(page.getByTestId("copia-annuncio")).toHaveCount(0)
  await page.unrouteAll({ behavior: "ignoreErrors" })
  await mock(page, outside, [
    {
      id: "e1",
      kind: "conferma_da_posta",
      detail: "L'azienda ha risposto",
      screenshot: false,
      created_at: "2026-11-10T09:00:00Z",
    },
  ])
  await page.reload()
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(page.getByTestId("dettaglio-candidatura")).toContainText(
    "Confermata dalla posta il",
  )
})

const STOPPED = [
  {
    id: "e9",
    kind: "sollecito_non_riuscito",
    detail: "Invio non riuscito: casella piena",
    screenshot: false,
    created_at: "2026-11-10T09:00:00Z",
  },
]

test("sollecito fermato con bozza: «Correggi e invia» porta al testo, azione primaria in testata", async ({
  page,
}) => {
  await mock(
    page,
    { ...BASE, id: "a4", status: "inviata", followup_draft: "Buongiorno." },
    STOPPED,
  )
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(
    detail.getByRole("button", { name: "Rivedi il sollecito" }),
  ).toBeVisible()
  await detail.getByRole("button", { name: "Correggi e invia" }).click()
  await expect(page.getByLabel("Testo del sollecito")).toBeFocused()
})

test("sollecito fermato senza bozza: niente pulsante morto", async ({
  page,
}) => {
  await mock(page, { ...BASE, id: "a5", status: "inviata" }, STOPPED)
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(detail).toContainText("Sollecito fermato")
  await expect(
    detail.getByRole("button", { name: "Correggi e invia" }),
  ).toHaveCount(0)
  await expect(
    detail.getByRole("button", { name: "Rivedi il sollecito" }),
  ).toHaveCount(0)
})

test("copia negli appunti che fallisce: dice l'errore, non conferma", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: () => Promise.reject(new Error("negato")) },
      configurable: true,
    })
  })
  await mock(page, { ...BASE, id: "a6", status: "inviata" })
  await page.goto("/candidature")
  const copy = page.getByTestId("copia-annuncio")
  await copy.getByText("Copia dell'annuncio").click()
  await copy.getByRole("button", { name: "Copia il testo" }).click()
  await expect(page.getByText("Non sono riuscito a copiare")).toBeVisible()
  await expect(page.getByText("Testo dell'annuncio copiato")).toHaveCount(0)
})

test("azienda e contatto sono link; la gestione sta in vista a 1366x768 e si ripiega", async ({
  page,
}) => {
  await mock(page, {
    ...BASE,
    id: "a7",
    status: "inviata",
    recipient: "anna@ditta-finta.example",
  })
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(
    detail.getByRole("link", { name: "Ditta Finta" }),
  ).toHaveAttribute("href", /aziende.*c=Ditta/)
  await expect(
    detail.getByRole("link", { name: /anna@ditta-finta/ }),
  ).toHaveAttribute("href", /contatti.*c=k1/)
  const gestione = page.getByTestId("gestione-candidatura")
  const box = await gestione.locator("summary").boundingBox()
  expect(box && box.y + box.height).toBeLessThanOrEqual(768)
  await expect(gestione.getByRole("combobox", { name: "Stato" })).toBeHidden()
  await gestione.locator("summary").click()
  await expect(gestione.getByRole("combobox", { name: "Stato" })).toBeVisible()
})

test("gestione con bozza del sollecito aperta e sollecito fermato: il riquadro resta entro 768 px", async ({
  page,
}) => {
  await mock(
    page,
    {
      ...BASE,
      id: "a8",
      status: "inviata",
      followup_draft: "Buongiorno, ho inviato la candidatura il 3 novembre.",
    },
    STOPPED,
  )
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(page.getByLabel("Testo del sollecito")).toBeVisible()
  await expect(detail).toContainText("Sollecito fermato")
  const summary = page.getByTestId("gestione-candidatura").locator("summary")
  const box = await summary.boundingBox()
  expect(box && box.y + box.height).toBeLessThanOrEqual(768)
})

test("«Apri il CV inviato» legge il CV com'è partito, solo per le candidature che lo hanno", async ({
  page,
}) => {
  await mock(page, { ...BASE, id: "a9", status: "inviata", has_cv: true })
  await page.route("**/api/v1/applications/a9/cv", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/pdf",
      body: "%PDF-1.4 finto",
    }),
  )
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  const asked = page.waitForRequest("**/api/v1/applications/a9/cv")
  await detail.getByRole("button", { name: "Apri il CV inviato" }).click()
  await asked
})

test("senza CV salvato (candidatura più vecchia) il pulsante non c'è", async ({
  page,
}) => {
  await mock(page, { ...BASE, id: "a10", status: "inviata", has_cv: false })
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(
    page.getByRole("button", { name: "Apri il CV inviato" }),
  ).toHaveCount(0)
})

test("durata del colloquio: si salva con il colloquio, vuota = non nota, fuori da 5-600 blocca il pulsante", async ({
  page,
}) => {
  await mock(page, { ...BASE, id: "a11", status: "inviata" })
  let body: Record<string, unknown> | null = null
  await page.route("**/api/v1/applications/a11/interview", (route) => {
    body = route.request().postDataJSON()
    return route.fulfill({
      json: { ...BASE, id: "a11", status: "colloquio", interview_minutes: 45 },
    })
  })
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const gestione = page.getByTestId("gestione-candidatura")
  await gestione.locator("summary").click()
  await gestione.getByLabel("Data del colloquio").fill("2099-12-10")
  await gestione.getByLabel("Ora", { exact: true }).fill("10:00")
  const save = gestione.getByRole("button", { name: "Salva colloquio" })
  await gestione.getByLabel("Durata (minuti)").fill("2")
  await expect(save).toBeDisabled()
  await expect(gestione.getByRole("alert")).toContainText("da 5 a 600 minuti")
  await gestione.getByLabel("Durata (minuti)").fill("45")
  await expect(save).toBeEnabled()
  await save.click()
  await expect.poll(() => body?.minutes).toBe(45)
  await gestione.getByLabel("Durata (minuti)").fill("")
  await save.click()
  await expect.poll(() => body?.minutes).toBeNull()
})
