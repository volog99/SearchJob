// Voci grafiche rimandate di T5 (G6, G10, G25, G28, G33): verifiche dal vivo.
import { expect, test } from "@playwright/test"
import { holdApi } from "./utils/held"
import { settled } from "./utils/settled"

test("Profilo con API lente: niente falso stato vuoto nei contatti (G6)", async ({
  page,
}) => {
  // contatti in caricamento finché il test non li lascia passare (errore 319)
  const contacts = await holdApi(page, "**/api/v1/profiles/*/contacts")
  await page.goto("/profilo")
  await contacts.requested
  try {
    await expect(page.getByTestId("pagina-profilo")).toBeVisible()
    await expect(
      page.getByText("Aggiungi email e telefono per le candidature"),
    ).toHaveCount(0)
    await expect(
      page.getByRole("button", { name: "Salva contatti" }),
    ).toHaveCount(0)
  } finally {
    contacts.release()
  }
  await expect(
    page.getByRole("button", { name: "Salva contatti" }),
  ).toBeVisible()
})

test("email non valida segnalata sul campo, prima dell'invio (G25)", async ({
  page,
}) => {
  await page.goto("/contatti")
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  const email = page.locator("#nuovo-email")
  await email.fill("mario@")
  await email.blur()
  await expect(page.getByText("Email non valida")).toBeVisible()
  await expect(page.getByRole("button", { name: "Salva" })).toBeDisabled()
  await email.fill("mario@finto.it")
  await expect(page.getByText("Email non valida")).toHaveCount(0)
})

test("scheda contatto: Esc con modifiche non salvate chiede conferma (G10)", async ({
  page,
}) => {
  const ts = Date.now()
  await page.goto("/contatti")
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await page.getByLabel("Nome").fill(`Esc Prova ${ts}`)
  await page.locator("#nuovo-email").fill(`esc.${ts}@ditta-finta.it`)
  await page.getByRole("button", { name: "Salva" }).click()
  await page.getByRole("button", { name: `Esc Prova ${ts}` }).click()
  const sheet = page.getByRole("dialog").last()
  await sheet.getByRole("button", { name: "Modifica" }).click()
  await sheet.getByLabel("Ruolo").fill("Responsabile magazzino")
  await page.keyboard.press("Escape")
  await expect(page.getByRole("alertdialog")).toContainText("non salvate")
  await page.getByRole("button", { name: "Annulla" }).click()
  await expect(sheet.getByLabel("Ruolo")).toHaveValue("Responsabile magazzino")
})

test("Pannello sul telefono: i tre numeri restano compatti (G33)", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/")
  const cards = page.getByTestId("totali").locator("> div")
  await cards.first().waitFor()
  for (const box of await cards.evaluateAll((els) =>
    els.map((e) => e.getBoundingClientRect().height),
  ))
    expect(box).toBeLessThan(110)
})

test("select nativi grandi come i campi di testo (G28)", async ({ page }) => {
  await page.goto("/preferenze")
  // si misura solo dopo che l'elemento c'è: misurare subito dava null = null finché le preferenze caricavano (errori 318, 324)
  const fontSize = async (css: string) => {
    const el = page.locator(css).first()
    await el.waitFor()
    return el.evaluate((e) => getComputedStyle(e).fontSize)
  }
  const select = await fontSize("main select")
  expect(select).toBe(
    await fontSize("main input:not([type=checkbox]):not([type=radio])"),
  )
})

test("un solo pulsante primario per pagina (G19)", async ({ page }) => {
  for (const path of [
    "/",
    "/annunci",
    "/aziende",
    "/profilo",
    "/cv",
    "/contatti",
    "/obblighi",
    "/collegamenti",
  ]) {
    await page.goto(path)
    await settled(page, page.locator("main h1").first())
    const primaries = await page
      .locator("main [data-slot=button][data-variant=default]")
      .evaluateAll((els) =>
        els
          .filter((e) => e.getBoundingClientRect().width > 0)
          .map((e) => e.textContent?.trim()),
      )
    expect(
      primaries.length,
      `${path}: ${primaries.join(", ")}`,
    ).toBeLessThanOrEqual(1)
  }
})

test("Pannello con API lenta: scheletro, non pagina vuota (G8)", async ({
  page,
}) => {
  const dashboard = await holdApi(page, "**/api/v1/dashboard*") // errore 319
  await page.goto("/")
  await dashboard.requested
  try {
    await expect(page.locator("[data-slot=skeleton]").first()).toBeVisible()
  } finally {
    dashboard.release()
  }
})

test("anteprima del CV larga abbastanza da leggere a 1366 px (G21)", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 900 })
  await page.goto("/cv")
  const preview = page.getByTestId("anteprima-cv").locator("xpath=..")
  await preview.waitFor()
  expect((await preview.boundingBox())?.width ?? 0).toBeGreaterThanOrEqual(450)
})

test("alla chiusura con Esc il fuoco torna a chi ha aperto (G15)", async ({
  page,
}) => {
  const results: string[] = []
  const check = async (
    path: string,
    name: string,
    opener: import("@playwright/test").Locator,
  ) => {
    await page.goto(path)
    await opener.first().focus()
    await page.keyboard.press("Enter")
    await expect(
      page.getByRole("dialog").first(),
      `${name}: non si apre`,
    ).toBeVisible()
    await page.keyboard.press("Escape")
    await expect(page.getByRole("dialog")).toHaveCount(0)
    const back = await opener
      .first()
      .evaluate((el) => el === document.activeElement)
    if (!back) results.push(name)
  }
  await check(
    "/contatti",
    "Aggiungi contatto",
    page.getByRole("button", { name: "Aggiungi contatto" }),
  )
  await check(
    "/",
    "Cerca ovunque",
    page.getByRole("button", { name: "Cerca ovunque" }),
  )
  await check(
    "/",
    "Assistente",
    page.getByRole("button", { name: "Assistente" }),
  )
  await check(
    "/contatti",
    "riga contatto",
    page
      .getByTestId("data-list")
      .or(page.locator("table"))
      .getByRole("button")
      .first(),
  )
  await check(
    "/annunci",
    "Aggiungi",
    page.getByRole("button", { name: "Aggiungi", exact: true }),
  )
  expect(results, `il fuoco non torna: ${results.join(", ")}`).toEqual([])
})

test("stati vuoti veri: niente «0 inviate» in caricamento, «Nessun risultato per …» in ricerca (G32)", async ({
  page,
}) => {
  // controllato a pagina montata e candidature ancora in caricamento, non prima dell'avvio (errore 319)
  const apps = await holdApi(page, "**/api/v1/profiles/*/applications")
  await page.goto("/candidature")
  await apps.requested
  try {
    await expect(page.getByText(/^0 inviate/)).toHaveCount(0)
  } finally {
    apps.release()
  }
  await page.goto("/contatti")
  await page
    .getByPlaceholder("Cerca nome, azienda, email…")
    .fill("zzqqxx-nessuno")
  await expect(
    page.getByText("Nessun risultato per «zzqqxx-nessuno»."),
  ).toBeVisible()
})

test("filtri segmentati uguali ovunque, viste con linguette sottolineate (G23)", async ({
  page,
}) => {
  // aspetta l'elemento prima di misurare: in sviluppo la pagina può comparire dopo più di 30 s su un PC lento (errore 324)
  const activeBg = async (selector: string) => {
    const el = page.locator(selector).first()
    await el.waitFor()
    const read = () => el.evaluate((e) => getComputedStyle(e).backgroundColor)
    // il colore passa da una transizione appena la pagina compare: si legge quando due letture di fila coincidono
    let last = await read()
    await expect
      .poll(async () => {
        const now = await read()
        const same = now === last
        last = now
        return same
      })
      .toBe(true)
    return last
  }
  await page.goto("/annunci")
  const jobs = await activeBg(
    "[role=tablist][aria-label='Filtra gli annunci'] [data-state=active]",
  )
  await page.goto("/contatti")
  const contacts = await activeBg(
    "fieldset[aria-label=Filtri] [aria-pressed=true]",
  )
  await page.goto("/")
  const period = await activeBg(
    "fieldset[aria-label=Periodo] [aria-pressed=true]",
  )
  expect(new Set([jobs, contacts, period]).size).toBe(1)
  for (const path of ["/aziende", "/collegamenti"]) {
    await page.goto(path)
    await page
      .locator("[data-slot=tabs-underline]")
      .first()
      .waitFor({ state: "attached" })
  }
})

test("«Verifica e collega» largo quanto il testo, non mezza pagina (G31)", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 900 })
  await page.goto("/collegamenti")
  const button = page.getByRole("button", { name: "Verifica e collega" })
  await button.waitFor()
  expect((await button.boundingBox())?.width ?? 999).toBeLessThan(250)
})

test("contatti: titolo uguale al pulsante e avviso anche alla creazione (G34)", async ({
  page,
}) => {
  const ts = Date.now()
  await page.goto("/contatti")
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await expect(
    page.getByRole("dialog", { name: "Aggiungi contatto" }),
  ).toBeVisible()
  await page.locator("#nuovo-email").fill(`avviso.${ts}@ditta-finta.it`)
  await page.getByRole("button", { name: "Salva" }).click()
  await expect(page.getByText("Contatto aggiunto")).toBeVisible()
})

test("server irraggiungibile: la barra di stato non dice più «Collegato» (G18)", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("button", { name: "Appunti" }).first().waitFor()
  await page.route("**/api/v1/**", (route) => route.abort("connectionrefused"))
  await page.getByRole("link", { name: "Contatti" }).first().click() // una lettura nuova
  await expect(page.getByTestId("barra-di-stato")).not.toContainText(
    "Collegato",
    { timeout: 8000 },
  )
})
