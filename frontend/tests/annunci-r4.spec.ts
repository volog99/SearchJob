// R4: voto con quadrante negli Annunci, «Salva» con Annulla e «Le mie azioni», contatore nel menu, briciole,
// Statistiche con il rinvio da /risultati. API simulate; il flusso vero di «Le mie azioni» lo prova il test del backend.
import { expect, type Page, test } from "@playwright/test"

const A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
const B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"

function job(id: string, title: string, score: number, status = "nuovo") {
  return {
    job: {
      id,
      profile_id: "p",
      source: "adzuna",
      url: "https://example.com/annuncio",
      status: "pronto",
      data: { title, company: "Ditta Finta", comune: "Bergamo" },
    },
    match: {
      job_id: id,
      profile_id: "p",
      score,
      pros: ["Patentino muletto"],
      gaps: [],
      labels: [],
      requirements: [],
      scam_flags: [],
      excluded_reasons: [],
      status,
    },
    vote: Math.max(1, Math.min(10, Math.floor(score / 10 + 0.5))),
    home_score: score,
  }
}

async function mockPage(page: Page) {
  let list = [job(A, "Magazziniere finto", 86), job(B, "Operaio finto", 40)]
  const actions: Record<string, unknown>[] = []
  const undone: string[] = []
  for (const path of ["sources", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: list }),
  )
  await page.route(`**/api/v1/jobs/${A}/status`, (r) => {
    const body = r.request().postDataJSON()
    list = [job(A, "Magazziniere finto", 86, body.status), list[1]]
    if (body.status === "salvato")
      actions.unshift({
        id: "act1",
        kind: "annuncio_salvato",
        label: "Annuncio salvato: Magazziniere finto",
        created_at: new Date().toISOString(),
        undone: false,
      })
    return r.fulfill({ json: list[0].match })
  })
  await page.route("**/api/v1/profiles/*/user-actions", (r) =>
    r.fulfill({ json: actions }),
  )
  await page.route(
    `**/api/v1/profiles/*/user-actions/saved-jobs/${A}/undo`,
    (r) => {
      undone.push(`job:${A}`) // l'Annulla dell'avviso passa dall'annuncio, non dal titolo
      list = [job(A, "Magazziniere finto", 86, "nuovo"), list[1]]
      actions[0] = { ...actions[0], undone: true }
      return r.fulfill({ json: actions[0] })
    },
  )
  await page.route("**/api/v1/user-actions/act1/undo", (r) => {
    undone.push("act1")
    list = [job(A, "Magazziniere finto", 86, "nuovo"), list[1]]
    actions[0] = { ...actions[0], undone: true }
    return r.fulfill({ json: actions[0] })
  })
  return { undone }
}

test("lista e dettaglio con il voto, separatore e briciole", async ({
  page,
}) => {
  await mockPage(page)
  await page.goto("/annunci")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const rows = page.getByTestId("riga-annuncio")
  await expect(rows).toHaveCount(2)
  await expect(
    rows.first().getByRole("img", { name: "Voto 9 su 10, Ottimo" }),
  ).toBeVisible()
  await expect(page.getByTestId("separatore-soglia")).toHaveText(
    "Sotto il voto 7",
  )
  await expect(page.getByTestId("briciole")).toHaveText("Annunci")
  await rows.first().getByRole("button").first().click()
  await expect(page.getByTestId("briciole")).toContainText("Magazziniere finto")
  const detail = page.getByTestId("dettaglio-annuncio")
  await expect(detail).toContainText("9/10")
  await expect(detail).toContainText("Ottimo · 86 punti")
  await expect(detail).toContainText("Perché 9/10")
})

async function saveFirstJob(page: Page) {
  await page.goto("/annunci")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await page
    .getByTestId("riga-annuncio")
    .first()
    .getByRole("button")
    .first()
    .click()
  await page
    .getByTestId("dettaglio-annuncio")
    .getByRole("button", { name: "Salva", exact: true })
    .click()
  const toast = page.getByText("Annuncio salvato", { exact: true })
  await expect(toast).toBeVisible()
  return toast
}

const salvaButton = (page: Page) =>
  page.getByTestId("dettaglio-annuncio").getByRole("button", {
    name: "Salva",
    exact: true,
  })

test("«Salva» dà un avviso con Annulla che agisce sull'annuncio, non sul titolo", async ({
  page,
}) => {
  const { undone } = await mockPage(page)
  await saveFirstJob(page)
  const undo = page.getByRole("button", { name: "Annulla", exact: true })
  // bersaglio da almeno 24x24 con margine (WCAG 2.2, critico R4)
  const box = await undo.boundingBox()
  expect(box?.height ?? 0).toBeGreaterThanOrEqual(30)
  expect(box?.width ?? 0).toBeGreaterThanOrEqual(30)
  await undo.click()
  await expect.poll(() => undone).toEqual([`job:${A}`])
  await expect(salvaButton(page)).toBeVisible()
})

test("«Le mie azioni» chiude l'avviso: un solo Annulla, quello della riga", async ({
  page,
}) => {
  const { undone } = await mockPage(page)
  const toast = await saveFirstJob(page)
  // la barra di stato dice «Salvato alle …» e il pannello ha la riga con il suo Annulla
  await page.getByRole("button", { name: /^Salvato alle/ }).click()
  const panel = page.getByTestId("le-mie-azioni")
  await expect(panel).toContainText("Annuncio salvato: Magazziniere finto")
  await expect(toast).toHaveCount(0)
  const undo = page.getByRole("button", { name: /^Annulla/ }) // avviso o riga
  await expect(undo).toHaveCount(1)
  await undo.click()
  await expect.poll(() => undone).toEqual(["act1"])
  // si richiude con lo stesso pulsante: Esc chiuderebbe anche il dettaglio dell'annuncio
  await page.getByRole("button", { name: /^Salvato alle/ }).click()
  await expect(panel).toHaveCount(0)
  await expect(salvaButton(page)).toBeVisible()
})

test("contatore Annunci nel menu: solo se il numero c'è", async ({ page }) => {
  await mockPage(page)
  await page.route("**/api/v1/profiles/*/menu-counts", (r) =>
    r.fulfill({ json: { annunci: 3 } }),
  )
  await page.goto("/annunci")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(page.getByTestId("contatore-menu")).toContainText("3")
  await page.unroute("**/api/v1/profiles/*/menu-counts")
  await page.route("**/api/v1/profiles/*/menu-counts", (r) =>
    r.fulfill({ json: { annunci: 0 } }),
  )
  await page.reload()
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(
    page.getByRole("link", { name: "Annunci" }).first(),
  ).toBeVisible()
  await expect(page.getByTestId("contatore-menu")).toHaveCount(0)
})

test("Statistiche: /risultati rinvia e i voti vanno dal 10 all'1", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/insights?*", (r) =>
    r.fulfill({
      json: {
        funnel: {
          inviate: 0,
          risposte: 0,
          positive: 0,
          colloqui: 0,
          offerte: 0,
        },
        groups: [],
        experiments: [],
        vote_distribution: [1, 0, 0, 0, 0, 0, 4, 0, 2, 0],
      },
    }),
  )
  await page.route("**/api/v1/profiles/*/insights/proposals", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.goto("/risultati")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(page).toHaveURL(/\/statistiche$/)
  await expect(
    page.getByRole("heading", { name: "Statistiche", level: 1 }),
  ).toBeVisible()
  const votes = page.getByTestId("voti-annunci").getByRole("listitem")
  await expect(votes).toHaveCount(10)
  await expect(votes.first()).toContainText("10")
  await expect(votes.nth(1)).toContainText("2") // il voto 9 ha due annunci
  await expect(votes.nth(3)).toContainText("4") // il voto 7 ha quattro annunci
  await expect(votes.nth(3)).toContainText("da avviso")
  await expect(votes.nth(4)).not.toContainText("da avviso")
  // «Risultati» da Candidature porta qui: il collegamento di ritorno c'è
  await page.getByRole("link", { name: "Torna alle Candidature" }).click()
  await expect(page).toHaveURL(/\/candidature/)
})

test("Statistiche con profilo senza annunci: messaggio, nessun numero inventato", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/insights?*", (r) =>
    r.fulfill({
      json: {
        funnel: {
          inviate: 0,
          risposte: 0,
          positive: 0,
          colloqui: 0,
          offerte: 0,
        },
        groups: [],
        experiments: [],
      },
    }),
  )
  await page.route("**/api/v1/profiles/*/insights/proposals", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.goto("/statistiche")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(page.getByTestId("voti-vuoti")).toBeVisible()
})

test("ordine «Migliori vicino a casa»", async ({ page }) => {
  await mockPage(page)
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({
      json: [
        { ...job(A, "Lontano ma alto", 86), home_score: 56 },
        { ...job(B, "Vicino", 70), home_score: 70 },
      ],
    }),
  )
  await page.goto("/annunci")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await page.getByLabel("Ordine").selectOption("casa")
  await expect(page.getByTestId("riga-annuncio").first()).toContainText(
    "Vicino",
  )
  await expect(page.getByTestId("nota-casa")).toHaveText(
    "86 − 30 per il tragitto",
  )
})
