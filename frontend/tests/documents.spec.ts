import { expect, test } from "@playwright/test"

import { newProfile } from "./utils/profiles"

// Documenti (spec Fase 9 §1): invio con avanzamento, anteprima nella pagina ed eliminazione con scelta sui dati.

test("carica, vede ed elimina un documento", async ({ page }) => {
  test.slow() // ha attese da 20 s nel test: il tetto di 30 s le taglierebbe (triplica il tetto, non allunga le attese)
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
  await expect(found).toContainText(/e archiviat/, { timeout: 20_000 }) // la finestra si apre già durante la lettura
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
  await expect(found.getByText("tolto", { exact: true })).toBeVisible()
  await found.getByRole("button", { name: "Accetta" }).click()
  await expect(found.getByText("aggiunto", { exact: true })).toBeVisible()
  expect(calls).toEqual(["undo", "accept"])
})

// Provider AI liberi §5.1: un documento «da confermare» non parte mai senza un clic; «Annulla» non avvia nulla.
// Nel dubbio (§5.3) anche «È un documento d'identità?»: senza risposta resta d'identità, «No» vale solo per lui.
test("documento da confermare: «Leggi con l'AI» chiede prima, «Annulla» non avvia nulla", async ({
  page,
}) => {
  const sent: string[] = []
  await page.route("**/api/v1/profiles/*/archive*", (route) =>
    route.fulfill({
      json: [
        {
          category: "altro",
          warnings: {},
          documents: [
            {
              id: "d9",
              original_name: "foto-documento.jpg",
              archive_name: null,
              category: null,
              doc_type: null,
              side: null,
              group_id: null,
              expiry: null,
              status: "da_confermare",
              status_message:
                "Si legge male e può essere un documento d'identità: per leggerlo con Claude serve la tua conferma",
              ocr_confidence: 31,
              read_method: "ocr",
              cloud_image_ok: false,
              phase: "da confermare",
              progress: 100,
              created_at: "2026-12-05T10:00:00",
              needs_manual: false,
            },
          ],
        },
      ],
    }),
  )
  await page.route("**/api/v1/documents/d9/analyze", (route) => {
    const body = route.request().postData() ?? ""
    sent.push(body)
    if (!body.includes("identita"))
      return route.fulfill({
        status: 409,
        json: {
          detail: "Serve la tua conferma",
          ask: "identita",
          provider: "Claude",
          in_doubt: true,
        },
      })
    return route.fulfill({
      json: { id: "t1", kind: "document.extract", status: "queued" },
    })
  })
  await newProfile(page, `Conferma ${Date.now()}`)
  const read = page.getByRole("button", { name: "Leggi con l'AI" })
  await read.waitFor()
  await read.click()
  const dialog = page.getByTestId("conferma-documento")
  await expect(dialog).toContainText("Claude (cloud)")
  await expect(dialog).toContainText("senza nome, codici e righe MRZ")
  await dialog.getByRole("button", { name: "Annulla" }).click()
  await expect(dialog).toBeHidden()
  expect(sent).toHaveLength(1) // solo la domanda al server: nessuna conferma, nessun lavoro
  await read.click()
  await dialog
    .getByRole("button", { name: "Invia solo il testo, questa volta" })
    .click()
  await expect(dialog).toBeHidden()
  const noAnswer = JSON.parse(sent[sent.length - 1])
  expect(noAnswer.consent).toEqual(["identita"])
  expect(noAnswer.is_identity).toBeUndefined() // nessuna risposta: il server lo tratta come d'identità
  await read.click()
  await expect(dialog.getByTestId("domanda-identita")).toBeVisible()
  await dialog.getByRole("radio", { name: "No" }).click()
  await expect(dialog).toContainText("Sarà un documento normale")
  await dialog
    .getByRole("button", { name: "Invia solo il testo, questa volta" })
    .click()
  await expect(dialog).toBeHidden()
  const no = JSON.parse(sent[sent.length - 1])
  expect(no).toMatchObject({ consent: ["identita"], is_identity: false })
  await read.click()
  await expect(dialog.getByRole("radio", { name: "No" })).toHaveAttribute(
    "aria-checked",
    "false",
  ) // ogni apertura riparte senza risposta
})
