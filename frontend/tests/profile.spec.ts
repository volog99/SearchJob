import { expect, type Page, test } from "@playwright/test"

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

test("nuovo profilo vuoto mostra pagina senza errori e avviso contatti mancanti", async ({
  page,
}) => {
  const errors: string[] = []
  page.on("pageerror", (e) => errors.push(e.message))
  await newProfile(page, `Vuoto ${Date.now()}`)
  await expect(
    page.getByText("Aggiungi email e telefono per le candidature"),
  ).toBeVisible()
  await expect(page.getByText("Nessun documento caricato.")).toBeVisible()
  expect(errors).toEqual([])
})

test("carica cv e accetta proposta", async ({ page }) => {
  let accepted = false
  const proposal = {
    id: "11111111-1111-1111-1111-111111111111",
    profile_id: "x",
    patch: {
      op: "add",
      path: "work",
      value: { name: "Logistica Nord", position: "Carrellista" },
    },
    status: "in_attesa",
  }
  await page.route("**/api/v1/profiles/*/documents*", (route) =>
    route.request().method() === "POST"
      ? route.fulfill({
          json: [
            {
              id: "d1",
              original_name: "cv.pdf",
              status: "caricato",
              created_at: "2026-11-08T10:00:00",
            },
          ],
        })
      : route.continue(),
  )
  // la finestra «Dati trovati» resta chiusa: qui si prova l'elenco delle proposte nel Profilo
  await page.route("**/api/v1/profiles/*/uploads/*", (route) =>
    route.fulfill({ json: { done: false, documents: [] } }),
  )
  await page.route("**/api/v1/profiles/*/proposals*", (route) =>
    route.fulfill({ json: accepted ? [] : [proposal] }),
  )
  await page.route("**/api/v1/proposals/*/accept", (route) => {
    accepted = true
    return route.fulfill({
      json: { id: "x", name: "x", owner_id: "x", sheet: {} },
    })
  })
  await newProfile(page, `Cv ${Date.now()}`)
  await page.getByTestId("file-input").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4"),
  })
  await expect(page.getByText("1 documenti caricati")).toBeVisible()
  await expect(page.getByText("Aggiungi esperienza")).toBeVisible()
  await page.getByRole("button", { name: "Accetta" }).click()
  await expect(page.getByText("Aggiungi esperienza")).toBeHidden()
})

test("preferenze azzera tutto e salva", async ({ page }) => {
  await newProfile(page, `Pref ${Date.now()}`)
  await page.getByRole("link", { name: "Modifica preferenze" }).click()
  // CatalogPicker: si cerca, si sceglie la voce (o il valore proprio), si chiude con Esc
  await page.getByLabel("Ruoli che mi interessano").click()
  for (const role of ["Magazziniere", "Carrellista"]) {
    await page.getByRole("combobox", { name: "Cerca" }).fill(role)
    await page
      .getByRole("option", { name: new RegExp(role, "i") })
      .first()
      .click()
  }
  await page.keyboard.press("Escape")
  await page.getByRole("button", { name: "Salva", exact: true }).click()
  await expect(page.getByText("Preferenze salvate")).toBeVisible()
  await page.reload()
  for (const role of ["Magazziniere", "Carrellista"])
    await expect(
      page.getByRole("button", { name: new RegExp(`Rimuovi ${role}`, "i") }),
    ).toBeVisible()
  await page.getByRole("button", { name: "Azzera tutto" }).click()
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Azzera tutto" })
    .click()
  await expect(page.getByRole("button", { name: /^Rimuovi / })).toHaveCount(0)
})

test("genera CV: stile ATS consigliato e controllo dei filtri online", async ({
  page,
}) => {
  let sent: { style?: string } = {}
  await page.route("**/api/v1/profiles/*/cv", (route) => {
    if (route.request().method() !== "POST") return route.continue()
    sent = route.request().postDataJSON()
    return route.fulfill({
      json: {
        id: "c1",
        profile_id: "x",
        style: "ats",
        version: 1,
        report: {
          ats_pdf: {
            score: 100,
            caps: [],
            warnings: [
              "Metti il cognome nel nome del file (es. CV_Bianchi.pdf).",
            ],
            checks: [{ text: "Testo leggibile dai filtri", ok: true }],
          },
        },
      },
    })
  })
  await newProfile(page, `Ats ${Date.now()}`)
  await expect(page.getByLabel("Stile del CV")).toHaveValue("ats")
  await page.getByLabel("Stile del CV").selectOption("europass")
  await expect(page.getByText("Europass ha due colonne")).toBeVisible()
  await page.getByLabel("Stile del CV").selectOption("ats")
  await page.getByRole("button", { name: "Genera CV" }).click()
  const check = page.getByTestId("controllo-ats")
  await expect(check).toContainText("100/100")
  await expect(check).toContainText("✓ Testo leggibile dai filtri")
  expect(sent.style).toBe("ats")
})
