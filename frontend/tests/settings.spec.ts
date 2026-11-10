import { expect, test } from "@playwright/test"
import { createUser } from "./utils/privateApi.ts"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

const usage = (input: number, output: number, requests = 0) => ({
  month: {
    input_tokens: input,
    output_tokens: output,
    requests,
    calls: 3,
    cost_eur: 1.25,
  },
  total: {
    input_tokens: input * 2,
    output_tokens: output * 2,
    requests,
    calls: 9,
    cost_eur: 4,
  },
})

const KEYS = [
  {
    id: "k1",
    kind: "ai",
    service: "anthropic",
    service_name: "Anthropic (Claude)",
    group: "ai",
    label: "Personale",
    local: false,
    ok: true,
    offers: [{ id: "claude-x", label: "claude-x", ok: true, new: true }],
    balance: { value: 7.5, source: "stima", below_zero: false, low: false },
    usage: usage(86_000, 1_200_000),
    credit_loaded_eur: 10,
    credit_loaded_at: "2026-11-01T10:00:00Z",
  },
  {
    id: "k2",
    kind: "ai",
    service: "openai",
    service_name: "OpenAI",
    group: "ai",
    label: "Lavoro",
    local: false,
    ok: null,
    offers: [],
    balance: { source: null },
    usage: usage(0, 0),
  },
  {
    id: "k3",
    kind: "servizio",
    service: "adzuna",
    service_name: "Adzuna",
    group: "annunci",
    label: "Adzuna",
    ok: true,
    offers: [],
    balance: { source: null },
    usage: usage(0, 0, 42),
  },
]

test("Chiavi API: accanto al nome saldo e token del mese abbreviati", async ({
  page,
}) => {
  await page.route("**/api/v1/keys", (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: KEYS })
      : route.continue(),
  )
  await page.goto("/settings/sistema")
  await expect(page.getByRole("heading", { name: "Chiavi API" })).toBeVisible()
  await expect(page.getByTestId("stato-sistema")).toContainText(
    "Ultima ricerca",
  )
  const rows = page.getByTestId("riga-chiave")
  await expect(rows.nth(0)).toContainText("≈ 7,50 € (stima)")
  await expect(rows.nth(0)).toContainText("86 k in · 1,2 M out")
  await expect(rows.nth(1)).toContainText(
    "Saldo: inserisci il credito caricato",
  )
  await expect(rows.nth(2)).toContainText("42 richieste questo mese")
  // aperta: modelli con «nuovo», totale, chiamate e spesa del mese
  await rows
    .nth(0)
    .getByRole("button", { name: /Anthropic/ })
    .click()
  await expect(rows.nth(0).getByText("nuovo", { exact: true })).toBeVisible()
  await expect(rows.nth(0)).toContainText("Chiamate del mese: 3")
  await expect(rows.nth(0)).toContainText("Spesa del mese: 1,25 €")
})

test("aggiunge un provider locale dalle Chiavi API e lo elimina", async ({
  page,
}) => {
  await page.route("**/api/v1/keys/verify", (route) =>
    route.fulfill({
      json: { ok: true, reason: null, offers: [{ id: "qwen3:14b" }] },
    }),
  )
  await page.goto("/settings/sistema")
  const label = `PC di casa ${Date.now()}`
  await page.getByRole("button", { name: "Aggiungi chiave" }).click()
  await page.getByLabel("Servizio", { exact: true }).click()
  await page.getByRole("option", { name: /Ollama/ }).click()
  await page.getByLabel("Nome (facoltativo)").fill(label)
  await page.getByRole("button", { name: "Verifica", exact: true }).click()
  await expect(page.getByText("Chiave valida")).toBeVisible()
  await page.getByRole("button", { name: "Salva", exact: true }).click()
  const row = page.getByTestId("riga-chiave").filter({ hasText: label })
  await expect(row).toContainText("gratis")
  // il test non lascia dati: la chiave creata si elimina (errore n. 46)
  await row.getByRole("button", { expanded: false }).click()
  await row.getByRole("button", { name: /^Elimina / }).click()
  await row.getByRole("button", { name: "Elimina", exact: true }).click()
  await expect(page.getByText(label)).toHaveCount(0)
})

test("la ricerca apre la sezione ed evidenzia il campo", async ({ page }) => {
  await page.goto("/settings")
  await page.getByLabel("Cerca nelle impostazioni").fill("tetto")
  await page
    .getByRole("list", { name: "Risultati della ricerca" })
    .getByRole("button")
    .first()
    .click()
  await expect(page).toHaveURL(/\/settings\/[a-z]+#campo-/)
  await expect(page.locator(".ring-2").first()).toBeVisible()
})

test("cambia il livello dei ruoli AI", async ({ page }) => {
  await page.goto("/settings/ai")
  await page.getByLabel("Massima qualità").check()
  await expect(page.getByLabel("Massima qualità")).toBeChecked()
})

test("da configurare porta alle Chiavi API con il servizio già scelto", async ({
  page,
}) => {
  // il vecchio indirizzo «chiavi» (anche nei link del backend) porta a «Sistema» con il servizio
  await page.goto("/settings/chiavi?servizio=adzuna")
  await expect(page).toHaveURL(/\/settings\/sistema\?servizio=adzuna$/)
  await expect(page.getByLabel("App ID")).toBeVisible()
})

test("un numero non valido non si salva e dice cosa correggere", async ({
  page,
}) => {
  let puts = 0
  await page.route("**/api/v1/settings/app", (route) => {
    if (route.request().method() === "PUT") puts++
    return route.continue()
  })
  await page.goto("/settings/ricerca")
  await page.getByLabel("Soglia di punteggio").selectOption("altro")
  const field = page.getByLabel("Soglia di punteggio")
  await field.fill("7a")
  await field.blur()
  await expect(page.getByText(/Numero non valido/)).toBeVisible()
  expect(puts).toBe(0)
})

test("il ripristino del backup chiede conferma e dice cosa sovrascrive", async ({
  page,
}) => {
  let restores = 0
  await page.route("**/api/v1/backup/restore", (route) => {
    restores++
    return route.fulfill({ json: { ok: true } })
  })
  await page.goto("/settings/generale")
  await page.getByLabel("Master password").fill("password-finta")
  await page.getByLabel("File di backup").setInputFiles({
    name: "finto.sjbak",
    mimeType: "application/octet-stream",
    buffer: Buffer.from("finto"),
  })
  await page.getByRole("button", { name: "Ripristina" }).click()
  const dialog = page.getByRole("dialog")
  await expect(dialog).toContainText("Sostituisce tutti i dati attuali")
  await dialog.getByRole("button", { name: "Annulla" }).click()
  expect(restores).toBe(0)
})

test("notifiche: solo il canale in app, nessun segnaposto «in arrivo»", async ({
  page,
}) => {
  await page.goto("/settings/notifiche")
  await expect(page.getByText("Gli eventi accesi compaiono")).toBeVisible()
  await expect(page.getByText("in arrivo")).toHaveCount(0)
  await expect(
    page.getByRole("switch", { name: "Chiave API non valida: in app" }),
  ).toBeVisible()
})

test.describe("utente non amministratore", () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test("vede chi gestisce le chiavi e non chiama /keys", async ({ page }) => {
    const email = randomEmail()
    const password = randomPassword()
    await createUser({ email, password })
    let keyCalls = 0
    await page.route("**/api/v1/keys", (route) => {
      keyCalls++
      return route.continue()
    })
    await logInUser(page, email, password)
    await page.goto("/settings/ai")
    await expect(
      page.getByText("Le chiavi API le gestisce l'amministratore."),
    ).toBeVisible()
    expect(keyCalls).toBe(0)
  })
})

test("verifica di una chiave AI: icone, leggenda e «Cosa userebbe SearchJob»", async ({
  page,
}) => {
  await page.route("**/api/v1/keys/verify", (route) =>
    route.fulfill({
      json: {
        ok: true,
        reason: null,
        offers: [
          {
            id: "claude-opus-5-5",
            ok: true,
            in_catalog: true,
            caps: ["visione", "strumenti"],
            cost: "€€€",
            best_for: ["scrittura"],
            star: ["scrittura"],
          },
          { id: "modello-x", ok: true, in_catalog: false, caps: [] },
        ],
        would_use: [{ role: "Copywriter", model: "claude-opus-5-5" }],
      },
    }),
  )
  await page.goto("/settings/sistema")
  await page.getByRole("button", { name: "Aggiungi chiave" }).click()
  await page.getByLabel("Servizio", { exact: true }).click()
  await page.getByRole("option", { name: /Anthropic/ }).click()
  await page.getByLabel("Chiave", { exact: true }).fill("sk-ant-finta")
  await page.getByRole("button", { name: "Verifica", exact: true }).click()
  await expect(page.getByText("Leggenda:")).toBeVisible()
  await expect(
    page.getByRole("img", {
      name: "Scrivere lettere e CV (il migliore dell'elenco)",
    }),
  ).toBeVisible()
  await expect(page.getByText("caratteristiche non note")).toBeVisible()
  await expect(
    page.getByText("Cosa userebbe SearchJob con questa chiave"),
  ).toBeVisible()
  await expect(page.getByText("Copywriter")).toBeVisible()
})

test("chiave nel campo sbagliato: suggerisce il servizio giusto", async ({
  page,
}) => {
  await page.goto("/settings/sistema")
  await page.getByRole("button", { name: "Aggiungi chiave" }).click()
  await page.getByLabel("Servizio", { exact: true }).click()
  await page
    .getByRole("option", { name: /OpenAI/ })
    .first()
    .click()
  await page
    .getByLabel("Chiave", { exact: true })
    .fill(" 'sk-ant-api03-finta'\n")
  await expect(page.getByText(/Sembra una chiave Anthropic/)).toBeVisible()
  await page.getByRole("button", { name: /Usala per Anthropic/ }).click()
  await expect(page.getByText(/Sembra una chiave/)).toHaveCount(0)
  await expect(page.getByLabel("Chiave", { exact: true })).toHaveValue(
    /sk-ant-api03-finta/,
  ) // il valore resta: si sposta solo il servizio
})
