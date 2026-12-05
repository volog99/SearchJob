import { expect, type Page, test } from "@playwright/test"

// Mappa degli annunci (spec connettori e carriera §2.7): API e tessere OpenStreetMap simulate, nessuna rete vera.
const uid = (n: number) => `${n}${n}${n}${n}0000-0000-4000-8000-00000000000${n}`
const ids = { a: uid(1), b: uid(2), c: uid(3), remoto: uid(4) }

const job = (id: string, title: string, data: Record<string, unknown>) => ({
  job: {
    id,
    profile_id: "p",
    source: "manuale",
    status: "pronto",
    data: { title, company: "Ditta Finta", ...data },
  },
  match: null,
})

// PNG trasparente 1×1: la tessera finta
const TILE = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
  "base64",
)

async function mockMap(page: Page) {
  const tiles: string[] = []
  await page.route("https://tile.openstreetmap.org/**", (r) => {
    tiles.push(r.request().url())
    return r.fulfill({ body: TILE, contentType: "image/png" })
  })
  for (const path of ["sources", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({
      json: [
        job(ids.a, "Saldatore finto", { comune: "Brescia" }),
        job(ids.b, "Magazziniere finto", { comune: "Bergamo" }),
        job(ids.c, "Mulettista finto", { comune: "Bergamo" }),
        job(ids.remoto, "Sviluppatore finto", { remote: true }),
      ],
    }),
  )
  await page.route("**/api/v1/profiles/*/map", (r) =>
    r.fulfill({
      json: {
        jobs: [
          { id: ids.a, lat: 45.54, lon: 10.22, place: "Brescia", minutes: 25 },
          { id: ids.b, lat: 45.69, lon: 9.67, place: "Bergamo", minutes: 40 },
          { id: ids.c, lat: 45.69, lon: 9.67, place: "Bergamo", minutes: 40 },
        ],
        companies: [
          {
            id: uid(5),
            lat: 45.47,
            lon: 9.19,
            place: "Milano",
            minutes: null,
            name: "Officina Finta",
          },
        ],
      },
    }),
  )
  return tiles
}

test("mappa: punti colorati per tragitto, clic → scheda, tessere senza dati del profilo", async ({
  page,
}) => {
  const tiles = await mockMap(page)
  // conta i passaggi animati: mentre durano il browser non consegna i clic
  await page.addInitScript(() => {
    const w = window as unknown as { transitions: number }
    w.transitions = 0
    const start = document.startViewTransition.bind(document)
    document.startViewTransition = (arg) => {
      w.transitions++
      return start(arg)
    }
  })
  const transitions = () =>
    page.evaluate(
      () => (window as unknown as { transitions: number }).transitions,
    )
  await page.goto("/annunci")
  const mapButton = page.getByRole("button", { name: "Mappa", exact: true })
  await mapButton.waitFor()
  await mapButton.click()

  const map = page.getByRole("region", { name: "Mappa degli annunci" })
  await expect(map).toContainText("3 annunci sulla mappa")
  await expect(map).toContainText("1 senza posizione")
  await expect(map.getByRole("list", { name: "Legenda" })).toContainText(
    "entro 30 min",
  )
  await expect(map).toContainText("OpenStreetMap")
  const transitionsBefore = await transitions()

  // un annuncio nel comune → si apre la sua scheda
  await map.getByRole("button", { name: /^Brescia: Saldatore finto/ }).click()
  await expect(page.getByTestId("dettaglio-annuncio")).toContainText(
    "Saldatore finto",
  )
  // il punto scelto lo dice anche a chi usa un lettore di schermo
  await expect(
    map.getByRole("button", { name: /^Brescia: Saldatore finto/ }),
  ).toHaveAttribute("aria-pressed", "true")
  await expect(
    map.getByRole("button", { name: /^Brescia: Saldatore finto/ }),
  ).toHaveAccessibleName(/selezionato$/)

  // due annunci nello stesso comune → elenco sotto la mappa
  await map.getByRole("button", { name: /^Bergamo: 2 annunci/ }).click()
  await map.getByRole("button", { name: /Mulettista finto/ }).click()
  await expect(page.getByTestId("dettaglio-annuncio")).toContainText(
    "Mulettista finto",
  )
  // scegliere un annuncio cambia solo l'URL: nessun passaggio animato che si mangi il clic dopo
  await expect(page).toHaveURL(new RegExp(`annuncio=${ids.c}`))
  expect(await transitions()).toBe(transitionsBefore)

  // azienda: nome, comune e collegamento alla pagina Aziende
  await map.getByRole("button", { name: /^Azienda Officina Finta/ }).click()
  await expect(map.getByRole("link", { name: "Apri Aziende" })).toBeVisible()
  await map.getByLabel("Mostra le aziende").click()
  await expect(map.getByLabel("Mostra le aziende")).not.toBeChecked()
  await expect(
    map.getByRole("button", { name: /^Azienda Officina Finta/ }),
  ).toHaveCount(0)

  // tessere: solo zoom e coordinate della zona, nessun dato del profilo nell'indirizzo
  await expect.poll(() => tiles.length).toBeGreaterThan(0)
  for (const url of tiles)
    expect(url).toMatch(
      /^https:\/\/tile\.openstreetmap\.org\/\d+\/\d+\/\d+\.png$/,
    )

  // si torna all'elenco
  await page.getByRole("button", { name: "Elenco", exact: true }).click()
  await expect(page.getByRole("list", { name: "Annunci" })).toBeVisible()
})

test("mappa: i punti vicini fanno un gruppo, che si apre; il punto porta alla scheda", async ({
  page,
}) => {
  await mockMap(page)
  // due comuni attaccati e uno lontano: la vista iniziale li tiene tutti, quindi i primi due si toccano
  await page.route("**/api/v1/profiles/*/map", (r) =>
    r.fulfill({
      json: {
        jobs: [
          { id: ids.a, lat: 45.58, lon: 9.27, place: "Monza", minutes: 25 },
          { id: ids.b, lat: 45.53, lon: 9.23, place: "Sesto", minutes: 40 },
          { id: ids.c, lat: 41.9, lon: 12.5, place: "Roma", minutes: null },
        ],
        companies: [],
      },
    }),
  )
  await page.goto("/annunci")
  await page.getByRole("button", { name: "Mappa", exact: true }).click()
  const map = page.getByRole("region", { name: "Mappa degli annunci" })

  const group = map.getByRole("button", { name: /^Gruppo: 2 annunci/ })
  await expect(group).toBeVisible()
  await expect(map.getByRole("button", { name: /^Monza:/ })).toHaveCount(0)
  await group.click()
  await expect(group).toHaveCount(0)
  await map.getByRole("button", { name: /^Monza: Saldatore finto/ }).click()
  await expect(page.getByTestId("dettaglio-annuncio")).toContainText(
    "Saldatore finto",
  )
})
