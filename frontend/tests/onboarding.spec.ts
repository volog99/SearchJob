import { expect, test } from "@playwright/test"

test("completa wizard saltando provider e cv arriva al profilo", async ({
  page,
}) => {
  test.slow() // ha un'attesa da 30 s nel test: il tetto di 30 s la taglierebbe (triplica il tetto, non allunga l'attesa)
  let initialized = false
  await page.route("**/api/v1/vault/status", (route) =>
    route.fulfill({ json: { initialized, unlocked: initialized } }),
  )
  await page.route("**/api/v1/vault/setup", (route) => {
    initialized = true
    return route.fulfill({ json: { initialized: true, unlocked: true } })
  })
  // nessun modello collegato da scegliere: il passo «Con quale AI leggere foto e siti» non compare
  await page.route("**/api/v1/ai/first-choice", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.goto("/")
  await page.getByText("Iniziamo con SearchJob").waitFor()
  await page
    .getByLabel("Master password (almeno 8 caratteri)")
    .fill("password-sicura-1")
  await page.getByLabel("Ripeti la master password").fill("password-sicura-1")
  await page.getByRole("button", { name: "Continua" }).click()
  // R7b: il CV si legge sul PC, senza AI, prima della scelta dell'AI
  await expect(page.getByText("Primo avvio · passo 1 di 4")).toBeVisible()
  await expect(page.getByRole("heading", { name: "Il tuo CV" })).toBeVisible()
  // una pagina a sé: niente barra laterale, e la barra di avanzamento ha 4 segmenti
  await expect(page.locator("[data-slot=sidebar]")).toHaveCount(0)
  await expect(page.getByTestId("segmento")).toHaveCount(4)
  await expect(page.getByRole("progressbar")).toHaveAttribute(
    "aria-valuenow",
    "1",
  )
  await page.getByTestId("file-input").setInputFiles({
    name: "cv-finto.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(
      "Marco Bianchi\nMagazziniere carrellista\nCell. 333 000 0000 - marco.bianchi@posta.esempio\nPatente B\n",
    ),
  })
  await expect(page.getByTestId("cv-letto")).toContainText(
    "Letto sul tuo PC, senza AI",
    { timeout: 30_000 },
  )
  await page.getByRole("button", { name: "Continua" }).click()
  await expect(page.getByText("Primo avvio · passo 2 di 4")).toBeVisible()
  await expect(
    page.getByRole("heading", { name: "Come usare l'AI" }),
  ).toBeVisible()
  await expect(page.getByTestId("via-chiave")).toBeVisible()
  await expect(page.getByTestId("via-locale")).toBeVisible()
  await expect(page.getByTestId("via-abbonamento")).toBeVisible()
  await expect(page.getByTestId("consiglio-ai")).toContainText(/memoria/) // F41
  await page.getByRole("button", { name: "Continua senza AI" }).click()
  await expect(page.getByText("Primo avvio · passo 3 di 4")).toBeVisible()
  await expect(page.getByLabel("Indirizzo di casa (facoltativo)")).toHaveValue(
    "",
  )
  await expect(page.getByLabel("Nome e cognome")).toHaveValue("Marco Bianchi")
  await expect(page.getByLabel("Email")).toHaveValue(
    "marco.bianchi@posta.esempio",
  )
  await expect(page.getByLabel("Telefono")).toHaveValue("333 000 0000")
  const name = `Wizard ${Date.now()}`
  await page.getByLabel("Nome e cognome").fill(name) // «Correggi»
  await page.getByRole("button", { name: "Giusto, continua" }).click()
  await expect(page.getByText("Primo avvio · passo 4 di 4")).toBeVisible()
  await page.getByRole("button", { name: "Indietro" }).click() // «Indietro» riporta al passo di prima
  await expect(page.getByText("Primo avvio · passo 3 di 4")).toBeVisible()
  await page.getByRole("button", { name: "Giusto, continua" }).click()
  await expect(page.getByText("Primo avvio · passo 4 di 4")).toBeVisible()
  await page.getByLabel("Mansioni (separate da virgola)").fill("Magazziniere")
  // la zona è un comune scelto con la ricerca delle Preferenze; Invio sceglie la voce evidenziata
  const zone = page.getByRole("combobox", { name: "Zona (comune)" })
  await zone.click()
  await page.getByLabel("Cerca", { exact: true }).fill("Bergamo")
  // Invio vale solo sulla voce evidenziata, cioè quando i risultati sono della ricerca appena scritta
  await expect(
    page.getByRole("option", { name: /Bergamo/ }).first(),
  ).toHaveAttribute("aria-selected", "true")
  await page.keyboard.press("Enter")
  await expect(zone).toContainText("Bergamo")
  await page.getByRole("button", { name: "Fine" }).click()
  await expect(page.getByTestId("profilo-nome")).toHaveText(name)
  // i dati letti sono nella scheda, con il segno «inserito a mano» (F39)
  await expect(page.getByTestId("scheda-completa")).toContainText(
    "marco.bianchi@posta.esempio",
  )
})

test("con un modello da scegliere il giro chiede con quale AI leggere foto e siti", async ({
  page,
}) => {
  let initialized = false
  await page.route("**/api/v1/vault/status", (route) =>
    route.fulfill({ json: { initialized, unlocked: initialized } }),
  )
  await page.route("**/api/v1/vault/setup", (route) => {
    initialized = true
    return route.fulfill({ json: { initialized: true, unlocked: true } })
  })
  const local = {
    connection_id: "00000000-0000-4000-8000-000000000001",
    connection_label: "PC",
    provider: "ollama",
    model: "qwen3-vl:8b",
    local: true,
  }
  let chosen = false
  const saved: string[] = []
  await page.route("**/api/v1/ai/first-choice", (route) =>
    route.fulfill({
      json: [
        {
          role: "lettore_foto",
          label: "Lettore di foto",
          functions: "Lettura di foto e scansioni",
          chosen,
          recommended: local,
          options: [local],
        },
      ],
    }),
  )
  await page.route("**/api/v1/ai/roles/lettore_foto", (route) => {
    saved.push(route.request().method())
    chosen = true
    return route.fulfill({ json: { role: "lettore_foto", mode: "fisso" } })
  })
  await page.goto("/")
  await page.getByText("Iniziamo con SearchJob").waitFor()
  await page
    .getByLabel("Master password (almeno 8 caratteri)")
    .fill("password-sicura-1")
  await page.getByLabel("Ripeti la master password").fill("password-sicura-1")
  await page.getByRole("button", { name: "Continua" }).click()
  await page
    .getByRole("button", { name: "Non ho un CV: lo costruiamo insieme" })
    .click() // senza CV: profilo vuoto, niente si rompe
  await page.getByRole("button", { name: "Continua senza AI" }).click()
  await expect(
    page.getByRole("heading", { name: "Con quale AI leggere foto e siti" }),
  ).toBeVisible()
  await expect(page.getByLabel("PC · qwen3-vl:8b — sul PC")).toBeChecked()
  await page.getByRole("button", { name: "Salva la scelta" }).click()
  await expect(page.getByText("Primo avvio · passo 3 di 4")).toBeVisible()
  await expect(page.getByLabel("Nome e cognome")).toHaveValue("")
  await expect(page.getByLabel("Email")).toHaveValue("")
  expect(saved).toEqual(["PUT"])
})

test("cassaforte chiusa: schermo di blocco e «Apri»", async ({ page }) => {
  let unlocked = false
  await page.route("**/api/v1/vault/status", (route) =>
    route.fulfill({ json: { initialized: true, unlocked } }),
  )
  await page.route("**/api/v1/vault/unlock", (route) => {
    unlocked = true
    return route.fulfill({ json: { initialized: true, unlocked: true } })
  })
  await page.goto("/")
  await page.getByText("Cassaforte chiusa").waitFor()
  await page.getByLabel("Master password").fill("password-sicura-1")
  await page.getByRole("button", { name: "Apri", exact: true }).click()
  await expect(
    page
      .getByTestId("dashboard")
      .or(page.getByTestId("dashboard-senza-profilo")),
  ).toBeVisible()
})
