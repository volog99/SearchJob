import { expect, type Page, test } from "@playwright/test"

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

test("collega e verifica connettore", async ({ page }) => {
  const calls = await mock(page)
  await page.goto("/settings")
  await page.getByRole("tab", { name: "Connettori e plugin" }).click()
  await page.getByLabel("Nome", { exact: true }).fill("Posta finta")
  await page.getByLabel("Indirizzo").fill("https://mcp.example.com/mcp")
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
  await page.goto("/connettori")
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
  await page.goto("/connettori")
  page.once("dialog", (d) => d.dismiss())
  await page.getByRole("button", { name: "Esegui" }).click()
  expect(calls.some((c) => c.url.endsWith("/tools/invia/call"))).toBe(false)
  page.once("dialog", (d) => d.accept())
  await page.getByRole("button", { name: "Esegui" }).click()
  await expect
    .poll(() => calls.some((c) => c.url.endsWith("/tools/invia/call")))
    .toBe(true)
})

test("installa plugin ed esegui comando", async ({ page }) => {
  const calls = await mock(page, { plugins: [PLUGIN] })
  await page.goto("/settings")
  await page.getByRole("tab", { name: "Connettori e plugin" }).click()
  await page.getByLabel("Installa plugin (.zip)").setInputFiles({
    name: "plugin.zip",
    mimeType: "application/zip",
    buffer: Buffer.from("PK finto"),
  })
  await expect(page.getByText("Plugin installato")).toBeVisible()
  expect(
    calls.some((c) => c.method === "POST" && c.url.includes("/plugins")),
  ).toBe(true)
  await page.goto("/connettori")
  await page.getByLabel("Testo").fill("Un testo lungo da riassumere.")
  await page.getByRole("button", { name: "Esegui" }).click()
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
  await page.goto("/settings")
  await page.getByRole("tab", { name: "Connettori e plugin" }).click()
  await expect(
    page.getByRole("option", { name: "Locale (comando)" }),
  ).toHaveCount(0)
  await expect(page.getByLabel("Installa plugin (.zip)")).toHaveCount(0)
})
