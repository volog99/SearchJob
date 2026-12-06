import { expect, test } from "@playwright/test"

import { newProfile } from "./utils/profiles"

// Studio «Crea CV» (spec Fase 11 §D–E): anteprima mentre si scrive, sezioni nascoste e riordinate, punteggio ATS.

test("studio CV: anteprima, sezioni, salvataggio e punteggio ATS", async ({
  page,
}) => {
  await newProfile(page, `Studio ${Date.now()}`)
  await page.getByRole("link", { name: "CV", exact: true }).click()
  await expect(page.getByRole("heading", { name: "Crea CV" })).toBeVisible()
  const preview = page.frameLocator('[data-testid="anteprima-cv"]')
  await page.getByLabel("Titolo", { exact: true }).fill("Carrellista")
  await page
    .getByLabel("Profilo", { exact: true })
    .fill("Carrellista con patentino")
  await expect(preview.getByText("Carrellista con patentino")).toBeVisible()
  // «Profilo» trascinato sotto «Competenze», poi nascosto
  const from = await page
    .getByRole("button", { name: "Sposta Profilo" })
    .boundingBox()
  const to = await page.getByTestId("sezione-cv").nth(1).boundingBox()
  if (!from || !to) throw new Error("sezioni non visibili")
  // hover() aspetta che la maniglia riceva davvero il puntatore (errore 306)
  await page.getByRole("button", { name: "Sposta Profilo" }).hover()
  await page.mouse.down()
  await page.mouse.move(from.x + from.width / 2, to.y + to.height / 2, {
    steps: 12,
  })
  // dnd-kit scarta i clic per 50 ms dopo il rilascio; l'anteprima riparte 500 ms dopo il cambio di ordine,
  // quindi alla sua richiesta il blocco è già tolto e il clic arriva (prima si ripeteva il clic a tempo)
  const previewAfterDrop = page.waitForRequest("**/cv/preview")
  await page.mouse.up()
  await expect(page.getByTestId("sezione-cv").nth(1)).toContainText("Profilo")
  await previewAfterDrop
  const show = page.getByRole("switch", { name: "Mostra Profilo" })
  await show.click()
  await expect(show).not.toBeChecked()
  await expect(preview.getByText("Carrellista con patentino")).toBeHidden()
  // si salva da solo; «Salvato alle» compare anche nella barra di stato: si guarda solo l'indicatore (errore 315)
  await expect(page.getByTestId("stato-salvataggio")).toContainText(
    "Salvato alle",
  )
  await page.getByRole("tab", { name: "Filtri online (ATS)" }).click()
  await page.getByLabel("Confronta con un annuncio").selectOption("__testo__")
  await page
    .getByLabel("Testo dell'annuncio")
    .fill("Carrellista\nRequisiti:\n- WMS\n- Patente C")
  await page.getByRole("button", { name: "Calcola la corrispondenza" }).click()
  const score = page.getByTestId("punteggio-ats")
  await expect(score).toContainText("Corrispondenza")
  await expect(score).toContainText("wms")
  await page.reload()
  await page.getByLabel("Titolo", { exact: true }).waitFor()
  await expect(page.getByLabel("Titolo", { exact: true })).toHaveValue(
    "Carrellista",
  )
  await expect(
    page.getByRole("switch", { name: "Mostra Profilo" }),
  ).not.toBeChecked()
})

test("rafforza il CV con le domande e «Lo so fare» dal controllo ATS", async ({
  page,
}) => {
  let accepted = false
  await page.route("**/api/v1/profiles/*/cv/enrich/questions", (route) =>
    route.fulfill({
      json: [
        {
          esperienza: "exp_0",
          titolo: "Carrellista — Logistica Nord",
          domanda: "Quanti pallet movimentavi in un turno?",
          esempio: "es. 120",
        },
      ],
    }),
  )
  await page.route("**/api/v1/profiles/*/cv/enrich/points", (route) =>
    route.fulfill({
      json: {
        discarded: 1,
        proposals: [
          {
            id: "p1",
            profile_id: "x",
            status: "in_attesa",
            patch: {
              op: "update",
              path: "work/0",
              value: { highlights: ["Caricati 120 pallet al giorno"] },
            },
          },
        ],
      },
    }),
  )
  await page.route("**/api/v1/proposals/*/accept", (route) => {
    accepted = true
    return route.fulfill({
      json: { id: "x", name: "x", owner_id: "x", sheet: { work: [] } },
    })
  })
  await newProfile(page, `Rafforza ${Date.now()}`)
  await page.goto("/cv")
  await page.route("**/api/v1/ai/estimate*", (route) =>
    route.fulfill({
      json: {
        eur: 0.02,
        local: false,
        available: true,
        text: "circa 2 centesimi",
      },
    }),
  )
  await page.reload()
  await page
    .getByRole("button", {
      name: "Rafforza il CV: fino a 6 domande (circa 2 centesimi)",
    })
    .click()
  const dialog = page.getByRole("dialog", { name: "Rafforza il CV" })
  await dialog
    .getByLabel("Quanti pallet movimentavi in un turno?")
    .fill("circa 120")
  await dialog.getByRole("button", { name: "Scrivi i punti nuovi" }).click()
  await expect(dialog.getByTestId("punti-nuovi")).toContainText(
    "Caricati 120 pallet al giorno",
  )
  await expect(dialog).toContainText("1 punti scartati")
  await dialog.getByRole("button", { name: "Accetta" }).click()
  await expect(dialog).toContainText("Punti aggiunti.")
  expect(accepted).toBe(true)
  await dialog.getByRole("button", { name: "Chiudi" }).first().click()
  // «Lo so fare» su una parola mancante, con il backend vero
  await page.getByRole("tab", { name: "Filtri online (ATS)" }).click()
  await page.getByLabel("Confronta con un annuncio").selectOption("__testo__")
  await page
    .getByLabel("Testo dell'annuncio")
    .fill("Magazziniere\nRequisiti:\n- SAP")
  await page.getByRole("button", { name: "Calcola la corrispondenza" }).click()
  await page.getByRole("button", { name: "Lo so fare" }).click()
  await expect(page.getByText("«sap» aggiunta alle competenze")).toBeVisible()
  await page.getByRole("button", { name: "Calcola la corrispondenza" }).click()
  await expect(page.getByTestId("punteggio-ats")).toContainText("Presenti: sap")
})
