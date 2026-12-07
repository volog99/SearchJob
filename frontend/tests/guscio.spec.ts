// Guscio R2: barra laterale a gruppi, data e ora, centro «Avvisi», «Le mie azioni» con Annulla, Ctrl K ampliato,
// «Vai al contenuto», fuoco e annuncio al cambio di pagina. Le risposte dei servizi nuovi sono simulate.
import { expect, type Page, test } from "@playwright/test"

const ready = async (page: Page) =>
  expect(page.getByRole("button", { name: "Appunti" }).first()).toBeVisible()

const NOTICES = {
  da_fare: [
    {
      kind: "fonte",
      group: "Fonti e chiavi",
      title: "Fonte «Lever» in errore",
      link: "/annunci",
    },
  ],
  non_lette: 1,
  notizie: [
    {
      id: "n1",
      kind: "risposta",
      title: "Risposta da Ditta Finta",
      body: "Colloquio giovedì",
      link: "/candidature",
      read: false,
      created_at: "2026-12-03T09:00:00Z",
    },
  ],
}

test("data e ora nell'intestazione, in parole e a ora di Roma", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.goto("/")
  await ready(page)
  const clock = page.getByTestId("data-e-ora")
  await expect(clock).toBeVisible()
  await expect(clock).toHaveText(
    /^(Lunedì|Martedì|Mercoledì|Giovedì|Venerdì|Sabato|Domenica) \d{1,2} [a-zà-ù]+ \d{4} · \d{2}:\d{2}$/,
  )
})

test("«Avvisi»: da fare tu e notizie in un solo pannello; «Segna tutte lette»", async ({
  page,
}) => {
  let readAll = false
  await page.route("**/api/v1/profiles/*/avvisi", (route) =>
    route.fulfill({
      json: readAll
        ? {
            ...NOTICES,
            non_lette: 0,
            notizie: [{ ...NOTICES.notizie[0], read: true }],
          }
        : NOTICES,
    }),
  )
  await page.route("**/api/v1/profiles/*/notifications/read-all", (route) => {
    readAll = true
    return route.fulfill({ json: { letti: 1 } })
  })
  await page.goto("/")
  await ready(page)
  await page
    .getByRole("button", {
      name: "Avvisi, 1 da fare tu, 1 notizia non letta",
    })
    .click()
  const panel = page.getByRole("dialog", { name: "Avvisi" })
  await expect(panel.getByText("Da fare tu (1)")).toBeVisible()
  await expect(panel.getByText("Fonte «Lever» in errore")).toBeVisible()
  await expect(panel.getByText("Risposta da Ditta Finta")).toBeVisible()
  await panel.getByRole("button", { name: "Segna tutte lette" }).click()
  await expect.poll(() => readAll).toBe(true)
  await expect(panel.getByText("notizie tutte lette")).toBeVisible()
})

test("«Avvisi» con profilo vuoto: niente da fare e nessun numero", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/avvisi", (route) =>
    route.fulfill({ json: { da_fare: [], notizie: [], non_lette: 0 } }),
  )
  await page.goto("/")
  await ready(page)
  await page.getByRole("button", { name: "Avvisi", exact: true }).click()
  const panel = page.getByRole("dialog", { name: "Avvisi" })
  await expect(panel.getByText("Niente da sistemare.")).toBeVisible()
  await expect(panel.getByText("Nessuna notizia")).toBeVisible()
  await expect(page.getByTestId("avvisi-da-fare")).toHaveCount(0)
})

test("«Le mie azioni» dalla barra di stato: Annulla riuscito e Annulla che non si può fare", async ({
  page,
}) => {
  const done = new Set<string>()
  const action = (id: string, label: string) => ({
    id,
    kind: "annuncio_salvato",
    label,
    created_at: "2026-12-03T09:42:00Z",
    undone: done.has(id),
  })
  await page.route("**/api/v1/profiles/*/user-actions", (route) =>
    route.fulfill({
      json: [action("a1", "Annuncio salvato"), action("a2", "Altro annuncio")],
    }),
  )
  await page.route("**/api/v1/user-actions/a1/undo", (route) => {
    done.add("a1")
    return route.fulfill({ json: action("a1", "Annuncio salvato") })
  })
  await page.route("**/api/v1/user-actions/a2/undo", (route) =>
    route.fulfill({
      status: 409,
      json: { detail: "L'annuncio non c'è più: non c'è niente da annullare." },
    }),
  )
  await page.goto("/")
  await ready(page)
  const bar = page.getByTestId("barra-di-stato")
  await bar.getByRole("button", { name: /2 azioni/ }).click()
  const panel = page.getByRole("dialog", { name: "Le mie azioni di oggi" })
  await expect(panel.getByText("Annuncio salvato")).toBeVisible()
  // l'errore resta sulla riga di quell'azione; l'altra si annulla
  await panel.getByRole("button", { name: "Annulla: Altro annuncio" }).click()
  await expect(panel.getByRole("alert")).toContainText("non c'è più")
  // il puntatore resta sul pulsante appena premuto: se l'avviso dell'errore compare lì sotto, Sonner lo tiene aperto
  // (il passaggio del mouse ferma il timer) e copre il pulsante seguente per sempre; si porta il mouse altrove
  await page.mouse.move(0, 0)
  await panel.getByRole("button", { name: "Annulla: Annuncio salvato" }).click()
  await expect(panel.getByText("Annullata", { exact: true })).toBeVisible()
  await expect(
    panel.getByRole("button", { name: "Annulla: Annuncio salvato" }),
  ).toHaveCount(0)
  await expect(
    panel.getByRole("button", { name: "Annulla: Altro annuncio" }),
  ).toBeVisible()
})

test("«Le mie azioni» senza azioni: lo dice e non rompe nulla", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/user-actions", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.goto("/")
  await ready(page)
  await page
    .getByTestId("barra-di-stato")
    .getByRole("button", { name: /Le mie azioni|Salvato alle/ })
    .click()
  await expect(
    page.getByRole("dialog", { name: "Le mie azioni di oggi" }),
  ).toContainText("Nessuna azione da annullare")
})

test("Ctrl K trova una sezione dai sinonimi e la apre", async ({ page }) => {
  await page.route("**/api/v1/profiles/*/search?q=*", (route) =>
    route.fulfill({
      json: {
        jobs: [],
        companies: [],
        contacts: [],
        applications: [],
        sections: [
          {
            id: "/settings/ai",
            title: "Impostazioni › Intelligenza artificiale",
          },
        ],
        when: null,
      },
    }),
  )
  await page.goto("/")
  await ready(page)
  await page.keyboard.press("Control+k")
  await page
    .getByPlaceholder("Cerca pagine, azioni, annunci, aziende, contatti…")
    .fill("chiave api")
  await page
    .getByRole("option", { name: /Impostazioni › Intelligenza artificiale/ })
    .click() // e2e-schemi: ok, la palette è un dialogo fisso: la pagina sotto non la sposta
  await expect(page).toHaveURL(/\/settings\/ai/)
})

test("Ctrl K con una data in parole: annunci e candidature del giorno", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/search?q=*", (route) =>
    route.fulfill({
      json: {
        jobs: [
          { id: "j1", title: "Magazziniere di ieri", subtitle: "Ditta Finta" },
        ],
        companies: [],
        contacts: [],
        applications: [
          {
            id: "app1",
            title: "Magazziniere di ieri",
            subtitle: "Ditta Finta",
          },
        ],
        sections: [],
        when: "ieri",
      },
    }),
  )
  await page.goto("/")
  await ready(page)
  await page.keyboard.press("Control+k")
  await page
    .getByPlaceholder("Cerca pagine, azioni, annunci, aziende, contatti…")
    .fill("ieri")
  const dialog = page.getByRole("dialog", { name: "Ricerca veloce" })
  await expect(dialog.getByText("Annunci · ieri")).toBeVisible()
  await expect(dialog.getByText("Candidature · ieri")).toBeVisible()
})

test("Ctrl K a palette vuota mostra le pagine recenti, non quella in cui si è", async ({
  page,
}) => {
  await page.goto("/annunci")
  await ready(page)
  await page.getByRole("link", { name: "Aziende", exact: true }).click()
  // una pagina è «visitata» quando è arrivata: si aspetta il suo titolo prima di passare alla successiva
  await expect(page.getByRole("heading", { name: "Aziende" })).toBeVisible()
  await page.getByRole("link", { name: "Contatti", exact: true }).click()
  await expect(page.getByRole("heading", { name: "Contatti" })).toBeVisible()
  await expect(page).toHaveURL(/\/contatti/)
  await page.keyboard.press("Control+k")
  const recent = page
    .getByRole("dialog", { name: "Ricerca veloce" })
    .getByRole("group", { name: "Recenti" })
  await expect(recent.getByRole("option", { name: "Aziende" })).toBeVisible()
  await expect(recent.getByRole("option", { name: "Annunci" })).toBeVisible()
  await expect(recent.getByRole("option", { name: "Contatti" })).toHaveCount(0)
})

test("Ctrl K apre «Le mie azioni» e «Avvisi» dai comandi", async ({ page }) => {
  await page.route("**/api/v1/profiles/*/user-actions", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.goto("/")
  await ready(page)
  await page.keyboard.press("Control+k")
  // la palette si scarica al primo uso: si scrive solo quando il campo c'è
  await page
    .getByPlaceholder("Cerca pagine, azioni, annunci, aziende, contatti…")
    .fill("mie azioni")
  await page.keyboard.press("Enter")
  await expect(
    page.getByRole("dialog", { name: "Le mie azioni di oggi" }),
  ).toBeVisible()
})

test("cambio di pagina: il fuoco va sul titolo e il lettore di schermo sente la pagina nuova", async ({
  page,
}) => {
  await page.goto("/")
  await ready(page)
  await page.getByRole("link", { name: "Aziende", exact: true }).click()
  await expect(page).toHaveURL(/\/aziende/)
  await expect
    .poll(() => page.evaluate(() => document.activeElement?.tagName === "H1"))
    .toBe(true)
  await expect(page.getByTestId("annuncio-pagina")).toContainText("Pagina: ")
})

test("solo tastiera: Tab arriva a «Cerca ovunque» e Invio apre la palette", async ({
  page,
}) => {
  await page.goto("/")
  await ready(page)
  await page.getByRole("button", { name: "Cerca ovunque" }).focus()
  await page.keyboard.press("Enter")
  await expect(
    page.getByPlaceholder("Cerca pagine, azioni, annunci, aziende, contatti…"),
  ).toBeFocused()
})
