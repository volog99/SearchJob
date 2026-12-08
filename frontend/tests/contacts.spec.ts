import { expect, test } from "@playwright/test"
import { gate } from "./utils/held"

const uniquePhone = () =>
  `333 ${String(Date.now() % 10_000_000).padStart(7, "0")}`

test("contatti: voce nel menu, contatto con il solo telefono, filtri", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("link", { name: "Contatti" }).click()
  await expect(page.getByRole("heading", { name: "Contatti" })).toBeVisible()
  const phone = uniquePhone()
  const e164 = `+39${phone.replace(/\s/g, "")}`
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await page.getByLabel("Telefono").fill(phone)
  await page.getByRole("button", { name: "Salva" }).click()
  const row = page.getByRole("row", { name: new RegExp(`\\${e164}`) })
  await expect(row).toBeVisible()
  await page.getByRole("button", { name: "Non contattare" }).click()
  await expect(row).toHaveCount(0)
  await page.getByRole("button", { name: "Tutti" }).click()
  await page.getByPlaceholder("Cerca nome, azienda, email…").fill(e164)
  await expect(page.getByRole("row")).toHaveCount(2) // intestazione + contatto
})

test("contatti: scheda, Scrivi email con bozza, Segna chiamata, promemoria, blocco", async ({
  page,
}) => {
  let sends = 0
  await page.route("**/api/v1/contacts/*/draft", (r) =>
    r.fulfill({ json: { text: "Gentile Mario Finto,\n\nBozza di prova." } }),
  )
  await page.route("**/api/v1/contacts/*/email", (r) => {
    sends += 1
    return r.fulfill({
      json: {
        id: "e1",
        contact_id: "x",
        kind: "email_inviata",
        at: new Date().toISOString(),
      },
    })
  })
  await page.goto("/contatti")
  const phone = uniquePhone()
  const ts = Date.now()
  const name = `Mario Finto ${ts}`
  const email = `mario@ditta-${ts}.it` // dominio unico: il blocco dell'azienda non tocca altri test
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await page.getByLabel("Nome").fill(name)
  await page.getByLabel("Email").fill(email)
  await page.getByLabel("Telefono").fill(phone)
  await page.getByRole("button", { name: "Salva" }).click()
  await page.getByPlaceholder("Cerca nome, azienda, email…").fill(email)
  await page.getByRole("button", { name }).click() // nome unico: i «Mario Finto» dei giri precedenti restano
  const sheet = page.getByRole("dialog")
  await expect(
    sheet.getByRole("heading", { name: "Mario Finto" }),
  ).toBeVisible()

  await sheet.getByRole("button", { name: "Scrivi email" }).click()
  const write = page.getByRole("dialog", { name: "Scrivi email" })
  await write.getByRole("button", { name: "Bozza" }).click()
  await expect(write.getByLabel("Testo")).toHaveValue(/Bozza di prova/)
  await write.getByRole("button", { name: "Invia" }).dblclick()
  await expect(write).toHaveCount(0)
  expect(sends).toBe(1)

  await sheet.getByRole("button", { name: "Segna chiamata" }).click()
  const call = page.getByRole("dialog", { name: "Segna chiamata" })
  await call.getByLabel("Esito").fill("Richiamare lunedì")
  await call.getByRole("button", { name: "Salva" }).click()
  await expect(sheet.getByText("Richiamare lunedì")).toBeVisible()

  await sheet.getByLabel("Testo del promemoria").fill("Sentire Mario")
  await sheet.getByRole("button", { name: "Per oggi" }).click()
  // il promemoria sta nell'elenco e anche come «Prossimo passo» nel riepilogo
  await expect(sheet.getByTestId("contatto-riepilogo")).toContainText(
    "Sentire Mario",
  )
  await expect(
    sheet.getByText("Sentire Mario", { exact: false }).last(),
  ).toBeVisible()

  await sheet.getByRole("button", { name: "Non contattare" }).click()
  await expect(
    sheet.getByRole("button", { name: "Scrivi email" }),
  ).toBeDisabled()
  await expect(
    sheet.getByText("Ha chiesto di non essere contattato"),
  ).toBeVisible()

  await page.goto("/")
  await page
    .getByText(/Sentire Mario/)
    .first()
    .waitFor()

  // pulizia: i dati restano nel database di sviluppo tra un'esecuzione e l'altra
  await page.goto("/contatti")
  await page.getByPlaceholder("Cerca nome, azienda, email…").fill(email)
  await page.getByRole("button", { name }).click()
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Riattiva" })
    .click()
  await expect(
    page.getByRole("dialog").getByRole("button", { name: "Non contattare" }),
  ).toBeVisible()
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Elimina contatto" })
    .click()
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Conferma" })
    .click()
  await expect(page.getByRole("button", { name })).toHaveCount(0)
})

test("contatti: proposta di unione scartata con «Non sono la stessa persona»", async ({
  page,
}) => {
  const ts = Date.now()
  const name = `Omonimo ${ts}`
  await page.goto("/contatti")
  for (const email of [
    `a.${ts}@omonimi-${ts}.it`,
    `b.${ts}@omonimi-${ts}.it`,
  ]) {
    await page.getByRole("button", { name: "Aggiungi contatto" }).click()
    await page.getByLabel("Nome").fill(name)
    await page.getByLabel("Azienda").fill(`Omonimi ${ts}`)
    await page.getByLabel("Email").fill(email)
    await page.getByRole("button", { name: "Salva" }).click()
    await expect(page.getByRole("dialog")).toHaveCount(0)
  }
  const card = page.getByTestId("proposte-unione")
  await expect(card.getByText(name).first()).toBeVisible()
  await card
    .getByRole("button", { name: `Non sono la stessa persona: ${name}` })
    .first()
    .click()
  await expect(card.getByText(name)).toHaveCount(0)
})

test("contatti: il nuovo contatto compare anche se la prima lettura dell'elenco è ancora in corso", async ({
  page,
}) => {
  // la risposta della prima lettura parte dal server ma arriva alla pagina solo dopo il salvataggio (errore 317)
  const first = gate()
  let held = false
  await page.route(/\/address-book(\?|$)/, async (route) => {
    if (route.request().method() !== "GET" || held) return route.continue()
    held = true
    const response = await route.fetch()
    await first.wait()
    return route.fulfill({ response })
  })
  await page.goto("/contatti")
  await first.requested
  const ts = Date.now()
  const name = `Elena Lenta ${ts}`
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await page.getByLabel("Nome").fill(name)
  await page.getByLabel("Email").fill(`elena.${ts}@ditta-lenta.it`)
  await page.getByRole("button", { name: "Salva" }).click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  first.release()
  await expect(page.getByRole("button", { name })).toBeVisible()
})
