import { expect, type Page, test } from "@playwright/test"

// Documenti (spec Fase 9 §1): invio con avanzamento, anteprima nella pagina ed eliminazione con scelta sui dati.
async function newProfile(page: Page, name: string) {
  await page.goto("/profilo")
  const create = page.getByRole("button", { name: "Crea profilo" })
  await expect(create.or(page.getByLabel("Profilo attivo"))).toBeVisible()
  if (await create.isVisible()) {
    await page.getByLabel("Nome e cognome").fill(name)
    await create.click()
  } else {
    page.once("dialog", (d) => d.accept(name))
    await page.getByLabel("Profilo attivo").selectOption("__new__")
  }
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible()
}

test("carica, vede ed elimina un documento", async ({ page }) => {
  await newProfile(page, `Documenti ${Date.now()}`)
  const name = `nota-${Date.now()}.txt`
  await page.getByTestId("file-input").setInputFiles({
    name,
    mimeType: "text/plain",
    buffer: Buffer.from("Magazziniere con patentino del muletto"),
  })
  // a fine analisi si apre da sola la finestra «Dati trovati» (spec Fase 11 §C)
  const found = page.getByRole("dialog", { name: "Dati trovati nei documenti" })
  await expect(found).toBeVisible({ timeout: 20_000 })
  await expect(found.getByTestId("riquadro-documento")).toHaveCount(1)
  await found.getByRole("button", { name: "Ho capito" }).click()
  await expect(found).toBeHidden()
  await page.getByRole("button", { name: `Visualizza ${name}` }).click()
  const panel = page.getByTestId("anteprima-documento")
  await expect(panel).toContainText("Magazziniere con patentino del muletto")
  await expect(panel).toContainText("Nessun dato del profilo")
  await panel.getByRole("button", { name: "Elimina" }).click()
  const dialog = page.getByTestId("elimina-documento")
  await expect(dialog).toContainText(`Eliminare «${name}»?`)
  await dialog.getByRole("button", { name: "Elimina" }).click()
  await expect(
    page.getByRole("button", { name: `Visualizza ${name}` }),
  ).toHaveCount(0)
  await expect(panel).toHaveCount(0)
})

test("finestra «Dati trovati»: annulla un dato aggiunto e accetta uno da confermare", async ({
  page,
}) => {
  const calls: string[] = []
  const doc = (proposals: object[]) => ({
    done: true,
    documents: [
      {
        id: "d1",
        original_name: "cv.pdf",
        archive_name: "Lavoro_CV_Bianchi.pdf",
        category: "lavoro",
        doc_type: "Curriculum vitae",
        status: "analizzato",
        ocr_confidence: null,
        read_method: "testo",
        created_at: "2026-11-10T10:00:00",
        proposals,
      },
      {
        id: "d2",
        original_name: "ci.jpg",
        archive_name: "Identita_CartaIdentita_Bianchi.jpg",
        category: "identita",
        doc_type: "Carta d'identità",
        status: "analizzato",
        ocr_confidence: 82,
        read_method: "ocr",
        created_at: "2026-11-10T10:00:00",
        proposals: [],
      },
    ],
  })
  const added = {
    id: "p1",
    status: "automatica",
    patch: {
      op: "add",
      path: "work",
      value: { position: "Carrellista", name: "Logistica Nord" },
    },
  }
  const pending = {
    id: "p2",
    status: "in_attesa",
    patch: {
      op: "add",
      path: "languages",
      value: { language: "Inglese", fluency: "A2" },
    },
  }
  await page.route("**/api/v1/profiles/*/documents?*", (route) =>
    route.request().method() === "POST"
      ? route.fulfill({ json: [] })
      : route.continue(),
  )
  await page.route("**/api/v1/profiles/*/uploads/*", (route) =>
    route.fulfill({
      json: doc([
        calls.includes("undo") ? { ...added, status: "annullata" } : added,
        calls.includes("accept")
          ? { ...pending, status: "accettata" }
          : pending,
      ]),
    }),
  )
  await page.route("**/api/v1/proposals/*/undo", (route) => {
    calls.push("undo")
    return route.fulfill({
      json: { id: "x", name: "x", owner_id: "x", sheet: {} },
    })
  })
  await page.route("**/api/v1/proposals/*/accept", (route) => {
    calls.push("accept")
    return route.fulfill({
      json: { id: "x", name: "x", owner_id: "x", sheet: {} },
    })
  })
  await newProfile(page, `Trovati ${Date.now()}`)
  await page.getByTestId("file-input").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4"),
  })
  const found = page.getByRole("dialog", { name: "Dati trovati nei documenti" })
  await expect(found.getByTestId("riquadro-documento")).toHaveCount(2)
  await expect(found).toContainText("Archiviato come Lavoro_CV_Bianchi.pdf")
  await expect(found).toContainText("nessun dato inviato all'AI cloud")
  await found.getByRole("button", { name: "Annulla" }).click()
  await expect(found.getByText("tolto")).toBeVisible()
  await found.getByRole("button", { name: "Accetta" }).click()
  await expect(found.getByText("aggiunto")).toBeVisible()
  expect(calls).toEqual(["undo", "accept"])
})
