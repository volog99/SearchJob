import { expect, test } from "@playwright/test"

import { newProfile } from "./utils/profiles"

// R6 (F43, F44): sezioni nuove, lingue con livello QCER, 1-2 pagine, modello per stampare, TXT, versioni,
// controllo ATS con un clic e «Rendi più concreto» con prima e dopo.

const API = `${process.env.VITE_API_URL}/api/v1`

test("CV: sezione nuova, lingua con livello, modello per stampare, TXT e pagine", async ({
  page,
}) => {
  await newProfile(page, `Sezioni ${Date.now()}`) // profilo vuoto: nulla si rompe
  await page.goto("/cv")
  const preview = page.frameLocator('[data-testid="anteprima-cv"]')
  await page.getByRole("button", { name: "Progetti", exact: true }).click()
  await page.getByRole("button", { name: "Aggiungi", exact: true }).click()
  await page
    .getByLabel("Progetti: Nome del progetto 1")
    .fill("Riordino del magazzino")
  await page
    .getByLabel("Progetti: Cosa hai fatto e con quale risultato 1")
    .fill("Nuova disposizione degli scaffali")
  await expect(preview.getByText("Riordino del magazzino")).toBeVisible()
  await page.getByRole("button", { name: "Lingue", exact: true }).click()
  await page.getByRole("button", { name: "Aggiungi una lingua" }).click()
  await page.getByLabel("Lingua 1", { exact: true }).fill("Inglese")
  await page.getByLabel("Livello di Inglese (QCER)").selectOption("B1")
  await expect(preview.getByText("Inglese (B1)")).toBeVisible()
  await page.getByRole("radio", { name: "Per stampare" }).click()
  await expect(
    page.getByText("Due colonne: bello su carta", { exact: false }),
  ).toBeVisible()
  await expect(preview.getByText("Riordino del magazzino")).toBeVisible()
  await page.getByRole("radio", { name: "1 pagina" }).click()
  await expect(page.getByRole("radio", { name: "1 pagina" })).toBeChecked()
  const download = page.waitForEvent("download")
  await page.getByRole("button", { name: "Scarica TXT" }).click()
  const file = await download
  expect(file.suggestedFilename()).toBe("CV.txt")
  await expect(page.getByTestId("stato-salvataggio")).toContainText(
    "Salvato alle",
  )
  await page.reload()
  await page.getByRole("button", { name: "Lingue", exact: true }).click()
  await expect(page.getByLabel("Lingua 1", { exact: true })).toHaveValue(
    "Inglese",
  )
  await expect(page.getByLabel("Livello di Inglese (QCER)")).toHaveValue("B1")
  await page.getByRole("button", { name: "Progetti", exact: true }).click()
  await expect(page.getByLabel("Progetti: Nome del progetto 1")).toHaveValue(
    "Riordino del magazzino",
  )
  await expect(page.getByRole("radio", { name: "1 pagina" })).toBeChecked()
})

// Due prove separate: ognuna avvia un suo Chromium nel backend (controllo e generazione) e su Windows in CI, con
// quattro prove in parallelo, un avvio può durare decine di secondi. In una prova sola i due avvii dividevano gli
// stessi 30 secondi del test e la generazione restava su «Genero…» (instabili.md, giro 1 parte 3/3).
test("CV: leggibilità ATS con un clic", async ({ page }) => {
  await newProfile(page, `Leggibilità ${Date.now()}`)
  await page.goto("/cv")
  await page.getByLabel("Titolo", { exact: true }).fill("Carrellista")
  await page.getByRole("tab", { name: "Filtri online (ATS)" }).click()
  await page.getByRole("button", { name: "Controlla la leggibilità" }).click()
  await expect(page.getByTestId("controllo-ats")).toContainText(
    "Lettura dei filtri online",
    { timeout: 30_000 }, // il primo PDF avvia Chromium: su Windows in CI supera i 5 secondi
  )
})

test("CV: genera, duplica ed elimina una versione", async ({ page }) => {
  test.slow() // attese da 30 s e da 20 s nel test: il tetto di 30 s le taglierebbe (triplica il tetto)
  await newProfile(page, `Versioni ${Date.now()}`)
  await page.goto("/cv")
  await page.getByLabel("Titolo", { exact: true }).fill("Carrellista")
  await page.getByRole("tab", { name: "Filtri online (ATS)" }).click()
  await page.getByRole("button", { name: "Genera PDF e DOCX" }).click()
  await expect(page.getByRole("button", { name: "Scarica PDF" })).toBeVisible({
    timeout: 30_000, // PDF e DOCX insieme: su Windows in CI superano i 5 secondi
  })
  await page.getByRole("tab", { name: "Versioni" }).click()
  const rows = page.getByTestId("versioni-cv").getByRole("listitem")
  await expect(rows).toHaveCount(1)
  await page
    .getByRole("button", { name: "Duplica CV ATS essenziale v1" })
    .click()
  await expect(rows).toHaveCount(2)
  await page
    .getByRole("button", { name: "Elimina CV ATS essenziale v1" })
    .click()
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Elimina" })
    .click()
  // «Elimina» resta spento finché il server risponde: con il backend occupato a fare PDF in Chromium su Windows
  // la risposta supera i 5 secondi di prova predefiniti (schermata del giro 2, parte 3/3 della PR E2E Windows)
  await expect(rows).toHaveCount(1, { timeout: 20_000 })
  await expect(rows.first()).toContainText("CV ATS essenziale v2")
})

test("«Rendi più concreto» chiede, non scrive senza risposta e mostra prima e dopo", async ({
  page,
}) => {
  const name = `Concreto ${Date.now()}`
  await newProfile(page, name)
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  const headers = { Authorization: `Bearer ${token}` }
  const list = await page.request.get(`${API}/profiles/`, { headers })
  const profile = (await list.json()).find(
    (p: { name: string }) => p.name === name,
  )
  const put = await page.request.put(
    `${API}/profiles/${profile.id}/sheet/work`,
    {
      headers,
      data: [
        {
          name: "Logistica Nord",
          position: "Carrellista",
          highlights: ["Carico e scarico merci"],
        },
      ],
    },
  )
  expect(put.ok()).toBeTruthy()
  let asked = ""
  let written = 0
  await page.route("**/api/v1/profiles/*/cv/enrich/questions*", (route) => {
    asked = route.request().url()
    return route.fulfill({
      json: [
        {
          esperienza: "exp_0",
          titolo: "Carrellista — Logistica Nord",
          domanda: "Quanti pallet in un turno?",
          esempio: "es. 120",
        },
      ],
    })
  })
  await page.route("**/api/v1/profiles/*/cv/enrich/points", (route) => {
    written += 1
    return route.fulfill({
      json: {
        discarded: 0,
        proposals: [
          {
            id: "p1",
            profile_id: "x",
            status: "in_attesa",
            patch: {
              op: "update",
              path: "work/0",
              value: {
                highlights: [
                  "Carico e scarico merci",
                  "Caricati 120 pallet in un turno",
                ],
              },
            },
          },
        ],
      },
    })
  })
  await page.route("**/api/v1/proposals/*/accept", (route) =>
    route.fulfill({
      json: { id: "x", name: "x", owner_id: "x", sheet: { work: [] } },
    }),
  )
  await page.goto("/cv")
  await page
    .getByRole("button", { name: "Esperienza professionale", exact: true })
    .click()
  await page.getByRole("button", { name: "Rendi più concreto" }).click()
  const dialog = page.getByRole("dialog", { name: "Rendi più concreto" })
  expect(asked).toContain("esperienza=exp_0")
  expect(asked).toContain("punto=")
  // senza risposta il pulsante resta spento e nulla viene scritto
  await expect(
    dialog.getByRole("button", { name: "Scrivi i punti nuovi" }),
  ).toBeDisabled()
  expect(written).toBe(0)
  await dialog.getByLabel("Quanti pallet in un turno?").fill("circa 120")
  await dialog.getByRole("button", { name: "Scrivi i punti nuovi" }).click()
  await expect(dialog.getByTestId("punti-prima")).toContainText(
    "Carico e scarico merci",
  )
  await expect(dialog.getByTestId("punti-dopo")).toContainText(
    "Caricati 120 pallet in un turno",
  )
  await expect(dialog.getByTestId("punti-dopo")).toContainText(
    "dalla tua risposta",
  )
})

test("«Ingrandisci» mostra il CV a grandezza naturale e si chiude con Esc", async ({
  page,
}) => {
  await newProfile(page, `Ingrandisci ${Date.now()}`)
  await page.goto("/cv")
  await page.waitForURL("**/cv")
  await expect(
    page.getByRole("switch", { name: /^Foto/ }), // l'interruttore ha il nome dall'etichetta
  ).toBeVisible()
  await page.getByLabel("Titolo", { exact: true }).fill("Carrellista")
  const open = page.getByRole("button", { name: "Ingrandisci l'anteprima" })
  await open.focus()
  await page.keyboard.press("Enter")
  const dialog = page.getByRole("dialog", { name: "Anteprima del CV" })
  await expect(dialog).toBeVisible()
  const big = dialog.getByTestId("anteprima-cv-grande")
  expect((await big.boundingBox())?.width ?? 0).toBeGreaterThanOrEqual(790)
  await expect(
    page
      .frameLocator('[data-testid="anteprima-cv-grande"]')
      .getByText("Carrellista"),
  ).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
  await expect(open).toBeFocused()
})
