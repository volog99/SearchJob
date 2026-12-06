// Qualità T3: flussi toccati dalle correzioni del frontend (F4, F8, F13, A2).
import { expect, test } from "@playwright/test"

const conversation = {
  id: "c9",
  kind: "chat",
  application_id: null,
  title: null,
  created_at: "2026-11-11T10:00:00Z",
  updated_at: "2026-11-11T10:00:00Z",
}

test("assistente: la conversazione resta dopo la chiusura del pannello (F4, A2)", async ({
  page,
}) => {
  let messages: object[] = []
  await page.route("**/api/v1/profiles/*/conversations", (route) =>
    route.fulfill({ json: conversation }),
  )
  await page.route("**/api/v1/conversations/c9/messages", (route) => {
    if (route.request().method() === "GET")
      return route.fulfill({ json: messages })
    messages = [
      {
        id: "u1",
        role: "user",
        content: "Ciao",
        data: null,
        created_at: "2026-11-11T10:00:00Z",
      },
      {
        id: "a1",
        role: "assistant",
        content: "Eccomi, dimmi pure.",
        data: null,
        created_at: "2026-11-11T10:00:01Z",
      },
    ]
    return route.fulfill({
      body: `event: message\ndata: ${JSON.stringify({ type: "message", message: messages[1] })}\n\n`,
      headers: { "content-type": "text/event-stream" },
    })
  })
  await page.goto("/")
  const open = page.getByRole("button", { name: "Assistente", exact: true })
  await open.click()
  await page.getByLabel("Scrivi all'assistente").fill("Ciao")
  await page.getByRole("button", { name: "Invia" }).click()
  const log = page.getByRole("log", { name: "Conversazione con l'assistente" })
  await expect(log).toContainText("Eccomi, dimmi pure.")
  await page.keyboard.press("Escape")
  await expect(log).toBeHidden()
  await open.click()
  await expect(log).toContainText("Eccomi, dimmi pure.")
})

test("assistente: se l'invio fallisce la domanda torna nel campo (F13)", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/conversations", (route) =>
    route.fulfill({ json: conversation }),
  )
  await page.route("**/api/v1/conversations/c9/messages", (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: [] })
      : route.fulfill({
          status: 500,
          json: { detail: "Servizio non disponibile" },
        }),
  )
  await page.goto("/")
  await page.getByRole("button", { name: "Assistente", exact: true }).click()
  const input = page.getByLabel("Scrivi all'assistente")
  await input.fill("Quante candidature ho?")
  await page.getByRole("button", { name: "Invia" }).click()
  await expect(page.getByText("Servizio non disponibile")).toBeVisible()
  await expect(input).toHaveValue("Quante candidature ho?")
})

test("appunti: lettura non riuscita, messaggio e «Riprova» (F13)", async ({
  page,
}) => {
  let fail = true
  await page.route("**/api/v1/notes/*", (route) =>
    fail && route.request().method() === "GET"
      ? route.fulfill({ status: 500, json: { detail: "Errore interno" } })
      : route.fallback(),
  )
  await page.goto("/")
  await page.getByRole("button", { name: "Appunti" }).click()
  const panel = page.getByTestId("notes-panel")
  await expect(
    panel.getByText("Non riesco a leggere gli appunti"),
  ).toBeVisible()
  fail = false
  await panel.getByRole("button", { name: "Riprova" }).click()
  await expect(panel.locator(".ProseMirror")).toBeVisible()
})

test("annunci: un'esportazione non riuscita mostra l'avviso (F8)", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/jobs/export*", (route) =>
    route.fulfill({
      status: 500,
      json: { detail: "Esportazione non riuscita" },
    }),
  )
  await page.goto("/annunci")
  // l'elenco si ricostruisce al primo arrivo dei dati e chiude il menu: si riapre finché la voce resta
  await page.getByRole("tablist", { name: "Filtra gli annunci" }).waitFor()
  await expect(async () => {
    await page.keyboard.press("Escape")
    await page.getByRole("button", { name: "Scarica", exact: true }).click()
    await page
      .getByRole("menuitem", { name: "Scarica CSV" })
      .click({ timeout: 5000 })
  }).toPass({ timeout: 25000 })
  await expect(page.getByText("Scaricamento non riuscito")).toBeVisible()
})
