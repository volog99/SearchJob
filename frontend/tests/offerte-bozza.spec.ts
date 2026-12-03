import { expect, type Page, test } from "@playwright/test"

import { gate } from "./utils/held"

// Risposta a un'offerta anche senza AI (spec Profilo a mano §3): dati e AI finti (route intercettate).
const APP = {
  id: "o1",
  job_id: "j",
  title: "Capo turno",
  company: "Orobica Food",
  recipient: null,
  channel: "email",
  status: "offerta",
  reason: null,
  sent_at: "2026-10-20T08:00:00Z",
  attachments: [],
}

async function mockOffer(page: Page, ai: boolean, saved: string | null) {
  const state = {
    bozza: saved,
    puts: [] as { bozza?: string }[],
    saving: gate(),
  }
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [APP] }),
  )
  await page.route("**/api/v1/profiles/*/offers/compare*", (route) =>
    route.fulfill({
      json: {
        columns: [
          {
            application_id: "o1",
            company: "Orobica Food",
            title: "Capo turno",
            details: { ral: 27000, origine: {}, bozza: state.bozza },
            ccnl: "CCNL non indicato",
            ccnl_status: null,
            welfare: 0,
            commute: null,
            expired: false,
            net_month: 1548,
          },
        ],
        best: {},
      },
    }),
  )
  await page.route("**/api/v1/ai/connections", (route) =>
    route.fulfill({ json: ai ? [{ id: "k1", provider: "finto" }] : [] }),
  )
  await page.route("**/api/v1/applications/o1/offer", async (route) => {
    const body = route.request().postDataJSON()
    state.puts.push(body)
    state.bozza = body.bozza?.trim() || null
    await state.saving.wait() // in sospeso finché il test non ha visto «Salvataggio…» (errore 319)
    return route.fulfill({ json: { application_id: "o1", ...state } })
  })
  await page.route("**/api/v1/applications/o1/offer/contacts", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/applications/o1/offer/draft", (route) =>
    route.fulfill({ json: { text: "Bozza dell'AI: grazie per la proposta." } }),
  )
  await page.goto("/offerte?ids=o1")
  await page.getByRole("button", { name: "Prepara risposta" }).click()
  return state
}

test("senza AI: si scrive, si salva da solo, si ritrova e si copia", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"])
  const state = await mockOffer(page, false, null)
  await expect(page.getByText("Nessuna AI collegata")).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Scrivi con l'AI" }),
  ).toHaveCount(0)
  const field = page.getByLabel("La tua risposta")
  await expect(field).toHaveAttribute("placeholder", /Si salva da sola/)
  await expect(page.getByRole("button", { name: "Copia" })).toBeDisabled()
  await field.fill("Grazie, accetto a 28.000 €.")
  await expect(page.getByText("Salvataggio…")).toBeVisible()
  state.saving.release()
  await expect(page.getByText("Salvato", { exact: true })).toBeVisible()
  expect(state.puts.at(-1)).toEqual({ bozza: "Grazie, accetto a 28.000 €." })
  await page.getByRole("button", { name: "Copia" }).click()
  await expect(page.getByRole("button", { name: "Copiato" })).toBeVisible()
  await page.getByRole("button", { name: "Chiudi", exact: true }).click()
  await expect(field).toHaveCount(0)
  await page.getByRole("button", { name: "Prepara risposta" }).click()
  await expect(page.getByLabel("La tua risposta")).toHaveValue(
    "Grazie, accetto a 28.000 €.",
  )
})

test("con l'AI: chiede conferma prima di sostituire il testo", async ({
  page,
}) => {
  const state = await mockOffer(page, true, "Il mio testo scritto a mano.")
  state.saving.release() // qui non si guarda «Salvataggio…»
  const field = page.getByLabel("La tua risposta")
  await expect(field).toHaveValue("Il mio testo scritto a mano.")
  await page.getByRole("button", { name: "Scrivi con l'AI" }).click()
  await expect(
    page.getByText("Sostituire il tuo testo con una bozza scritta dall'AI?"),
  ).toBeVisible()
  await page.getByRole("button", { name: "Annulla" }).click()
  await expect(field).toHaveValue("Il mio testo scritto a mano.")
  await page.getByRole("button", { name: "Scrivi con l'AI" }).click()
  await page.getByRole("button", { name: "Conferma" }).click()
  await expect(field).toHaveValue(/Bozza dell'AI/)
  await expect(page.getByText("Salvato", { exact: true })).toBeVisible()
  expect(state.puts.at(-1)?.bozza).toContain("Bozza dell'AI")
})
