// R10(a): panoramica per azienda a due colonne, agenzie, link dalle altre pagine. Le risposte sono finte (dati finti).
import { expect, type Page, test } from "@playwright/test"

type Row = Record<string, unknown>
const row = (o: Row): Row => ({
  key: String(o.name).toLowerCase(),
  aliases: [o.name],
  company_id: null,
  sector: null,
  municipality: null,
  domain: null,
  jobs: [],
  applications: [],
  contacts: [],
  forms: [],
  last_contact: null,
  excluded: false,
  notes: null,
  agency: null,
  ...o,
})
const job = {
  id: "j1",
  title: "Carrellista",
  source: "Greenhouse",
  score: 77,
  posted_at: null,
}
const app = {
  id: "a1",
  title: "Magazziniere",
  status: "inviata",
  sent_at: "2026-11-27T09:00:00Z",
  channel: "email",
}

async function mockOverview(page: Page, rows: () => Row[]) {
  await page.route("**/api/v1/profiles/*/companies/overview", (r) =>
    r.fulfill({ json: rows() }),
  )
}

test("aziende: elenco e scheda affiancati, ordine per ultimo contatto e link alla scheda giusta", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  const rows = [
    row({
      name: "Gardini Distribuzione",
      applications: [app],
      last_contact: "2026-12-02T10:00:00Z",
      municipality: "Casalecchio",
    }),
    row({
      name: "Rossi Logistica",
      jobs: [job],
      aliases: ["Rossi Logistica S.r.l.", "Rossi Logistica"],
      forms: [{ system: "greenhouse", tenant: "rossi" }],
    }),
  ]
  await mockOverview(page, () => rows)
  await page.goto("/aziende")
  const list = page.getByRole("region", { name: "Elenco delle aziende" })
  await list.waitFor()
  await expect(list.getByRole("row", { name: /Gardini/ })).toBeVisible()
  await expect(
    page.getByRole("tab", { name: /Con annunci aperti/ }),
  ).toContainText("1")
  // scelta della riga: la scheda mostra annunci, candidature e il sistema di candidatura
  await list.getByRole("row", { name: /Rossi Logistica/ }).click()
  const card = page.getByRole("complementary", { name: "Azienda selezionata" })
  await expect(
    card.getByRole("heading", { name: "Rossi Logistica" }),
  ).toBeVisible()
  await expect(card.getByText("Carrellista")).toBeVisible()
  await expect(card.getByText("Greenhouse", { exact: true })).toBeVisible()
  await expect(
    card.getByRole("link", { name: "Apri l'annuncio Carrellista" }),
  ).toBeVisible()
  // il link da un'altra pagina porta all'azienda indicata, anche con il nome scritto come nell'annuncio
  await page.goto("/aziende?c=Rossi%20Logistica%20S.r.l.")
  await list.waitFor()
  await expect(
    card.getByRole("heading", { name: "Rossi Logistica" }),
  ).toBeVisible()
  await page.goto("/aziende?c=gardini%20distribuzione")
  await list.waitFor()
  await expect(
    card.getByRole("heading", { name: "Gardini Distribuzione" }),
  ).toBeVisible()
  await expect(
    card.getByRole("link", { name: "Apri la candidatura Magazziniere" }),
  ).toBeVisible()
  // ordine: l'azienda con il contatto più recente per prima
  await page.getByRole("button", { name: "Ordine: nome" }).click()
  await expect(
    page.getByRole("button", { name: "Ordine: ultimo contatto" }),
  ).toBeVisible()
  await expect(list.getByRole("row").nth(1)).toContainText("Gardini")
})

test("aziende: note ed «Escludi dalle ricerche» passano dal server, e «Riporta» le rimette", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  const rows = [row({ name: "Verdi Magazzini", jobs: [job] })]
  const calls: string[] = []
  await mockOverview(page, () => rows)
  await page.route("**/api/v1/profiles/*/companies/ensure", (r) => {
    calls.push("ensure")
    rows[0].company_id = "c-verdi"
    return r.fulfill({ json: { id: "c-verdi", name: "Verdi Magazzini" } })
  })
  await page.route("**/api/v1/companies/c-verdi/notes", (r) => {
    calls.push(`note:${r.request().postDataJSON().notes}`)
    rows[0].notes = r.request().postDataJSON().notes
    return r.fulfill({ json: { id: "c-verdi", notes: rows[0].notes } })
  })
  await page.route("**/api/v1/companies/c-verdi/block", (r) => {
    calls.push(r.request().method())
    rows[0].excluded = r.request().method() === "POST"
    return r.fulfill({ json: { message: "ok" } })
  })
  await page.goto("/aziende")
  const card = page.getByRole("complementary", { name: "Azienda selezionata" })
  const notes = card.getByLabel("Note e cosa hai sentito")
  await notes.fill("Chiamare dopo le 10")
  await notes.blur() // le note si salvano quando si esce dal campo
  await expect.poll(() => calls.length).toBe(2)
  await card.getByRole("button", { name: "Escludi dalle ricerche" }).click()
  await expect(card.getByText("Esclusa", { exact: true })).toBeVisible()
  await card.getByRole("button", { name: "Riporta nelle ricerche" }).click()
  await expect(
    card.getByRole("button", { name: "Escludi dalle ricerche" }),
  ).toBeVisible()
  expect(calls).toEqual([
    "ensure",
    "note:Chiamare dopo le 10",
    "POST",
    "DELETE",
  ])
})

test("agenzie: iscrizione, «Ho chiamato oggi» e richiamo in ritardo", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  const agency = {
    id: "g1",
    company_id: "c-gi",
    enrolled_on: "2026-11-12",
    enrolled_how: "in filiale",
    referent_contact_id: null,
    last_call_on: "2026-11-25",
    recall_every_days: 14,
    next_recall_on: "2026-12-09",
    overdue: true,
    missions: "nessuna finora",
    notes: null,
  }
  const rows = [row({ name: "Gi Group Bologna", company_id: "c-gi", agency })]
  await mockOverview(page, () => rows)
  let called = false
  await page.route("**/api/v1/agencies/g1/called", (r) => {
    called = true
    Object.assign(agency, {
      overdue: false,
      last_call_on: "2026-12-07",
      next_recall_on: "2026-12-21",
    })
    return r.fulfill({ json: agency })
  })
  await page.route("**/api/v1/profiles/*/contacts*", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.goto("/aziende")
  await page.getByRole("tab", { name: /Agenzie/ }).click()
  const box = page.getByRole("region", { name: "Agenzia per il lavoro" })
  await expect(box).toContainText("in ritardo")
  await expect(box).toContainText("nessuna finora")
  await box.getByRole("button", { name: "Ho chiamato oggi" }).click()
  await expect(box).not.toContainText("in ritardo")
  expect(called).toBe(true)
  await box.getByRole("button", { name: "Modifica" }).click()
  await expect(box.getByLabel("Richiama ogni (giorni)")).toHaveValue("14")
  // il referente si sceglie con il Select del progetto, non con un select nativo
  await expect(box.locator("select:not([aria-hidden])")).toHaveCount(0)
  await box.getByRole("combobox", { name: "Referente" }).click()
  await expect(
    page.getByRole("option", { name: "Nessuno per ora" }),
  ).toBeVisible()
})

test("aziende senza nulla: messaggio chiaro, nessun pulsante finto", async ({
  page,
}) => {
  await mockOverview(page, () => [])
  await page.goto("/aziende")
  await page.getByTestId("aziende-vuote").waitFor()
  await expect(page.getByTestId("aziende-vuote")).toContainText(
    "Ancora nessuna azienda",
  )
})

test("aziende sotto 1360 px: il clic su una riga apre la scheda in un pannello, con stato a parole e reputazione", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1100, height: 768 })
  const rows = [
    row({
      name: "Rossi Logistica",
      applications: [{ ...app, status: "anteprima" }],
      forms: [{ system: "greenhouse", tenant: "rossi" }],
    }),
  ]
  await mockOverview(page, () => rows)
  await page.goto("/aziende")
  const list = page.getByRole("region", { name: "Elenco delle aziende" })
  await list.waitFor()
  await expect(page.getByRole("complementary")).toHaveCount(0)
  await list.getByRole("row", { name: /Rossi Logistica/ }).click()
  const card = page.getByRole("dialog").getByRole("complementary", {
    name: "Azienda selezionata",
  })
  await expect(card).toBeVisible()
  // lo stato è a parole, mai il codice del server; nessuna frase su campi «già conosciuti»
  await expect(card.getByText("Bozza", { exact: true })).toBeVisible()
  await expect(card.getByText("anteprima", { exact: true })).toHaveCount(0)
  await expect(card).not.toContainText("li compilo da solo")
  // reputazione: tre link che si aprono sul sito, nessun dato letto
  const reviews = card.getByRole("region", { name: "Reputazione" })
  for (const name of ["Indeed", "Glassdoor", "Google Maps"])
    await expect(reviews.getByRole("link", { name })).toHaveAttribute(
      "href",
      /Rossi%20Logistica/,
    )
  await page.keyboard.press("Escape")
  await expect(card).toBeHidden()
})

test("scheda: «Candidatura spontanea» solo per le aziende con un'email", async ({
  page,
}) => {
  const withMail = "00000000-0000-4000-8000-0000000000c1"
  const without = "00000000-0000-4000-8000-0000000000c2"
  await mockOverview(page, () => [
    row({ name: "Alfa Finta", company_id: withMail }),
    row({ name: "Beta Finta", company_id: without }),
  ])
  const found = (id: string, kind: string) => ({
    company: { id, name: "Finta", found_by: [] },
    excluded: null,
    contacts: [{ kind, value: "lavoro@alfa-finta.example" }],
    score: null,
    summary: "",
  })
  await page.route("**/api/v1/profiles/*/companies", (r) =>
    r.fulfill({
      json: [found(withMail, "email"), found(without, "phone")],
    }),
  )
  const sent: unknown[] = []
  await page.route("**/api/v1/profiles/*/outreach", (r) => {
    if (r.request().method() !== "POST") return r.fulfill({ json: [] })
    sent.push(r.request().postDataJSON())
    return r.fulfill({ json: [{ status: "draft" }] })
  })
  await page.goto("/aziende?c=Alfa%20Finta")
  const card = page.getByRole("complementary", { name: "Azienda selezionata" })
  await card.getByRole("button", { name: "Candidatura spontanea" }).click()
  await expect(
    page.getByText("1 lettera pronta in «Da inviare»."),
  ).toBeVisible()
  await expect
    .poll(() => sent)
    .toEqual([{ company_ids: [withMail], mode: expect.any(String) }])
  await page.goto("/aziende?c=Beta%20Finta")
  await card.getByRole("heading", { name: "Beta Finta" }).waitFor()
  await expect(
    card.getByRole("button", { name: "Candidatura spontanea" }),
  ).toHaveCount(0)
})
