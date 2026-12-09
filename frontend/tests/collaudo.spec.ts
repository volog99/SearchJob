// Finestra del collaudo (spec 2026-12-05-finestra-collaudo): voci vere del repo, registro vero del server di prova.
// Ogni test apre un giro nuovo (il registro è del server, condiviso tra i test): gli esiti partono sempre da zero.
import { readFileSync, writeFileSync } from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { expect, type Page, test } from "@playwright/test"

test.describe.configure({ mode: "serial" })

const API = process.env.VITE_API_URL ?? "http://localhost:8000"

// PNG 1x1 vero: il server lo ricodifica in WebP
const PNG_B64 =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

/** Chiamata all'API con il token dell'amministratore già entrato nella pagina. */
async function api(
  page: Page,
  method: "GET" | "POST",
  path: string,
  body?: unknown,
) {
  return page.evaluate(
    async ([base, m, p, b]) => {
      const token = localStorage.getItem("access_token")
      const res = await fetch(`${base}/api/v1/collaudo${p}`, {
        method: m as string,
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: b ? JSON.stringify(b) : undefined,
      })
      return { status: res.status, json: await res.json() }
    },
    [API, method, path, body] as const,
  )
}

/** Giro nuovo dal server di prova, poi la finestra dalla voce di menu (a sé, come per il Monitor). */
async function openWindow(page: Page, view: "voci" | "missioni" = "voci") {
  await page.goto("/")
  const entry = page.getByRole("button", { name: "Collaudo", exact: true })
  await entry.waitFor()
  const made = await api(page, "POST", "/giri", { nota: null })
  expect(made.status).toBe(200)
  const opened = page.waitForEvent("popup")
  await entry.click()
  const popup = await opened
  await popup.waitForURL(/\/collaudo$/)
  await popup.getByRole("heading", { name: "Collaudo", exact: true }).waitFor()
  // la finestra si apre su «Missioni»: le voci stanno nella vista accanto
  if (view === "voci")
    await popup.getByRole("button", { name: /^Tutte le voci/ }).click()
  // le voci sono caricate quando il conteggio non è più «0 di 0»
  await expect(popup.getByTestId("collaudo-conteggio")).not.toContainText(
    /^0 di 0/,
  )
  return { popup, round: made.json.numero as number }
}

// Le voci tolte dal repo contano già come fatte in un giro nuovo e il loro numero cambia con l'inventario:
// l'avanzamento si confronta con quello di partenza, mai con un numero fisso.
const progress = (popup: Page) =>
  popup.getByRole("progressbar", { name: "Avanzamento Capo" })
const doneNow = async (popup: Page) =>
  Number(await progress(popup).getAttribute("aria-valuenow"))

// git finto di e2e.sh: quali PR sono nel codice che gira
const gitFile = process.env.SEARCHJOB_COLLAUDO_GIT_FINTO ?? ""
const git = (
  unite: Record<string, "qui" | "github">,
  novita = 0,
  da_riavviare: number[] = [],
) => writeFileSync(gitFile, JSON.stringify({ unite, novita, da_riavviare }))

// la riga dell'elenco, non la cella della striscia (che ha lo stesso inizio di nome)
const row = (popup: Page, id: string) =>
  popup.locator(`[data-testid="collaudo-voce"][data-id="${id}"]`)

test("si apre dalla voce di menu in una finestra a sé; ricerca e filtri", async ({
  page,
}) => {
  const { popup } = await openWindow(page)
  await expect(popup.locator("[data-slot='sidebar']")).toHaveCount(0)
  await expect(popup.getByTestId("collaudo-avanzamento-carlo")).toContainText(
    "difetti",
  )
  await expect(popup.getByTestId("collaudo-avanzamento-capo")).toContainText(
    "0 difetti",
  )
  const total =
    (await popup.getByTestId("collaudo-conteggio").textContent()) ?? ""

  await popup.getByRole("textbox", { name: "Cerca" }).fill("AVV-05")
  await expect(popup.getByTestId("collaudo-conteggio")).toContainText(/^1 di /)
  await expect(row(popup, "AVV-05")).toBeVisible()
  await popup.getByRole("textbox", { name: "Cerca" }).fill("xyzxyz")
  await expect(popup.getByText("Nessuna voce con questi filtri.")).toBeVisible()
  await popup.getByRole("textbox", { name: "Cerca" }).fill("")
  await expect(popup.getByTestId("collaudo-conteggio")).toHaveText(total)

  await popup.getByRole("button", { name: /^Filtri/ }).click()
  await popup.getByLabel(/^Esce dal PC/).check()
  await expect(popup.getByRole("button", { name: "Filtri · 1" })).toBeVisible()
  await expect(popup.getByTestId("collaudo-conteggio")).not.toHaveText(total)
  await popup.getByRole("button", { name: "Difetti", exact: true }).click()
  await expect(popup.getByRole("button", { name: "Filtri · 2" })).toBeVisible()
  await expect(popup.getByText("Nessuna voce con questi filtri.")).toBeVisible()
  await popup.getByRole("button", { name: "Azzera", exact: true }).click()
  await expect(popup.getByTestId("collaudo-conteggio")).toHaveText(total)
})

test("la scheda con passi e atteso; difetto con screenshot incollato, poi riprova con la storia", async ({
  page,
}) => {
  const { popup } = await openWindow(page)
  const start = await doneNow(popup)
  await popup.getByRole("textbox", { name: "Cerca" }).fill("AVV-05")
  await row(popup, "AVV-05").click()

  const sheet = popup.getByTestId("collaudo-scheda")
  await expect(
    sheet.getByRole("heading", { name: "Ferma SearchJob.bat" }),
  ).toBeVisible()
  await expect(sheet.getByText("Passi", { exact: true })).toBeVisible()
  await expect(sheet.getByText("Atteso", { exact: true })).toBeVisible()
  await expect(sheet.getByRole("listitem").first()).toContainText("Doppio clic")

  const mine = sheet.getByRole("region", { name: "Capo" })
  await mine.getByRole("button", { name: "Inizia prova" }).click()
  const form = popup.getByTestId("collaudo-modulo")
  await expect(form).toBeVisible()
  await form.getByRole("button", { name: "Difetto", exact: true }).click()
  await form.getByRole("button", { name: "Grave", exact: true }).click()
  await form.getByRole("button", { name: "App", exact: true }).click()
  await form.getByLabel("Titolo del difetto").fill("Il processo resta vivo")
  await form.getByLabel("PR", { exact: true }).fill("134")

  // Ctrl+V di un'immagine: la finestra riceve l'evento di incolla come dal browser vero
  await popup.evaluate((b64) => {
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))
    const data = new DataTransfer()
    data.items.add(new File([bytes], "cattura.png", { type: "image/png" }))
    document.dispatchEvent(
      new ClipboardEvent("paste", {
        clipboardData: data,
        bubbles: true,
        cancelable: true,
      }),
    )
  }, PNG_B64)
  await expect(popup.getByTestId("collaudo-anteprime")).toContainText(
    "1 in anteprima",
  )
  await form.getByRole("button", { name: "Salva prova" }).click()

  const saved = sheet.getByRole("region", { name: "Capo" })
  await expect(saved).toContainText("Difetto grave")
  await expect(saved).toContainText("PR #134")
  await expect(saved).toContainText("Il processo resta vivo")
  await expect(saved.getByTestId("collaudo-miniatura")).toBeVisible()
  await saved.getByTestId("collaudo-miniatura").click()
  await expect(popup.getByRole("dialog", { name: "Screenshot" })).toBeVisible()
  await popup.keyboard.press("Escape")
  await expect(popup.getByRole("dialog", { name: "Screenshot" })).toBeHidden()
  await expect(sheet).toBeVisible()

  // la colonna dell'altro server resta in sola lettura
  await expect(
    sheet.getByRole("region", { name: "Carlo" }).getByRole("button"),
  ).toHaveCount(0)

  // PR collegata ma non unita: riprovare non proverebbe la correzione
  await expect(
    saved.getByRole("button", { name: "Riprova quando la PR #134 è unita" }),
  ).toBeDisabled()
  git({ "134": "qui" })
  await saved
    .getByRole("button", { name: "Riprova con la correzione (PR #134)" })
    .click({ timeout: 10_000 })
  await popup
    .getByTestId("collaudo-modulo")
    .getByRole("button", { name: "Ok", exact: true })
    .click()
  await popup.getByRole("button", { name: "Salva prova" }).click()
  await expect(sheet.getByRole("region", { name: "Capo" })).toContainText(
    "Ok · prova",
  )
  const history = sheet.getByTestId("collaudo-storia")
  await expect(history.getByRole("button", { disabled: false })).toHaveCount(2)
  await expect(history).toContainText("Difetto")
  await expect(history).toContainText("#134")

  // Esc torna all'elenco nella stessa posizione, con l'esito sulla riga
  await popup.keyboard.press("Escape")
  await expect(row(popup, "AVV-05")).toContainText("ok")
  await expect(progress(popup)).toHaveAttribute(
    "aria-valuenow",
    String(start + 1),
  )
})

test("un esito scritto via API compare senza ricaricare", async ({ page }) => {
  const { popup } = await openWindow(page)
  const start = await doneNow(popup)
  await popup.getByRole("textbox", { name: "Cerca" }).fill("AVV-06")
  await expect(row(popup, "AVV-06")).toContainText("da fare")

  const config = await api(page, "GET", "/config")
  const written = await api(page, "POST", "/esiti", {
    voce: "AVV-06",
    colonna: config.json.colonna,
    esito: "attesa",
    nota: "manca il permesso",
  })
  expect(written.status).toBe(200)
  await expect(row(popup, "AVV-06")).toContainText("attesa")
  await expect(progress(popup)).toHaveAttribute("aria-valuenow", String(start))

  // il conteggio delle attese è una scorciatoia di filtro
  await popup.getByRole("textbox", { name: "Cerca" }).fill("")
  await popup
    .getByRole("button", { name: /Mostra le voci in attesa di Capo/ })
    .click()
  await expect(popup.getByTestId("collaudo-conteggio")).toContainText(/^1 di /)
  await expect(row(popup, "AVV-06")).toBeVisible()
  await popup.getByRole("button", { name: /^Da fare mie/ }).click()
  await expect(popup.getByRole("button", { name: "Filtri · 2" })).toBeVisible()
})

test("a 560 px la finestra ha il layout largo del mockup", async ({ page }) => {
  const { popup } = await openWindow(page)
  await popup.setViewportSize({ width: 560, height: 820 })
  await popup.getByRole("textbox", { name: "Cerca" }).fill("AVV-05")
  // nel layout stretto resterebbero le sole icone: la parola dell'esito si vede
  await expect(row(popup, "AVV-05").getByText("da fare").first()).toBeVisible()
  await row(popup, "AVV-05").click()
  const cols = popup.getByTestId("collaudo-scheda").locator(".cols")
  await expect(cols.getByRole("region", { name: "Capo" })).toBeVisible()
  const carlo = await cols.getByRole("region", { name: "Carlo" }).boundingBox()
  const capo = await cols.getByRole("region", { name: "Capo" }).boundingBox()
  // affiancate: stessa altezza di partenza, una accanto all'altra
  expect(Math.abs((carlo?.y ?? 0) - (capo?.y ?? 99))).toBeLessThan(2)
  expect(capo?.x ?? 0).toBeGreaterThan(carlo?.x ?? 0)
})

test("un giro nuovo riparte da zero e il vecchio resta in sola lettura", async ({
  page,
}) => {
  const { popup, round } = await openWindow(page)
  const config = await api(page, "GET", "/config")
  await api(page, "POST", "/esiti", {
    voce: "AVV-01",
    colonna: config.json.colonna,
    esito: "ok",
  })
  await popup.getByRole("textbox", { name: "Cerca" }).fill("AVV-01")
  await expect(row(popup, "AVV-01")).toContainText("ok")

  await popup.getByRole("button", { name: "Nuovo giro" }).click()
  await popup.getByRole("button", { name: "Apri il giro" }).click()
  await expect(popup.getByLabel("Giro", { exact: true })).toHaveValue(
    String(round + 1),
  )
  await expect(row(popup, "AVV-01")).toContainText("da fare")

  await popup.getByLabel("Giro", { exact: true }).selectOption(String(round))
  await expect(popup.getByText("Giro passato: solo lettura.")).toBeVisible()
  await expect(row(popup, "AVV-01")).toContainText("ok")
  await row(popup, "AVV-01").click()
  await expect(
    popup
      .getByTestId("collaudo-scheda")
      .getByRole("button", { name: /Inizia prova|Riprova|Correggi/ }),
  ).toHaveCount(0)
})

test("a 560 px: difetto nella riga, chip rapidi, gruppi ricordati, tasti 1-5 e Ctrl+Invio", async ({
  page,
}) => {
  const { popup } = await openWindow(page)
  await popup.setViewportSize({ width: 560, height: 820 })
  const config = await api(page, "GET", "/config")
  const own = config.json.colonna as string
  await api(page, "POST", "/esiti", {
    voce: "AVV-06",
    colonna: own,
    esito: "difetto",
    difetto: {
      gravita: "grave",
      causa: "app",
      titolo:
        "Un titolo molto lungo che deve finire con i puntini di sospensione nella riga",
      pr: 99,
    },
  })

  // riga: gravità abbreviata e titolo tagliato, tooltip intero
  await popup.getByRole("textbox", { name: "Cerca" }).fill("AVV-06")
  const dif = row(popup, "AVV-06").locator(".dif")
  await expect(row(popup, "AVV-06")).toContainText("Difetto grave")
  await expect(row(popup, "AVV-06")).toContainText("PR #99")
  await expect(dif).toHaveAttribute("title", /^Un titolo molto lungo/)
  expect(await dif.evaluate((e) => e.scrollWidth > e.clientWidth)).toBe(true)
  await popup.getByRole("textbox", { name: "Cerca" }).fill("")

  // chip rapidi con contatore: «Difetti» filtra a un tocco, il secondo tocco toglie
  const quick = popup.locator(".quick")
  const defects = quick.getByRole("button", { name: /^Difetti/ })
  await expect(defects).toContainText("1")
  await defects.click()
  await expect(popup.getByTestId("collaudo-conteggio")).toContainText(/^1 di /)
  await defects.click()
  await expect(popup.getByTestId("collaudo-conteggio")).not.toContainText(
    /^1 di /,
  )
  const todo = quick.getByRole("button", { name: /^Da fare mie/ })
  await todo.click()
  await expect(popup.getByRole("button", { name: "Filtri · 2" })).toBeVisible()
  await todo.click()
  await expect(popup.getByRole("button", { name: /^Filtri$/ })).toBeVisible()

  // gruppi: apri tutti, ricordati dopo il ricaricamento; chiudi tutti; prossimo gruppo con da fare
  await popup.getByRole("button", { name: "Apri tutti" }).click()
  await expect(popup.locator(".gh").nth(1)).toHaveAttribute(
    "aria-expanded",
    "true",
  )
  await popup.reload()
  await expect(popup.locator(".gh").nth(1)).toHaveAttribute(
    "aria-expanded",
    "true",
  )
  await popup.getByRole("button", { name: "Chiudi tutti" }).click()
  await expect(popup.locator(".gh[aria-expanded=true]")).toHaveCount(0)
  await popup
    .getByRole("button", { name: "Prossimo gruppo con voci da fare" })
    .click()
  await expect(popup.locator(".gh[aria-expanded=true]")).toHaveCount(1)

  // intestazione: contatore rosso dei difetti anche a gruppo chiuso; la cella della striscia apre la voce
  await expect(popup.locator(".gh .dn").first()).toHaveText("1")
  await popup.locator('button.cell[aria-label^="AVV-06 "]').click()
  await expect(popup.getByTestId("collaudo-scheda")).toBeVisible()
  await popup.keyboard.press("Escape")

  // modulo: fuori dai campi il numero sceglie l'esito, dentro si scrive; Ctrl+Invio salva e passa avanti
  await popup.getByRole("textbox", { name: "Cerca" }).fill("AVV-")
  await row(popup, "AVV-01").click()
  const sheet = popup.getByTestId("collaudo-scheda")
  await expect(sheet.getByTestId("collaudo-sintesi")).toContainText("da fare")
  await sheet
    .getByRole("region", { name: new RegExp(`^${own}$`, "i") })
    .getByRole("button", { name: "Inizia prova" })
    .click()
  const form = popup.getByTestId("collaudo-modulo")
  const ok = form.getByRole("button", { name: "Ok", exact: true })
  await popup.keyboard.press("1")
  await expect(ok).toHaveAttribute("aria-pressed", "true")
  await form.getByLabel("Nota").focus()
  await popup.keyboard.type("45")
  await expect(form.getByLabel("Nota")).toHaveValue("45")
  await expect(ok).toHaveAttribute("aria-pressed", "true")
  await expect(
    form.getByRole("button", { name: /^Salva e vai/ }),
  ).toHaveAttribute("title", "Ctrl+Invio")
  await popup.keyboard.press("Control+Enter")
  await expect(form).toHaveCount(0)
  await popup.keyboard.press("Escape")
  await expect(row(popup, "AVV-01")).toContainText("ok")
})

test.describe("Missioni", () => {
  // agganci di scripts/e2e.sh: una copia di docs/collaudo e un git finto, riscritti da capo a ogni test
  const docs = process.env.SEARCHJOB_COLLAUDO_DOCS_DIR ?? ""
  const original = readFileSync(
    path.join(
      path.dirname(fileURLToPath(import.meta.url)),
      "../../docs/collaudo/missioni.json",
    ),
    "utf-8",
  )
  test.beforeEach(() => {
    expect(docs, "scripts/e2e.sh esporta la copia dei documenti").not.toBe("")
    writeFileSync(path.join(docs, "missioni.json"), original)
    git({})
  })

  async function open(page: Page, width = 960) {
    const { popup, round } = await openWindow(page, "missioni")
    await popup.setViewportSize({ width, height: 820 })
    return { popup, round }
  }
  const mission = (popup: Page, id: string) =>
    popup.locator(`[data-testid="collaudo-missione"][data-id="${id}"]`)
  const stepRow = (popup: Page, voce: string) =>
    popup.locator(`[data-testid="collaudo-riga-passo"][data-voce="${voce}"]`)
  const group = (popup: Page, name: string) =>
    popup.getByRole("region", { name, exact: true })
  const voices = (id: string): string[] =>
    JSON.parse(original)
      .find((m: { id: string }) => m.id === id)
      .passi.map((p: { voce: string }) => p.voce)
  const record = (page: Page, body: Record<string, unknown>) =>
    api(page, "POST", "/esiti", { colonna: "capo", ...body })

  test("si apre su Missioni", async ({ page }) => {
    const { popup } = await open(page, 560)
    await expect(
      popup.getByRole("button", { name: /^Missioni/ }),
    ).toHaveAttribute("aria-current", "page")
    await expect(
      popup.getByRole("button", { name: /^Tutte le voci/ }),
    ).toBeVisible()
    await expect(
      group(popup, "Tocca a te").locator('[data-id="M01"]'),
    ).toBeVisible()
    // mai un «0/12» nudo: la composizione a parole
    await expect(mission(popup, "M01")).toContainText("12 da fare")
  })

  test("passi fino al verdetto, poi la correzione con una prova nuova", async ({
    page,
  }) => {
    const { popup } = await open(page)
    await mission(popup, "M06").click()
    const head = popup.getByTestId("collaudo-intestazione")
    await expect(head).toContainText("Da fare")
    const panel = popup.getByTestId("collaudo-passo")
    for (let n = 1; n <= 3; n++) {
      await expect(panel).toContainText(`Passo ${n} di 3`)
      await panel.getByRole("button", { name: "Ok" }).click()
    }
    const verdict = popup.getByTestId("collaudo-verdetto")
    await expect(head).toContainText("Manca il verdetto")
    // l'atteso finale è accanto ai pulsanti, senza scorrere
    await expect(verdict.getByText("Alla fine deve succedere")).toBeInViewport()
    const yes = verdict.getByRole("button", { name: "È andata così" })
    await expect(yes).toBeInViewport()
    await yes.click()
    await expect(head).toContainText("Riuscita")
    // chiusa: riepilogo, e i due pulsanti tornano solo per correggere
    await expect(verdict.getByRole("heading")).toContainText(/^Riuscita il /)
    await expect(verdict).toContainText("Hai detto «È andata così»")
    await expect(yes).toHaveCount(0)
    await verdict.getByRole("button", { name: "Correggi il verdetto" }).click()
    await expect(yes).toBeVisible()

    await stepRow(popup, voices("M06")[0]).click()
    await panel
      .getByRole("button", { name: "Correggi con una prova nuova" })
      .click()
    const form = popup.getByTestId("collaudo-modulo")
    await form.getByRole("button", { name: "Difetto", exact: true }).click()
    await form.getByRole("button", { name: "Grave", exact: true }).click()
    await form.getByRole("button", { name: "Salva prova" }).click()
    await expect(panel.getByTestId("collaudo-esito")).toContainText("prova 2")
    await expect(panel.getByTestId("collaudo-esito")).toContainText(
      "Difetto grave",
    )
    await expect(popup.getByRole("button", { name: /Annulla/ })).toHaveCount(0)
    await expect(head).toContainText("Con difetti")
    await popup.getByTestId("collaudo-riga-verdetto").click()
    await expect(yes).toBeDisabled()
    await expect(verdict).toContainText("puoi solo dire «No»")
    await verdict.getByRole("button", { name: "No", exact: true }).click()
    await expect(head).toContainText("Fallita")
    await popup.getByRole("button", { name: "Missioni" }).click()
    await expect(
      group(popup, "Fallite").locator('[data-id="M06"]'),
    ).toContainText("2 ok · 1 difetto")
  })

  test("il rischio viene dal passo; a 879 px i passi sono a fisarmonica senza titoli doppi", async ({
    page,
  }) => {
    const { popup } = await open(page, 880)
    await mission(popup, "M01").click()
    await expect(popup.getByTestId("collaudo-colonna-passo")).toBeVisible()
    await expect(popup.getByTestId("collaudo-rischio")).toBeVisible()
    const left = await popup.getByTestId("collaudo-colonna-passi").boundingBox()
    expect((left?.width ?? 0) / 880).toBeGreaterThan(0.4)
    expect((left?.width ?? 0) / 880).toBeLessThan(0.42)
    await stepRow(popup, voices("M01")[1]).click()
    await expect(popup.getByTestId("collaudo-rischio")).toHaveCount(0)

    await popup.setViewportSize({ width: 879, height: 820 })
    await expect(popup.getByTestId("collaudo-colonna-passo")).toHaveCount(0)
    const second = stepRow(popup, voices("M01")[1])
    await expect(second).toHaveAttribute("aria-expanded", "true")
    // titolo grande scorso via: lo ripete la barra
    const bar = popup.locator(".mission .shead")
    const scroll = (end: boolean) =>
      popup.locator(".mnarrow").evaluate((e, bottom) => {
        e.scrollTop = bottom ? e.scrollHeight : 0
      }, end)
    await scroll(false)
    await expect(bar).not.toContainText("·")
    await scroll(true)
    await expect(bar).toContainText("M01 · ")
    // il segno del turno c'è anche a fisarmonica, in una missione di una persona sola
    await stepRow(popup, voices("M01")[0]).click()
    await expect(popup.getByTestId("collaudo-passo")).toContainText(
      "Tocca a te",
    )
    await second.click()
    const panel = popup.getByTestId("collaudo-passo")
    await expect(panel).not.toContainText("Passo 2 di")
    await expect(panel).not.toContainText(voices("M01")[1])
    await second.click()
    await expect(panel).toHaveCount(0)
    // a fisarmonica atteso finale e pulsanti del verdetto si vedono senza scorrere a mano
    await popup.getByTestId("collaudo-riga-verdetto").click()
    const verdict = popup.getByTestId("collaudo-verdetto")
    await expect(verdict.getByText("Alla fine deve succedere")).toBeInViewport()
    await expect(
      verdict.getByRole("button", { name: "No", exact: true }),
    ).toBeInViewport()
    // allargata e ristretta: si riparte dall'alto, senza titolo doppio (missione riaperta, nessun passo scelto)
    await popup.getByRole("button", { name: "Missioni" }).click()
    await mission(popup, "M01").click()
    await scroll(true)
    await expect(bar).toContainText("M01 · ")
    await popup.setViewportSize({ width: 880, height: 820 })
    await expect(popup.getByTestId("collaudo-colonna-passo")).toBeVisible()
    await popup.setViewportSize({ width: 879, height: 820 })
    await expect(popup.getByTestId("collaudo-colonna-passo")).toHaveCount(0)
    await expect(bar).not.toContainText("·")
  })

  test("CAND-44 si riprova dalla scheda di M07, solo con la PR nel codice che gira", async ({
    page,
  }) => {
    const { popup } = await open(page)
    expect(
      (
        await record(page, {
          voce: "CAND-44",
          missione: "M07",
          esito: "difetto",
          difetto: { gravita: "medio", titolo: "Non si vede" },
        })
      ).status,
    ).toBe(200)
    // lo script collega la PR; su GitHub ma non ancora qui
    git({ "303": "github" }, 2)
    expect(
      (await api(page, "POST", "/pr", { voce: "CAND-44", prova: 1, pr: 303 }))
        .status,
    ).toBe(200)
    await expect(popup.getByText("2 commit nuovi")).toBeVisible()
    await expect(mission(popup, "M07")).toContainText("PR #303 su GitHub")
    await expect(mission(popup, "M07")).toContainText("1 da riprovare")
    await expect(mission(popup, "M07")).toContainText("Difetto medio")
    await expect(mission(popup, "M01")).not.toContainText("PR #303")

    await mission(popup, "M07").click()
    await stepRow(popup, "CAND-44").click()
    const panel = popup.getByTestId("collaudo-passo")
    await expect(
      panel.getByRole("button", {
        name: "Riprova dopo l'aggiornamento (PR #303)",
      }),
    ).toBeDisabled()
    await expect(panel).toContainText("Carlo aggiorna, poi riavvia")
    await expect(panel).toContainText(
      "La correzione è su GitHub: Carlo aggiorna e riavvia.",
    )
    await expect(panel).toContainText("Difetto: Non si vede")
    await expect(panel).not.toContainText("Lo fai tu")
    // già in HEAD ma non nel codice acceso: basta riavviare
    git({ "303": "github" }, 0, [303])
    await expect(panel).toContainText("Aggiornato: riavvia", {
      timeout: 10_000,
    })
    await expect(panel).toContainText(
      "La correzione è già nella cartella: riavvia SearchJob.",
    )
    git({ "303": "qui" })
    await expect(
      panel.getByRole("button", {
        name: "Riprova con la correzione (PR #303)",
      }),
    ).toBeEnabled({ timeout: 10_000 })
    await panel
      .getByRole("button", { name: "Apri la scheda della voce" })
      .click()
    const sheet = popup.getByTestId("collaudo-scheda")
    await sheet
      .getByRole("button", { name: "Riprova con la correzione (PR #303)" })
      .click()
    await popup
      .getByTestId("collaudo-modulo")
      .getByRole("button", { name: "Ok", exact: true })
      .click()
    await popup.getByRole("button", { name: "Salva prova" }).click()
    await expect(sheet.getByRole("region", { name: "Capo" })).toContainText(
      "Ok · prova 2",
    )
    await sheet.getByRole("button", { name: "Missione", exact: true }).click()
    // collegata a M07: il passo risulta fatto
    await stepRow(popup, "CAND-44").click()
    await expect(panel.getByTestId("collaudo-esito")).toContainText("prova 2")
    await expect(panel.getByTestId("collaudo-esito")).toContainText("ok")
  })

  test("riaprire la missione non sposta l'inizio; esito e missione nuova arrivano dal vivo", async ({
    page,
  }) => {
    const { popup } = await open(page)
    const starts: string[] = []
    popup.on("response", async (r) => {
      if (r.url().endsWith("/collaudo/inizio") && r.ok())
        starts.push((await r.json()).inizio)
    })
    await mission(popup, "M08").click()
    await expect.poll(() => starts.length).toBe(1)
    await popup.getByRole("button", { name: "Missioni" }).click()
    await mission(popup, "M08").click()
    await expect.poll(() => starts.length).toBe(2)
    expect(starts[1]).toBe(starts[0])
    await popup.getByRole("button", { name: "Missioni" }).click()

    await record(page, { voce: voices("M08")[0], esito: "ok" })
    await expect(mission(popup, "M08")).toContainText("1 ok · 1 da fare")

    const added = JSON.parse(original)
    added.push({
      ...added[7],
      id: "M99",
      titolo: "Una missione appena scritta",
    })
    writeFileSync(path.join(docs, "missioni.json"), JSON.stringify(added))
    await expect(mission(popup, "M99")).toContainText(
      "Una missione appena scritta",
    )
  })

  test("nella scheda aperta da un passo «1» non scrive prove", async ({
    page,
  }) => {
    const { popup } = await open(page)
    await mission(popup, "M08").click()
    const voce = voices("M08")[0]
    const panel = popup.getByTestId("collaudo-passo")
    await panel
      .getByRole("button", { name: "Apri la scheda della voce" })
      .click()
    await expect(popup.getByTestId("collaudo-scheda")).toBeVisible()
    let writes = 0
    popup.on("request", (r) => {
      if (r.url().endsWith("/collaudo/esiti") && r.method() === "POST")
        writes += 1
    })
    await popup.keyboard.press("1")
    await popup
      .getByTestId("collaudo-scheda")
      .getByRole("button", { name: "Missione", exact: true })
      .click()
    await expect(stepRow(popup, voce)).toBeVisible()
    await expect(panel.getByTestId("collaudo-esito")).toHaveCount(0)
    expect(writes).toBe(0)
  })

  test("senza missioni la vista lo dice e porta alle voci", async ({
    page,
    context,
  }) => {
    await context.route("**/collaudo/missioni*", (route) =>
      route.fulfill({
        json: { giro: null, colonna: "capo", missioni: [] },
      }),
    )
    const { popup } = await open(page, 560)
    await expect(
      popup.getByText("Nessuna missione in questa versione."),
    ).toBeVisible()
    await popup.getByRole("button", { name: "Vai a «Tutte le voci»" }).click()
    await expect(popup.getByTestId("collaudo-conteggio")).toBeVisible()
  })
})
