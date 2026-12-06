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
  await page.getByRole("button", { name: "Assistente", exact: true }).click()
  await page.getByLabel("Scrivi all'assistente").fill(text)
  await page.getByRole("button", { name: "Invia" }).click()
}

test("pannello laterale: si apre dall'icona, Esc lo chiude, la pagina resta sotto", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("button", { name: "Assistente", exact: true }).click()
  const panel = page.getByRole("dialog", { name: "Assistente" })
  await expect(panel).toBeVisible()
  await expect(panel.getByLabel("Scrivi all'assistente")).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(panel).toBeHidden()
  await expect(
    page.getByRole("button", { name: "Assistente", exact: true }),
  ).toBeFocused()
})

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
  const state = await mockChat(page, [
    answer({
      tipo: "candidati",
      etichetta: "Candidati a Carrellista",
      job_id: "j1",
    }),
  ])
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

test("simulazione colloquio", async ({ page }) => {
  const app = {
    id: "a1",
    job_id: "j1",
    title: "Magazziniere",
    company: "Acme Finta",
    recipient: null,
    channel: "email",
    status: "colloquio",
    reason: null,
    sent_at: "2026-11-01T09:00:00Z",
    attachments: [],
    followup_draft: null,
    followup_sent_at: null,
    interview_at: null,
    interview_location: null,
    status_manual: false,
  }
  const msg = (id: string, role: string, content: string, data: object) => ({
    id,
    role,
    content,
    data,
    created_at: `2026-11-09T10:00:0${id.length}Z`,
  })
  let messages: object[] = []
  await page.route("**/api/v1/profiles/*/applications", (r) =>
    r.fulfill({ json: [app] }),
  )
  await page.route("**/api/v1/profiles/*/notifications*", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/applications/a1/**", (r) => {
    if (r.request().url().endsWith("/simulation")) {
      messages = [
        msg("q1", "assistant", "Domanda 1?", { domanda: "Domanda 1?" }),
      ]
      return r.fulfill({
        json: {
          id: "s1",
          kind: "simulazione",
          application_id: "a1",
          title: "Simulazione",
          created_at: "2026-11-09T10:00:00Z",
          updated_at: "2026-11-09T10:00:00Z",
        },
      })
    }
    return r.fulfill({
      json: /\/(events|debrief)$/.test(r.request().url()) ? [] : null,
    })
  })
  await page.route("**/api/v1/conversations/s1/messages", (r) =>
    r.fulfill({ json: messages }),
  )
  await page.route("**/api/v1/conversations/s1/answer", (r) => {
    const n = messages.filter(
      (m) => (m as { role: string }).role === "user",
    ).length
    const fine = n >= 1
    messages = [
      ...messages,
      msg(`u${n}`, "user", r.request().postDataJSON().text, {}),
      msg(
        `qq${n}`,
        "assistant",
        fine ? "Buona prova: allena gli esempi concreti." : "Domanda 2?",
        {
          fine,
          valutazione: { punti_forti: ["Chiaro"], da_migliorare: ["Esempi"] },
        },
      ),
    ]
    return r.fulfill({ json: messages[messages.length - 1] })
  })
  await page.route("**/api/v1/ai/estimate*", (route) =>
    route.fulfill({
      json: { eur: 0, local: true, available: true, text: "gratis, sul PC" },
    }),
  )
  await page.goto("/candidatura/colloquio/a1") // R8b: la simulazione sta nella testata della pagina del colloquio
  await page.getByRole("button", { name: "Simula 10 minuti" }).click()
  await page.getByRole("button", { name: "Inizia" }).click()
  await expect(page.getByText("Domanda 1?")).toBeVisible()
  await page.getByLabel("La tua risposta").fill("Ho lavorato in magazzino.")
  await page.getByRole("button", { name: "Rispondi" }).click()
  await expect(page.getByText("Domanda 2?")).toBeVisible()
  await expect(page.getByText("Bene: Chiaro").first()).toBeVisible()
  await page.getByLabel("La tua risposta").fill("Sono puntuale.")
  await page.getByRole("button", { name: "Rispondi" }).click()
  await expect(page.getByText("Buona prova")).toBeVisible()
  await expect(page.getByLabel("La tua risposta")).toBeDisabled()
})
