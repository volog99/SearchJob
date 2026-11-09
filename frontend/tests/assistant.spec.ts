import { expect, type Page, test } from "@playwright/test"

const sse = (...events: object[]) =>
  events
    .map(
      (e) =>
        `event: ${(e as { type: string }).type}\ndata: ${JSON.stringify(e)}\n\n`,
    )
    .join("")

async function mockChat(page: Page, events: object[]) {
  const stream = sse(...events)
  const state: { messages: object[]; confirmed: string[] } = {
    messages: [],
    confirmed: [],
  }
  await page.route("**/api/v1/profiles/*/conversations", (route) =>
    route.fulfill({
      json: {
        id: "c1",
        kind: "chat",
        application_id: null,
        title: null,
        created_at: "2026-11-09T10:00:00Z",
        updated_at: "2026-11-09T10:00:00Z",
      },
    }),
  )
  await page.route("**/api/v1/conversations/c1/messages", (route) => {
    if (route.request().method() === "GET")
      return route.fulfill({ json: state.messages })
    const reply = events.find(
      (e) => (e as { type: string }).type === "message",
    ) as { message: object } | undefined
    state.messages = [
      {
        id: "u1",
        role: "user",
        content: route.request().postDataJSON().text,
        data: null,
        created_at: "2026-11-09T10:00:00Z",
      },
    ]
    if (reply) state.messages.push(reply.message)
    return route.fulfill({
      body: stream,
      headers: { "content-type": "text/event-stream" },
    })
  })
  await page.route("**/api/v1/chat-messages/*/confirm", (route) => {
    state.confirmed.push(route.request().url())
    state.messages = state.messages.map((m) =>
      (m as { id: string }).id === "a1"
        ? {
            ...m,
            data: {
              ...(m as { data: object }).data,
              confermata_il: "2026-11-09T10:01:00Z",
            },
          }
        : m,
    )
    return route.fulfill({ json: { tipo: "candidati", esito: "inviata" } })
  })
  return state
}

const answer = (proposta: object | null) => ({
  type: "message",
  message: {
    id: "a1",
    role: "assistant",
    content: "Hai una candidatura inviata.",
    data: { proposta, strumenti: ["candidature"] },
    created_at: "2026-11-09T10:00:01Z",
  },
})

async function ask(page: Page, text: string) {
  await page.goto("/")
  await page.getByRole("button", { name: "Apri assistente" }).click()
  await page.getByLabel("Scrivi all'assistente").fill(text)
  await page.getByRole("button", { name: "Invia" }).click()
}

test("chat risponde con passi", async ({ page }) => {
  await mockChat(page, [
    { type: "step", label: "Consulto le candidature…" },
    answer(null),
  ])
  await ask(page, "Quante candidature ho?")
  await expect(page.getByText("Consulto le candidature…")).toBeVisible()
  await expect(page.getByText("Hai una candidatura inviata.")).toBeVisible()
})

test("proposta confermata una volta", async ({ page }) => {
  const state = await mockChat(
    page,
    [
      answer({
        tipo: "candidati",
        etichetta: "Candidati a Carrellista",
        job_id: "j1",
      }),
    ],
  )
  await ask(page, "Candidami")
  await page.getByRole("button", { name: "Candidati a Carrellista" }).click()
  await expect(
    page.getByRole("button", { name: "Candidati a Carrellista" }),
  ).toHaveCount(0)
  expect(state.confirmed).toHaveLength(1)
})

test("errore provider mostrato", async ({ page }) => {
  await mockChat(page, [
    {
      type: "error",
      label: "Nessun provider AI collegato: aggiungine uno in Impostazioni",
    },
  ])
  await ask(page, "Ciao")
  await expect(page.getByText("Nessun provider AI collegato")).toBeVisible()
})
