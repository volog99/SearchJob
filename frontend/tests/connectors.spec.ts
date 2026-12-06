import { expect, type Page, test } from "@playwright/test"
import { gate } from "./utils/held"

const TOOLS = [
  {
    name: "cerca",
    description: "Cerca nella posta",
    read_only: true,
    input_schema: {
      properties: { testo: { type: "string" } },
      required: ["testo"],
    },
  },
  {
    name: "invia",
    description: "Invia un messaggio",
    read_only: false,
    input_schema: { properties: { testo: { type: "string" } } },
  },
]
const CONN = {
  id: "k1",
  name: "Posta finta",
  transport: "http",
  url: "https://mcp.example.com/mcp",
  command: null,
  enabled: true,
  tools: TOOLS,
  status: "ok",
  last_error: null,
  has_token: false,
  created_at: "2026-11-09T10:00:00Z",
}
const PLUGIN = {
  id: "p1",
  name: "testi",
  version: "1.0",
  description: "Comandi di testo",
  author: null,
  enabled: true,
  commands: [
    {
      id: "riassumi",
      titolo: "Riassumi un testo",
      ruolo: "riassunto",
      campi: [{ nome: "testo", etichetta: "Testo", tipo: "testo_lungo" }],
    },
  ],
  connectors: [],
  installed_at: "2026-11-09T10:00:00Z",
}

async function mock(
  page: Page,
  opts: { connectors?: object[]; plugins?: object[] } = {},
) {
  const calls: { url: string; method: string; body: unknown }[] = []
  const record = (r: import("@playwright/test").Route) =>
    calls.push({
      url: r.request().url(),
      method: r.request().method(),
      body: (() => {
        try {
          return r.request().postDataJSON()
        } catch {
          return null
        }
      })(),
    })
  await page.route("**/api/v1/connectors", (r) => {
    record(r)
    return r.fulfill({
      json:
        r.request().method() === "POST"
          ? { ...CONN, status: "da_verificare" }
          : (opts.connectors ?? []),
    })
  })
  await page.route("**/api/v1/connectors/k1/**", (r) => {
    record(r)
    if (r.request().url().endsWith("/verify")) return r.fulfill({ json: CONN })
    return r.fulfill({ json: { text: "Trovate 2 email", is_error: false } })
  })
  await page.route("**/api/v1/plugins*", (r) => {
    record(r)
    return r.fulfill({
      json: r.request().method() === "POST" ? PLUGIN : (opts.plugins ?? []),
    })
  })
  await page.route("**/api/v1/profiles/*/plugins/p1/commands/riassumi", (r) => {
    record(r)
    return r.fulfill({ json: { testo: "Riassunto pronto." } })
  })
  return calls
}

const GMAIL = {
  id: "gmail",
  label: "Gmail",
  description: "Invia le candidature dalla tua casella Gmail.",
  group: "Email",
  icon: "mail",
  tags: [],
  data: {
    tipo: "email",
    avvertenze: "Serve la verifica in due passaggi.",
    aiuto: "https://myaccount.google.com/apppasswords",
    campi: [
      { id: "indirizzo", etichetta: "Indirizzo email", tipo: "email" },
      { id: "password", etichetta: "Password per le app", tipo: "segreto" },
    ],
  },
}
const JOBSPY = {
  id: "jobspy",
  label: "JobSpy (Indeed)",
  description: "Legge gli annunci di Indeed Italia.",
  group: "Portali di lavoro",
  icon: "briefcase",
  tags: ["Termini d'uso"],
  data: {
    tipo: "fonte",
    campi: [],
    termini: {
      avviso: "I termini d'uso di Indeed vietano la lettura automatica.",
    },
  },
}
const CUSTOM = {
  id: "personalizzato",
  label: "Connettore personalizzato",
  description: "Un server MCP non in libreria.",
  group: "Altro",
  icon: "wrench",
  tags: [],
  data: { tipo: "personalizzato", campi: [] },
}

/** Libreria dei connettori, «Verifica»/«Salva», «Cerca con il sistema» e scelte sulle proposte, simulati. */
async function mockLibrary(page: Page) {
  const calls: { url: string; body: unknown }[] = []
  const record = (r: import("@playwright/test").Route) =>
    calls.push({ url: r.request().url(), body: r.request().postDataJSON() })
  await page.route(/\/api\/v1\/catalog\/connettori(\?|$)/, (r) =>
    r.fulfill({
      json: { items: [GMAIL, JOBSPY, CUSTOM], total: 3, system_search: "web" },
    }),
  )
  await page.route("**/api/v1/catalog/connettori/*/verify", (r) => {
    record(r)
    return r.fulfill({
      json: { ok: true, message: "Accesso riuscito a SMTP", tools: [] },
    })
  })
  await page.route("**/api/v1/catalog/connettori/*/save", (r) => {
    record(r)
    return r.fulfill({
      json: { kind: "email", id: "m1", message: "Account email salvato" },
    })
  })
  await page.route("**/api/v1/catalog/connettori/system-search", (r) =>
    r.fulfill({
      json: {
        mode: "web",
        proposals: [
          {
            label: "Calendario MCP",
            description: "Legge e crea eventi",
            source: "https://github.com/esempio/calendario-mcp",
            kind: "mcp_remoto",
            permissions: ["lettura", "scrittura"],
            risks: ["codice di terzi"],
          },
        ],
      },
    }),
  )
  await page.route("**/api/v1/catalog/connettori/proposals/*", (r) => {
    record(r)
    return r.fulfill({
      json: {
        id: "d1",
        owner_id: "u1",
        tipo: "connettori",
        key: "x",
        label: "Calendario MCP",
        status: "accepted",
      },
    })
  })
  return calls
}

async function openLibrary(page: Page, search: string) {
  await page.goto("/collegamenti")
  await page.getByLabel("Aggiungi connettore").click()
  await page.getByRole("combobox", { name: "Cerca" }).fill(search)
}

test("collega e verifica connettore", async ({ page }) => {
  const calls = await mock(page)
  await mockLibrary(page)
  await openLibrary(page, "personalizzato")
  await page.getByRole("option", { name: /Connettore personalizzato/ }).click()
  await page.getByLabel("Nome", { exact: true }).fill("Posta finta")
  await page
    .getByLabel("Indirizzo", { exact: true })
    .fill("https://mcp.example.com/mcp")
  await page.getByRole("button", { name: "Collega e verifica" }).click()
  await expect(
    page.getByText("Connettore collegato: 2 strumenti"),
  ).toBeVisible()
  expect(
    calls.find((c) => c.method === "POST" && c.url.endsWith("/connectors"))
      ?.body,
  ).toMatchObject({
    name: "Posta finta",
    transport: "http",
    url: "https://mcp.example.com/mcp",
  })
})

test("prova strumento in sola lettura", async ({ page }) => {
  const calls = await mock(page, { connectors: [CONN] })
  await page.goto("/collegamenti?tab=usa")
  await page.locator("#cerca-testo").fill("colloquio")
  await page.getByRole("button", { name: "Prova" }).click()
  await expect(page.getByTestId("risultato-strumento")).toHaveText(
    "Trovate 2 email",
  )
  expect(calls.find((c) => c.url.endsWith("/tools/cerca/call"))?.body).toEqual({
    args: { testo: "colloquio" },
  })
})

test("strumento con effetti chiede conferma", async ({ page }) => {
  const calls = await mock(page, { connectors: [CONN] })
  await page.goto("/collegamenti?tab=usa")
  await page.getByRole("button", { name: "Esegui", exact: true }).click()
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Annulla" })
    .click()
  expect(calls.some((c) => c.url.endsWith("/tools/invia/call"))).toBe(false)
  await page.getByRole("button", { name: "Esegui", exact: true }).click()
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Conferma" })
    .click()
  await expect
    .poll(() => calls.some((c) => c.url.endsWith("/tools/invia/call")))
    .toBe(true)
})

test("installa plugin ed esegui comando", async ({ page }) => {
  const calls = await mock(page, { plugins: [PLUGIN] })
  await page.goto("/collegamenti")
  await page.getByLabel("Installa plugin (.zip)").setInputFiles({
    name: "plugin.zip",
    mimeType: "application/zip",
    buffer: Buffer.from("PK finto"),
  })
  await expect(page.getByText("Plugin installato")).toBeVisible()
  expect(
    calls.some((c) => c.method === "POST" && c.url.includes("/plugins")),
  ).toBe(true)
  await page.goto("/collegamenti?tab=usa")
  await page.getByLabel("Testo").fill("Un testo lungo da riassumere.")
  await page.getByRole("button", { name: "Esegui", exact: true }).click()
  await expect(page.getByText('"testo": "Riassunto pronto."')).toBeVisible()
})

test("utente non admin non vede comando locale", async ({ page }) => {
  await mock(page)
  await page.route("**/api/v1/users/me", (r) =>
    r.fulfill({
      json: {
        id: "u2",
        email: "normale@example.com",
        full_name: "Utente",
        is_active: true,
        is_superuser: false,
      },
    }),
  )
  await mockLibrary(page)
  await openLibrary(page, "personalizzato")
  await page.getByRole("option", { name: /Connettore personalizzato/ }).click()
  await expect(page.getByLabel("Indirizzo", { exact: true })).toBeVisible()
  await expect(
    page.getByRole("option", { name: "Locale (comando)" }),
  ).toHaveCount(0)
  await expect(page.getByLabel("Installa plugin (.zip)")).toHaveCount(0)
})

test("Gmail dalla libreria: solo i campi richiesti, un solo «Collega»", async ({
  page,
}) => {
  await mock(page)
  const calls = await mockLibrary(page)
  await openLibrary(page, "gmail")
  await page.getByRole("option", { name: /Gmail/ }).click()
  const card = page.getByTestId("scheda-connettore")
  await expect(
    card.getByTestId("guida-gmail"), // per Gmail la guida in 3 passi sostituisce l'avviso
  ).toBeVisible()
  await expect(card.locator("input")).toHaveCount(2) // solo i campi richiesti
  await expect(card.getByLabel("Password per le app")).toHaveAttribute(
    "type",
    "password",
  )
  await card.getByLabel("Indirizzo email").fill("mario.rossi@example.com")
  await card.getByLabel("Password per le app").fill("finta-password")
  await card.getByRole("button", { name: "Collega" }).click()
  await expect(page.getByText("Account email salvato").first()).toBeVisible()
  const order = calls.map((c) => c.url.split("/").pop())
  expect(order.indexOf("verify")).toBeLessThan(order.indexOf("save")) // prima la verifica
  expect(calls.find((c) => c.url.endsWith("/gmail/save"))?.body).toMatchObject({
    values: {
      indirizzo: "mario.rossi@example.com",
      password: "finta-password",
    },
  })
})

test("JobSpy chiede la conferma dei termini", async ({ page }) => {
  await mock(page)
  const calls = await mockLibrary(page)
  await page.route(/\/api\/v1\/profiles\/?(\?.*)?$/, (r) =>
    r.fulfill({ json: [{ id: "pr1", owner_id: "u1", name: "Profilo prova" }] }),
  )
  await openLibrary(page, "jobspy")
  await page.getByRole("option", { name: /JobSpy/ }).click()
  const card = page.getByTestId("scheda-connettore")
  const save = card.getByRole("button", { name: "Collega" })
  await expect(save).toBeDisabled()
  await card.getByLabel(/vietano la lettura automatica/).check()
  await save.click()
  await expect
    .poll(() => calls.find((c) => c.url.endsWith("/jobspy/save"))?.body)
    .toMatchObject({ accept_terms: true, profile_id: "pr1" })
})

test("Cerca con il sistema: proposta aggiunta spenta", async ({ page }) => {
  const calls = await mock(page)
  const decisions = await mockLibrary(page)
  await openLibrary(page, "calendario")
  await page.getByRole("option", { name: "Cerca con il sistema" }).click()
  await expect(page.getByText("Permessi: lettura, scrittura")).toBeVisible()
  await expect(page.getByText("Rischi: codice di terzi")).toBeVisible()
  await page.getByRole("button", { name: "Aggiungi alla mia libreria" }).click()
  await expect(page.getByLabel("Nome", { exact: true })).toHaveValue(
    "Calendario MCP",
  )
  expect(
    decisions.find((c) => c.url.endsWith("/proposals/accept"))?.body,
  ).toMatchObject({ proposal: { label: "Calendario MCP" } })
  await page
    .getByLabel("Indirizzo", { exact: true })
    .fill("https://mcp.example.com/mcp")
  await page.getByRole("button", { name: "Collega e verifica" }).click()
  await expect(page.getByText(/Connettore aggiunto spento/)).toBeVisible()
  expect(
    calls.find((c) => c.method === "POST" && c.url.endsWith("/connectors"))
      ?.body,
  ).toMatchObject({ name: "Calendario MCP", enabled: false })
})

/** Risposta in sospeso finché il test non chiama `release()`: il secondo clic arriva di sicuro mentre la prima
 * richiesta è ancora in corso, senza ritardi fissi (errore 319). */
async function slow(page: Page, url: string | RegExp, json: object) {
  let count = 0
  const held = gate()
  await page.route(url, async (r) => {
    count += 1
    await held.wait()
    await r.fulfill({ json })
  })
  return { count: () => count, release: held.release }
}

test("doppio clic su Collega: una sola richiesta", async ({ page }) => {
  await mock(page)
  await mockLibrary(page)
  const saves = await slow(page, "**/api/v1/catalog/connettori/*/save", {
    kind: "email",
    id: "m1",
    message: "Account email salvato",
  })
  await openLibrary(page, "gmail")
  await page.getByRole("option", { name: /Gmail/ }).click()
  const card = page.getByTestId("scheda-connettore")
  await card.getByLabel("Indirizzo email").fill("mario.rossi@example.com")
  await card.getByLabel("Password per le app").fill("finta-password")
  await card.getByRole("button", { name: "Collega" }).dblclick()
  saves.release()
  await expect(page.getByText("Account email salvato").first()).toBeVisible()
  expect(saves.count()).toBe(1)
})

test("doppio clic su Installa e su Aggiungi: una sola richiesta", async ({
  page,
}) => {
  await mock(page)
  await mockLibrary(page)
  await page.route(/\/api\/v1\/catalog\/plugin(\?|$)/, (r) =>
    r.fulfill({
      json: {
        items: [
          {
            id: "testi",
            label: "Testi",
            description: "Comandi di testo",
            group: null,
            icon: null,
            tags: [],
            data: {},
          },
        ],
        total: 1,
        system_search: "web",
      },
    }),
  )
  const installs = await slow(page, "**/api/v1/plugins/library/*", PLUGIN)
  await page.goto("/collegamenti")
  // La scheda MCP sopra la libreria si riempie dopo: prima che la pagina smetta di spostarsi, il menù resterebbe
  // fuori dallo schermo (errore 521)
  await page.getByText('"mcpServers"').waitFor()
  await page.getByLabel("Libreria dei plugin").click()
  await page.getByRole("option", { name: /Testi/ }).click()
  await page.getByRole("button", { name: "Installa", exact: true }).dblclick()
  installs.release()
  await expect(
    page.getByText("Plugin installato dalla libreria").first(),
  ).toBeVisible()
  expect(installs.count()).toBe(1)

  const decisions = await slow(
    page,
    "**/api/v1/catalog/connettori/proposals/*",
    { id: "d1", status: "accepted" },
  )
  await page.keyboard.press("Escape")
  await openLibrary(page, "calendario")
  await page.getByRole("option", { name: "Cerca con il sistema" }).click()
  await page
    .getByRole("button", { name: "Aggiungi alla mia libreria" })
    .dblclick()
  decisions.release()
  await expect(page.getByLabel("Nome", { exact: true })).toHaveValue(
    "Calendario MCP",
  )
  expect(decisions.count()).toBe(1)
})

test("connettore personalizzato: dopo un errore il modulo resta aperto", async ({
  page,
}) => {
  await mock(page)
  await mockLibrary(page)
  await page.route("**/api/v1/connectors", (r) =>
    r.fulfill({
      status: 422,
      json: {
        detail: "Serve un indirizzo https pubblico oppure http://localhost",
      },
    }),
  )
  await openLibrary(page, "personalizzato")
  await page.getByRole("option", { name: /Connettore personalizzato/ }).click()
  await page.getByLabel("Nome", { exact: true }).fill("Posta finta")
  await page
    .getByLabel("Indirizzo", { exact: true })
    .fill("http://192.168.1.5/mcp")
  await page.getByRole("button", { name: "Collega e verifica" }).click()
  await expect(
    page.getByText(/indirizzo https pubblico|Operazione non riuscita/).first(),
  ).toBeVisible()
  await expect(page.getByLabel("Nome", { exact: true })).toHaveValue(
    "Posta finta",
  )
  await expect(page.getByLabel("Indirizzo", { exact: true })).toHaveValue(
    "http://192.168.1.5/mcp",
  )
})
