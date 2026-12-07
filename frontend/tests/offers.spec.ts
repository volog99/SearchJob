import { expect, test } from "@playwright/test"

// Confronto offerte (spec Confronto offerte §6): dati simulati, AI finta (risposta della route intercettata).
const APP = {
  job_id: "j",
  recipient: null,
  channel: "email",
  status: "offerta",
  reason: null,
  sent_at: "2026-10-20T08:00:00Z",
  attachments: [],
}
const COL = (id: string, company: string, extra: object) => ({
  application_id: id,
  company,
  title: "Capo turno",
  details: {
    ral: 27000,
    prova_giorni: 60,
    origine: { ral: "manuale" },
    benefit: [],
  },
  ccnl: "CCNL non indicato",
  ccnl_status: null,
  welfare: 0,
  commute: null,
  expired: false,
  ...extra,
})

test("due offerte: confronto, migliore evidenziato, bozza e copia", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({
      json: [
        { ...APP, id: "o1", title: "Capo turno", company: "Orobica Food" },
        { ...APP, id: "o2", title: "Operaio", company: "Brembo Parts" },
      ],
    }),
  )
  // la scheda a destra legge cronologia e note con id finti («o1»): senza queste risposte il server vero dà 422 e
  // compare l'avviso «Impossibile caricare i dati» in basso, sopra il link «Confronta offerte» (clic bloccato)
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/notes/*/links*", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/offers/compare*", (route) =>
    route.fulfill({
      json: {
        columns: [
          COL("o1", "Orobica Food", {
            net_month: 1548,
            net_year: 21672,
            real_net: 1462,
          }),
          COL("o2", "Brembo Parts", {
            net_month: 1479,
            net_year: 20706,
            expired: true,
            details: {
              ral: 25500,
              scadenza_risposta: "2026-11-05",
              origine: {},
            },
          }),
        ],
        best: { net_month: "o1" },
      },
    }),
  )
  await page.route("**/api/v1/applications/o1/offer/draft", (route) =>
    route.fulfill({
      json: {
        text: "Grazie per la proposta. Vi chiederei una revisione dopo sei mesi.",
      },
    }),
  )
  // «Scrivi con l'AI» compare solo con una connessione AI; la bozza si salva con il PUT dell'offerta
  await page.route("**/api/v1/ai/connections", (route) =>
    route.fulfill({ json: [{ id: "k1", provider: "finto" }] }),
  )
  await page.route("**/api/v1/applications/o1/offer", (route) =>
    route.fulfill({ json: { application_id: "o1", origine: {} } }),
  )
  await page.route("**/api/v1/applications/o1/offer/contacts", (route) =>
    route.fulfill({
      json: [{ id: "c1", name: "Laura Finta", email: "hr@ditta-finta.it" }],
    }),
  )
  let mailed: { subject?: string; body?: string } = {}
  await page.route("**/api/v1/contacts/c1/email", (route) => {
    mailed = route.request().postDataJSON()
    return route.fulfill({
      json: { id: "e", contact_id: "c1", kind: "email_inviata" },
    })
  })
  await page.goto("/candidature")
  await page.getByRole("link", { name: "Confronta offerte (2)" }).click()
  await expect(
    page.getByRole("heading", { name: "Confronto offerte", level: 1 }),
  ).toBeVisible()
  await expect(page.locator("[data-best]")).toContainText("1548 €")
  await expect(page.getByText(/scaduta il 0?5\/11\/2026/)).toBeVisible()
  await expect(page.getByText("inserito da te").first()).toBeVisible()
  await page.getByRole("button", { name: "Prepara risposta" }).first().click()
  await page.getByRole("button", { name: "Scrivi con l'AI" }).click()
  await expect(page.getByLabel("La tua risposta")).toHaveValue(
    /revisione dopo sei mesi/,
  )
  await expect(page.getByLabel("A", { exact: true })).toContainText(
    "Laura Finta",
  )
  await page.getByRole("button", { name: "Scrivi email" }).click()
  await expect(page.getByRole("button", { name: "Inviata" })).toBeVisible()
  expect(mailed.body).toContain("revisione dopo sei mesi")
  expect(mailed.subject).toContain("Orobica Food")
})

test("tragitto non ancora salvato: la pagina chiede il calcolo", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({
      json: [{ ...APP, id: "o1", title: "Capo turno", company: "Ditta Finta" }],
    }),
  )
  // la scheda a destra legge cronologia e note con id finti («o1»): senza queste risposte il server vero dà 422 e
  // compare l'avviso «Impossibile caricare i dati» in basso, sopra il link «Confronta offerte» (clic bloccato)
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/notes/*/links*", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/offers/compare*", (route) =>
    route.fulfill({
      json: {
        columns: [
          COL("o1", "Ditta Finta", {
            commute:
              route.request().method() === "GET"
                ? { pending: true }
                : { minutes: 25, km: 18, estimate: false, remote: false },
          }),
        ],
        best: {},
      },
    }),
  )
  await page.goto("/offerte?ids=o1")
  await page.getByTestId("scheda-offerta").first().waitFor()
  await expect(page.getByText("25 min · 18 km")).toBeVisible()
})
