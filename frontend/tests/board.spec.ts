import { expect, type Page, test } from "@playwright/test"

// Bacheca delle candidature (spec Bacheca §5): dati simulati, nessuna candidatura vera toccata.
const BASE = {
  job_id: "j",
  company: "Ditta Finta",
  recipient: null,
  channel: "email",
  reason: null,
  sent_at: "2026-11-03T08:00:00Z",
  attachments: [],
}

async function setup(page: Page, fail = false) {
  const apps = [
    { ...BASE, id: "b1", title: "Magazziniere", status: "inviata" },
    { ...BASE, id: "b2", title: "Commesso", status: "inviata" },
  ]
  const sent: { id: string; status: string }[] = []
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: apps }),
  )
  await page.route("**/api/v1/applications/*/status", async (route) => {
    const id = route.request().url().split("/").at(-2) ?? ""
    const { status } = route.request().postDataJSON()
    sent.push({ id, status })
    if (fail)
      return route.fulfill({ status: 500, json: { detail: "Errore finto" } })
    const app = apps.find((a) => a.id === id)
    if (app) Object.assign(app, { status, status_manual: true })
    return route.fulfill({ json: { ...app } })
  })
  await page.goto("/candidature")
  return sent
}

const column = (page: Page, name: string) =>
  page.getByRole("region", { name, exact: true })

test.describe.configure({ mode: "serial" })
// Le 6 colonne (circa 1400 px) scorrono in orizzontale. Se il punto di rilascio cade nel 20 % della bacheca
// vicino al bordo, l'auto-scorrimento di dnd-kit la fa scivolare sotto il puntatore fermo e la scheda finisce
// nella colonna dopo (errore 316): con 1920 px «Colloquio» sta lontano dal bordo senza scorrere
test.use({ viewport: { width: 1920, height: 1080 } })

test("Bacheca: scelta ricordata, trascinamento, conferma, tastiera", async ({
  page,
}) => {
  const sent = await setup(page)
  await page.getByRole("tab", { name: "Bacheca" }).click()
  await page.reload()
  await expect(column(page, "Inviata")).toContainText("Magazziniere")
  // trascinamento da Inviata a Colloquio
  const from = await page
    .getByRole("button", { name: "Trascina Magazziniere" })
    .boundingBox()
  const to = await column(page, "Colloquio").boundingBox()
  const board = await column(page, "Colloquio").locator("..").boundingBox()
  if (!from || !to || !board) throw new Error("bacheca non visibile")
  const dropX = to.x + to.width / 2 + 5
  expect(
    dropX,
    "il rilascio deve stare fuori dalla fascia di auto-scorrimento (errore 316)",
  ).toBeLessThan(board.x + board.width * 0.8)
  // hover() aspetta che la maniglia riceva davvero il puntatore: subito dopo il reload, sotto carico, la pagina
  // può non rispondere ancora e un mouse.down su coordinate fisse cade nel vuoto (errore 306)
  await page
    .getByRole("button", { name: "Trascina Magazziniere" })
    .hover({ position: { x: 10, y: 5 } })
  await page.mouse.down()
  await page.mouse.move(from.x + 30, from.y + 5, { steps: 5 }) // dnd-kit parte dopo 5 px
  await page.mouse.move(dropX - 5, to.y + 40, { steps: 20 })
  await page.mouse.move(dropX, to.y + 45, { steps: 2 }) // ultimo movimento sopra la colonna
  await expect(column(page, "Colloquio")).toHaveClass(/bg-accent/) // la colonna sa di essere il bersaglio
  await page.mouse.up()
  await expect(column(page, "Colloquio")).toContainText("Magazziniere")
  expect(sent).toContainEqual({ id: "b1", status: "colloquio" })
  // «Sposta in…» da tastiera verso Chiusa: chiede conferma
  await page.locator("#sposta-b2").selectOption("chiusa")
  await expect(page.getByRole("alertdialog")).toContainText(
    "Spostare «Commesso» in Chiusa?",
  )
  await page.getByRole("button", { name: "Sposta", exact: true }).click()
  expect(sent).toContainEqual({ id: "b2", status: "rifiutata" })
  await page.getByRole("tab", { name: "Elenco" }).click() // si torna alla vista predefinita
})

test("Bacheca: un errore riporta la scheda al suo posto", async ({ page }) => {
  await setup(page, true)
  await page.getByRole("tab", { name: "Bacheca" }).click()
  await page.getByLabel("Sposta in").first().selectOption("risposta")
  await expect(page.getByText("Cambio di stato non riuscito")).toBeVisible({
    timeout: 15_000,
  })
  await expect(column(page, "Inviata")).toContainText("Magazziniere")
  await page.getByRole("tab", { name: "Elenco" }).click()
})

test("Bacheca: uno spostamento fallito non annulla quello riuscito", async ({
  page,
}) => {
  const apps = [
    { ...BASE, id: "c1", title: "Magazziniere", status: "inviata" },
    { ...BASE, id: "c2", title: "Commesso", status: "inviata" },
  ]
  let reads = 0
  await page.route("**/api/v1/profiles/*/applications", async (route) => {
    reads += 1
    if (reads > 1) await new Promise((r) => setTimeout(r, 6000)) // rilettura lenta: si vede lo stato locale
    return route.fulfill({ json: apps })
  })
  await page.route("**/api/v1/applications/*/status", async (route) => {
    const id = route.request().url().split("/").at(-2)
    if (id === "c2") {
      await new Promise((r) => setTimeout(r, 1500))
      return route.fulfill({ status: 500, json: { detail: "Errore finto" } })
    }
    const app = apps.find((a) => a.id === id)
    if (app) Object.assign(app, { status: "risposta", status_manual: true })
    return route.fulfill({ json: { ...app } })
  })
  await page.goto("/candidature")
  await page.getByRole("tab", { name: "Bacheca" }).click()
  await page.locator("#sposta-c2").selectOption("risposta") // lento e poi fallisce
  await page.locator("#sposta-c1").selectOption("risposta") // riesce subito
  await expect(page.getByText("Cambio di stato non riuscito")).toBeVisible()
  await expect(column(page, "Risposta")).toContainText("Magazziniere", {
    timeout: 1000,
  }) // subito, prima della rilettura
  await expect(column(page, "Inviata")).toContainText("Commesso") // torna indietro
  await page.getByRole("tab", { name: "Elenco" }).click()
})
