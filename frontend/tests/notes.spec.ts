import { expect, type Page, test } from "@playwright/test"
import { gate } from "./utils/held"
import { newProfile } from "./utils/profiles"

// un solo foglio per profilo: ogni test ha il suo profilo, così nessun altro test tocca il suo foglio (errore 304)
test.beforeEach(async ({ page }) => {
  await newProfile(
    page,
    `Appunti E2E ${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
  )
})

const openNotes = async (page: Page) => {
  await page.getByRole("button", { name: "Appunti" }).click()
  const panel = page.getByTestId("notes-panel")
  // il pannello è un pezzo caricato a parte (oltre 500 kB in sviluppo): sul runner Windows può comparire dopo
  // più di 5 s, quindi si aspetta con waitFor e non con expect (errore 320)
  await panel.waitFor()
  // foglio letto (l'editor nasce dopo la lettura): senza, con la macchina carica la seconda scheda leggeva
  // la versione già salvata dalla prima e il conflitto non c'era (errore 283)
  await panel.locator(".ProseMirror").waitFor()
  return panel
}

const write = async (page: Page, text: string) => {
  const editor = page.getByTestId("notes-panel").locator(".ProseMirror")
  await editor.click()
  await page.keyboard.press("ControlOrMeta+a")
  await page.keyboard.type(text)
}

test("appunti: pannello aperto tra le pagine, salvataggio, liste di controllo", async ({
  page,
}) => {
  await page.goto("/")
  const panel = await openNotes(page)
  await page.getByRole("link", { name: "Annunci" }).click()
  await page.getByRole("link", { name: "Candidature" }).click()
  await expect(panel).toBeVisible()

  const text = `Nota ${Date.now()}`
  await write(page, text)
  await expect(panel.getByText("Salvato", { exact: true })).toBeVisible()
  await page.reload()
  await openNotes(page)
  await expect(
    page.getByTestId("notes-panel").locator(".ProseMirror"),
  ).toContainText(text)

  const editor = page.getByTestId("notes-panel").locator(".ProseMirror")
  await editor.click()
  await page.keyboard.press("End")
  // l'editor legge il cursore spostato da End con «selectionchange», che arriva dopo: sotto carico un Invio
  // immediato dividerebbe la riga all'inizio, quindi si aspetta che l'editor abbia il cursore in fondo (errore 309)
  await expect
    .poll(() =>
      editor.evaluate(
        (el) =>
          (
            el as unknown as {
              editor: {
                state: { selection: { $head: { parentOffset: number } } }
              }
            }
          ).editor.state.selection.$head.parentOffset,
      ),
    )
    .toBe(text.length)
  await page.keyboard.press("Enter")
  await page.getByRole("button", { name: "Lista di controllo" }).click()
  // il pulsante ridà il focus all'editor al frame dopo: prima i tasti andrebbero persi (errore 309)
  await expect(editor).toBeFocused()
  await page.keyboard.type("chiamare Mario")
  // si aspetta il salvataggio della spunta (parte dopo 1 secondo di pausa), non un tempo fisso
  const saved = page.waitForResponse(
    (r) =>
      r.url().includes("/api/v1/notes/") &&
      r.request().method() === "PUT" &&
      (r.request().postData() ?? "").includes("[x] chiamare Mario"), // Markdown della spunta
  )
  await editor.locator('input[type="checkbox"]').first().check()
  await saved
  await expect(
    page.getByTestId("notes-panel").getByText("Salvato", { exact: true }),
  ).toBeVisible()
  await page.reload()
  await openNotes(page)
  await expect(
    page.getByTestId("notes-panel").locator('input[type="checkbox"]').first(),
  ).toBeChecked()
})

test("appunti: conflitto tra due schede e rete assente", async ({
  page,
  context,
}) => {
  await page.goto("/")
  await openNotes(page)
  const other = await context.newPage()
  await other.goto("/")
  await openNotes(other)

  await write(page, `Prima scheda ${Date.now()}`)
  await expect(
    page.getByTestId("notes-panel").getByText("Salvato", { exact: true }),
  ).toBeVisible()
  await write(other, "Seconda scheda")
  await expect(other.getByText("Testo non salvato")).toBeVisible()
  await expect(other.getByText("Seconda scheda").first()).toBeVisible()
  await other.getByRole("button", { name: "Chiudi appunti" }).click()
  await openNotes(other) // il testo rifiutato resta finché non lo chiudi tu
  await expect(other.getByText("Testo non salvato")).toBeVisible()
  await expect(other.getByText("Seconda scheda").first()).toBeVisible()

  await page.route("**/api/v1/notes/*", (r) =>
    r.request().method() === "PUT" ? r.abort() : r.continue(),
  )
  await write(page, `Senza rete ${Date.now()}`)
  await expect(page.getByText("Non salvato: nuovo tentativo")).toBeVisible()
  await page.unroute("**/api/v1/notes/*")
  await page.evaluate(() => window.dispatchEvent(new Event("online")))
  await expect(
    page.getByTestId("notes-panel").getByText("Salvato", { exact: true }),
  ).toBeVisible()
})

test("appunti: Collega a… un contatto, riquadro Dagli appunti, cronologia", async ({
  page,
}) => {
  const ts = Date.now()
  const name = `Giulia Prova ${ts}`
  await page.goto("/contatti")
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await page.getByLabel("Nome").fill(name)
  await page.getByLabel("Email").fill(`giulia.${ts}@ditta-finta.it`)
  await page.getByRole("button", { name: "Salva" }).click()
  await expect(page.getByRole("button", { name })).toBeVisible()

  await openNotes(page)
  await write(page, `Chiamare Giulia ${ts} domani mattina`)
  await expect(
    page.getByTestId("notes-panel").getByText("Salvato", { exact: true }),
  ).toBeVisible()
  await page.keyboard.press("Shift+Home")
  await page.getByRole("button", { name: "Collega a…" }).click()
  const dialog = page.getByRole("dialog", { name: "Collega a…" })
  await dialog
    .getByPlaceholder("Cerca annuncio, candidatura o contatto")
    .fill(`Giulia Prova ${ts}`)
  await dialog.getByRole("button", { name }).click()
  await expect(dialog).toHaveCount(0)

  await page.getByPlaceholder("Cerca nome, azienda, email…").fill(String(ts))
  await page.getByRole("button", { name }).click()
  const sheet = page.getByRole("dialog", { name })
  await expect(sheet.getByText("Dagli appunti")).toBeVisible()
  await expect(
    sheet.getByText(`Chiamare Giulia ${ts} domani mattina`),
  ).toBeVisible()
  await page.keyboard.press("Escape")

  await page.route("**/api/v1/notes/*/versions", (r) =>
    r.fulfill({
      json: [
        {
          id: "v1",
          day: "2026-11-08",
          kind: "giorno",
          created_at: "2026-11-08T20:00:00Z",
          content: "Versione di ieri",
        },
      ],
    }),
  )
  await page.route("**/api/v1/notes/*/versions/*/restore", (r) =>
    r.fulfill({
      json: { content: "Versione di ieri", version: 99, updated_at: null },
    }),
  )
  await page.getByRole("button", { name: "Cronologia" }).click()
  await page.getByRole("button", { name: "Ripristina 08/11/2026" }).click()
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Conferma" })
    .click()
  await expect(
    page.getByTestId("notes-panel").locator(".ProseMirror"),
  ).toContainText("Versione di ieri")
})

test("appunti: un salvataggio lento non crea un falso conflitto", async ({
  page,
}) => {
  const firstSave = gate() // il primo salvataggio resta in viaggio finché il test non lo lascia andare (errore 319)
  await page.route("**/api/v1/notes/*", async (r) => {
    if (r.request().method() === "PUT") await firstSave.wait()
    await r.continue()
  })
  await page.goto("/")
  const panel = await openNotes(page)
  const ts = Date.now()
  // il primo salvataggio parte ed è ancora in corso mentre si scrive altro
  await write(page, `Lento ${ts}`)
  await firstSave.requested
  await page.keyboard.type(" e poi altro")
  await expect(panel.locator(".ProseMirror")).toContainText("e poi altro")
  firstSave.release()
  await expect(panel.getByText("Salvato", { exact: true })).toBeVisible()
  await expect(page.getByText("Testo non salvato")).toHaveCount(0)
  await page.unroute("**/api/v1/notes/*")
  await page.reload()
  await openNotes(page)
  await expect(
    page.getByTestId("notes-panel").locator(".ProseMirror"),
  ).toContainText(`Lento ${ts} e poi altro`)
})
