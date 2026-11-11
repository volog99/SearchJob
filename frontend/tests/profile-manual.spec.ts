import { expect, type Page, test } from "@playwright/test"
import { createFromSwitcher } from "./utils/profiles"

// Scheda compilata a mano (spec 2026-11-10 §1): moduli, «inserito da te», 409, documenti illeggibili.
async function newProfile(page: Page, name: string) {
  await page.goto("/profilo")
  const create = page.getByRole("button", { name: "Crea profilo" })
  await expect(create.or(page.getByLabel("Profilo attivo"))).toBeVisible()
  if (await create.isVisible()) {
    await page.getByLabel("Nome e cognome").fill(name)
    await create.click()
  } else {
    await createFromSwitcher(page, name) // senza nome completo: «Usa "<nome>"» nei Dati personali
  }
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible()
}

test("«+ Aggiungi» un'esperienza con due punti e «Lavoro qui ancora»", async ({
  page,
}) => {
  await newProfile(page, `Mano ${Date.now()}`)
  const sheet = page.getByTestId("scheda-completa")
  await sheet.getByRole("button", { name: "Aggiungi esperienza" }).click()
  const form = page.getByTestId("modulo-work")
  await form.getByLabel("Azienda").fill("Alfa Srl")
  await form.getByLabel("Ruolo").fill("Magazziniere")
  await form.getByLabel("Dal").fill("2022-03")
  await form.getByLabel("Lavoro qui ancora").click()
  await form.getByRole("button", { name: "Aggiungi punto" }).click()
  await form.getByLabel("Cosa facevi 1").fill("Carico e scarico")
  await form.getByRole("button", { name: "Aggiungi punto" }).click()
  await form.getByLabel("Cosa facevi 2").fill("Inventario")
  await form.getByRole("button", { name: "Salva" }).click()
  await expect(form).toHaveCount(0)
  await expect(page.getByText("Salvato")).toBeVisible()
  await expect(sheet).toContainText("Magazziniere — Alfa Srl")
  await expect(sheet).toContainText("mar 2022 – oggi") // date italiane (G20)
  await expect(sheet.getByText("inserito da te").first()).toBeVisible()
})

test("con un 409 il messaggio compare e il modulo resta aperto", async ({
  page,
}) => {
  await newProfile(page, `Conflitto ${Date.now()}`)
  await page.route("**/api/v1/profiles/*/sheet/skills/items", (route) =>
    route.fulfill({
      status: 409,
      json: {
        detail:
          "La scheda è cambiata nel frattempo (per esempio per un documento appena letto). Riapri la voce e riprova.",
      },
    }),
  )
  const sheet = page.getByTestId("scheda-completa")
  await sheet.getByRole("button", { name: "Aggiungi competenza" }).click()
  const form = page.getByTestId("modulo-skills")
  await form.getByLabel("Nome").fill("Muletto")
  await form.getByRole("button", { name: "Salva" }).click()
  await expect(form.getByRole("alert")).toContainText(
    "La scheda è cambiata nel frattempo",
  )
  await expect(form).toBeVisible()
})

test("?modifica=basics apre i Dati personali; il nome resta dell'utente", async ({
  page,
}) => {
  const name = `Mario Finto ${Date.now()}`
  await newProfile(page, name)
  await page.goto("/profilo?modifica=basics")
  const form = page.getByTestId("modulo-basics")
  const use = form.getByRole("button", { name: `Usa "${name}"` })
  // profilo creato dal selettore: nome vuoto e pulsante «Usa»; il modulo si carica un attimo dopo
  await expect(async () => {
    if (await use.isVisible()) await use.click()
    await expect(form.getByLabel("Nome e cognome")).toHaveValue(name, {
      timeout: 500,
    })
  }).toPass()
  await expect(use).toHaveCount(0)
  await form.getByLabel("Telefono").fill("333 0000000")
  await form.getByRole("button", { name: "Salva" }).click()
  await expect(form).toHaveCount(0)
  await expect(page).not.toHaveURL(/modifica=/)
  await expect(page.getByTestId("scheda-completa")).toContainText("333 0000000")
})

test("documento illeggibile: «Inserisci i dati a mano» apre la scelta e il modulo", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/archive", (route) =>
    route.fulfill({
      json: [
        {
          category: "attestati",
          warnings: {},
          documents: [
            {
              id: "d1",
              original_name: "scansione.jpg",
              archive_name: null,
              category: "attestati",
              doc_type: null,
              side: null,
              group_id: null,
              expiry: null,
              status: "da_verificare",
              status_message: "testo non leggibile",
              needs_manual: true,
              progress: 0,
              phase: null,
              created_at: "2026-11-10T10:00:00Z",
            },
          ],
        },
      ],
    }),
  )
  await newProfile(page, `Scansione ${Date.now()}`)
  const unreadable = page.getByTestId("documento-illeggibile")
  await expect(unreadable).toContainText(
    "Non riesco a leggere il testo di questo file.",
  )
  await unreadable
    .getByRole("button", { name: "Inserisci i dati a mano" })
    .click()
  await page.getByRole("button", { name: "Patente" }).click()
  const form = page.getByTestId("modulo-patenti")
  await expect(form).toBeVisible()
  await form.getByLabel("B", { exact: true }).click()
  await form.getByLabel("CQC").click()
  await form.getByRole("button", { name: "Salva" }).click()
  await expect(page.getByTestId("scheda-completa")).toContainText(
    "Patente B + CQC",
  )
})

test("al telefono il modulo è a tutto schermo", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 })
  await newProfile(page, `Telefono ${Date.now()}`)
  await page.goto("/profilo?modifica=work")
  const dialog = page.getByRole("dialog")
  await expect(dialog).toBeVisible()
  // l'animazione d'apertura (zoom) cambia la misura per qualche frame: si aspetta quella finale
  await expect.poll(async () => (await dialog.boundingBox())?.width).toBe(375)
  await expect.poll(async () => (await dialog.boundingBox())?.height).toBe(740)
})

test("lingua dal catalogo e patente con le categorie dell'art. 116", async ({
  page,
}) => {
  await newProfile(page, `Lingue ${Date.now()}`)
  const sheet = page.getByTestId("scheda-completa")
  await sheet.getByRole("button", { name: "Aggiungi lingua" }).click()
  const lingua = page.getByTestId("modulo-languages")
  await lingua.getByLabel("Lingua").click()
  await page.getByRole("combobox", { name: "Cerca" }).fill("English")
  await page
    .getByRole("option", { name: /Inglese/ })
    .first()
    .click()
  await lingua.getByLabel("Livello").selectOption("B2")
  await lingua.getByRole("button", { name: "Salva" }).click()
  await expect(sheet).toContainText("Inglese")
  await sheet.getByRole("button", { name: "Aggiungi patente" }).click()
  const patente = page.getByTestId("modulo-patenti")
  await expect(patente.getByLabel("D1E")).toBeVisible() // categorie complete
  await patente.getByLabel("C", { exact: true }).click()
  await patente.getByLabel("CQC").click()
  await patente.getByRole("button", { name: "Salva" }).click()
  await expect(sheet).toContainText("Patente C + CQC")
})
