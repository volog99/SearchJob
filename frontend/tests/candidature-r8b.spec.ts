// R8b: Candidature a due colonne (linguette, riga scelta con la tastiera, niente scroll della pagina a 1366×768),
// pagina del colloquio (tipo, esito) e dell'offerta (email da aprire, mai inviata dall'app). API simulate: nessuna
// email esce, nessun dato vero.
import { expect, type Page, test } from "@playwright/test"

test.use({ viewport: { width: 1366, height: 768 } })

const BASE = {
  job_id: "j",
  company: "Ditta Finta",
  location: "Bologna",
  recipient: "hr@ditta-finta.example",
  channel: "email",
  reason: null,
  sent_at: "2026-11-03T08:00:00Z",
  attachments: ["CV_finto.pdf"],
  followup_draft: null,
  followup_sent_at: null,
  interview_at: null,
  interview_location: null,
  status_manual: false,
  kind: "job",
  self_reported: false,
}

const APPS = [
  { ...BASE, id: "c1", title: "Carrellista uno", status: "inviata" },
  {
    ...BASE,
    id: "c2",
    title: "Magazziniere due",
    status: "colloquio",
    interview_at: "2099-12-10T08:30:00Z",
    interview_location: "Sede finta",
  },
  { ...BASE, id: "c3", title: "Commesso tre", status: "offerta" },
  { ...BASE, id: "c4", title: "Operaio quattro", status: "rifiutata" },
  { ...BASE, id: "c5", title: "Cuoco cinque", status: "inviata" },
  { ...BASE, id: "c6", title: "Barista sei", status: "inviata" },
  { ...BASE, id: "c7", title: "Autista sette", status: "inviata" },
  { ...BASE, id: "c8", title: "Cassiere otto", status: "inviata" },
  { ...BASE, id: "c9", title: "Idraulico nove", status: "inviata" },
]

async function mock(page: Page, apps: unknown[] = APPS) {
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: apps }),
  )
  await page.route("**/api/v1/profiles/*/notifications*", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/applications/*/interview/prep", (route) =>
    route.fulfill({ json: null }),
  )
  await page.route("**/api/v1/applications/*/debrief", (route) =>
    route.fulfill({ json: [] }),
  )
}

test("due colonne: linguette con contatore, riga scelta con le frecce, la pagina non scorre", async ({
  page,
}) => {
  await mock(page)
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const tabs = page.getByRole("tablist", { name: "Quali candidature" })
  await expect(tabs.getByRole("tab")).toHaveText([
    "Tutte 9",
    "Da fare entro domani 1",
    "In attesa di risposta 7",
    "Chiuse 1",
  ])
  // la prima è già scelta a destra; a 1366×768 la pagina intera non scorre e si vedono almeno 7 righe
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(detail).toContainText("Carrellista uno")
  const scroll = await page.evaluate(() => ({
    page: document.documentElement.scrollHeight - window.innerHeight,
  }))
  expect(scroll.page).toBeLessThanOrEqual(0)
  const list = page.getByTestId("vista-elenco")
  const box = await list.boundingBox()
  let visible = 0
  for (const row of await list.locator("tbody tr").all()) {
    const b = await row.boundingBox()
    if (b && box && b.y + b.height <= box.y + box.height + 1) visible++
  }
  expect(visible).toBeGreaterThanOrEqual(7)

  // le frecce passano alla riga dopo e il dettaglio la segue; l'indirizzo ricorda la scelta
  await page
    .getByRole("button", { name: "Carrellista uno", exact: true })
    .focus()
  await page.keyboard.press("ArrowDown")
  await expect(detail).toContainText("Magazziniere due")
  await expect(page).toHaveURL(/app=c2/)
  await page.getByRole("row", { name: /Commesso tre/ }).click()
  await expect(detail).toContainText("Commesso tre")

  // la linguetta filtra e resta scelta cambiando riga
  await tabs.getByRole("tab", { name: /Chiuse/ }).click()
  await expect(page).toHaveURL(/filtro=chiuse/)
  await expect(
    page.getByTestId("vista-elenco").locator("tbody tr"),
  ).toHaveCount(1)
  await expect(detail).toContainText("Operaio quattro")
})

test("elenco vuoto: «Nessuna candidatura» con «Aggiungi una candidatura» e «Vai agli annunci»", async ({
  page,
}) => {
  await mock(page, [])
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const empty = page.getByTestId("vuoto")
  await expect(empty).toContainText("Nessuna candidatura")
  await expect(
    empty.getByRole("button", { name: "Aggiungi una candidatura" }),
  ).toBeVisible()
  await empty.getByRole("link", { name: "Vai agli annunci" }).click()
  await expect(page).toHaveURL(/\/annunci/)
})

test("errore di caricamento: «Riprova» ricarica l'elenco", async ({ page }) => {
  let calls = 0
  await page.route("**/api/v1/profiles/*/applications", (route) => {
    calls++
    return calls === 1
      ? route.fulfill({ status: 500, json: { detail: "Errore finto" } })
      : route.fulfill({ json: APPS })
  })
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await page.getByRole("button", { name: "Riprova" }).click()
  await expect(page.getByTestId("dettaglio-candidatura")).toContainText(
    "Carrellista uno",
  )
})

test("colloquio: il tipo e l'esito si salvano nella candidatura", async ({
  page,
}) => {
  await mock(page)
  const saved: Record<string, unknown>[] = []
  await page.route("**/api/v1/applications/c2/interview/details", (route) => {
    const body = route.request().postDataJSON()
    saved.push(body)
    return route.fulfill({
      json: {
        ...APPS[1],
        interview_kind: body.kind ?? null,
        interview_outcome: body.outcome ?? null,
      },
    })
  })
  await page.goto("/candidatura/colloquio/c2")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(
    page.getByRole("heading", { name: "Colloquio con Ditta Finta", level: 1 }),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Aggiungi al calendario" }),
  ).toBeEnabled()
  await page.getByRole("radio", { name: "Tecnico o pratico" }).click()
  await expect.poll(() => saved[0]).toMatchObject({ kind: "tecnico" })
  await page.getByRole("radio", { name: "Bene" }).click()
  await expect.poll(() => saved.at(-1)).toMatchObject({ outcome: "bene" })
  await page.getByLabel("Note sul colloquio").fill("Domande sul carrello")
  await page.getByRole("button", { name: "Salva nella candidatura" }).click()
  await expect
    .poll(() => saved.at(-1))
    .toMatchObject({ notes: "Domande sul carrello" })
})

test("colloquio che non esiste: si dice e si torna all'elenco", async ({
  page,
}) => {
  await mock(page)
  await page.goto("/candidatura/colloquio/non-esiste")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(page.getByText("Il colloquio non si trova più.")).toBeVisible()
  await page.getByRole("link", { name: "Torna alle Candidature" }).click()
  await expect(page).toHaveURL(/\/candidature$/)
})

test("offerta: la risposta si apre come email pronta e nulla parte dall'app", async ({
  page,
}) => {
  await mock(page)
  const outgoing: string[] = []
  page.on("request", (r) => {
    if (r.method() === "POST" && /email|send|mail/.test(r.url()))
      outgoing.push(r.url())
  })
  await page.route("**/api/v1/profiles/*/offers/compare*", (route) =>
    route.fulfill({
      json: {
        columns: [
          {
            application_id: "c3",
            company: "Ditta Finta",
            title: "Commesso tre",
            details: { ral: 21000, benefit: [] },
            net_month: 1400,
            ccnl: "CCNL non indicato",
            ccnl_status: null,
            commute: null,
          },
        ],
        best: {},
      },
    }),
  )
  await page.route("**/api/v1/applications/c3/offer/market", (route) =>
    route.fulfill({
      json: {
        count: 2,
        days: 60,
        radius_km: 30,
        enough: false,
        offer_net: 1400,
        note: "",
      },
    }),
  )
  await page.goto("/candidatura/offerta/c3")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(
    page.getByRole("heading", { name: "Offerta di Ditta Finta", level: 1 }),
  ).toBeVisible()
  await expect(
    page.getByText("non bastano per un confronto serio"),
  ).toBeVisible()
  await page.getByRole("radio", { name: "Vorrei trattare" }).click()
  const open = page.getByRole("link", { name: "Apri l'email pronta" })
  await expect(open).toHaveAttribute(
    "href",
    /^mailto:hr%40ditta-finta\.example\?subject=/,
  )
  expect(outgoing).toEqual([]) // SearchJob non invia: l'email la apre il programma di posta
})

test("/offerte senza una scelta rinvia all'elenco delle Candidature", async ({
  page,
}) => {
  await mock(page)
  await page.goto("/offerte")
  await page.waitForURL(/\/candidature$/)
})
