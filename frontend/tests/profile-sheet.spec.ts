import { expect, type Page, test } from "@playwright/test"

// Profilo completo e dati entrati da soli (spec Fase 9 §2-§3).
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

test("scheda completa anche vuota e «Annulla» su un dato entrato da solo", async ({
  page,
}) => {
  let undone = false
  await page.route(
    "**/api/v1/profiles/*/proposals?status=automatica",
    (route) =>
      route.fulfill({
        json: undone
          ? []
          : [
              {
                id: "a1",
                profile_id: "p",
                patch: {
                  op: "add",
                  path: "skills",
                  value: { name: "Muletto" },
                },
                status: "automatica",
              },
            ],
      }),
  )
  await page.route("**/api/v1/proposals/a1/undo", (route) => {
    undone = true
    return route.fulfill({ json: { id: "p", name: "x", sheet: {} } })
  })
  await newProfile(page, `Scheda ${Date.now()}`)
  const sheet = page.getByTestId("scheda-completa")
  for (const title of [
    "Dati personali",
    "Esperienze",
    "Istruzione",
    "Lingue",
    "Patenti",
    "Disponibilità",
  ])
    await expect(sheet.getByRole("heading", { name: title })).toBeVisible()
  const recent = page.getByTestId("ultimi-dati")
  await expect(recent).toContainText("Muletto")
  await recent.getByRole("button", { name: "Annulla" }).click()
  await expect(recent).toHaveCount(0)
  expect(undone).toBe(true)
})

test("«Visualizza CV» apre l'anteprima e avvisa se il CV non è aggiornato", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/cv/status", (route) =>
    route.fulfill({
      json: {
        outdated: true,
        cv: {
          id: "c1",
          profile_id: "p",
          style: "moderno",
          lang: "it",
          version: 2,
          pdf_document_id: "d-cv",
          report: {},
          created_at: "2026-11-10T08:00:00Z",
        },
      },
    }),
  )
  await page.route("**/api/v1/documents/d-cv/view", (route) =>
    route.fulfill({ body: "%PDF-1.4 finto", contentType: "application/pdf" }),
  )
  await page.route("**/api/v1/documents/d-cv/data", (route) =>
    route.fulfill({ json: [] }),
  )
  await newProfile(page, `CV ${Date.now()}`)
  await expect(page.getByTestId("cv-non-aggiornato")).toContainText(
    "Si aggiorna da solo",
  )
  await page.getByRole("button", { name: "Visualizza CV" }).click()
  await expect(page.getByTestId("anteprima-documento")).toContainText(
    "CV moderno v2",
  )
})

test("lettera di presentazione: modifica, dati nuovi e «Adatta a un annuncio»", async ({
  page,
}) => {
  const letter = {
    id: "l1",
    profile_id: "p",
    kind: "generale",
    text: "Gentili responsabili,\n\nlavoro come carrellista.",
    edited: true,
    created_at: "2026-11-10T08:00:00Z",
    updated_at: "2026-11-10T08:00:00Z",
  }
  let adapted: unknown[] = []
  await page.route("**/api/v1/profiles/*/letter", (route) =>
    route.fulfill({
      json: {
        letter,
        adapted,
        has_data: true,
        outdated: true,
        cap_reached: false,
        estimate_eur: 0.01,
      },
    }),
  )
  await page.route("**/api/v1/profiles/*/jobs", (route) =>
    route.fulfill({
      json: [
        {
          job: {
            id: "j1",
            profile_id: "p",
            source: "manuale",
            status: "pronto",
            data: { title: "Carrellista", company: "Ditta Finta" },
          },
          match: null,
        },
      ],
    }),
  )
  await page.route("**/api/v1/profiles/*/letter/adapt", (route) => {
    adapted = [
      {
        ...letter,
        id: "l2",
        kind: "annuncio",
        job_id: "j1",
        text: "Per Ditta Finta.",
      },
    ]
    return route.fulfill({ json: adapted[0] })
  })
  await newProfile(page, `Lettera ${Date.now()}`)
  const card = page.getByTestId("lettera-profilo")
  await expect(card.getByLabel("Testo della lettera")).toHaveValue(
    /carrellista/,
  )
  await expect(card).toContainText(
    "la lettera modificata da te non si cambia da sola",
  )
  await expect(card.getByRole("button", { name: /Rigenera/ })).toBeVisible()
  await card.getByLabel("Adatta a un annuncio").selectOption("j1")
  await card.getByRole("button", { name: /^Adatta/ }).click()
  await expect(card).toContainText("Per: Carrellista — Ditta Finta")
})
