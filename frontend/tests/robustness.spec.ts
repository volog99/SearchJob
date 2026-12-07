import { expect, test } from "@playwright/test"

// Fase 5: nessuna pagina bianca, errori sempre visibili, 403 non fa uscire.

test("menu laterale: «Preferenze» apre le preferenze di ricerca", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("link", { name: "Preferenze", exact: true }).click()
  await expect(page).toHaveURL(/\/preferenze/)
})

test("senza profilo le pagine mostrano l'invito a crearlo", async ({
  page,
}) => {
  await page.route(/\/api\/v1\/profiles\/(\?.*)?$/, (r) =>
    r.fulfill({ json: [] }),
  )
  for (const path of ["/aziende", "/contatti", "/risultati"]) {
    await page.goto(path)
    await page.getByTestId("senza-profilo").waitFor()
    await expect(
      page.getByRole("link", { name: "Crea il profilo" }),
    ).toBeVisible()
  }
})

test("un errore di lettura appare come avviso", async ({ page }) => {
  await page.route("**/api/v1/dashboard?*", (r) =>
    r.fulfill({ status: 500, json: { detail: "Errore di prova" } }),
  )
  await page.goto("/")
  // Pannello: riquadro in pagina con «Riprova», niente avviso a scomparsa (grafica M4)
  const box = page.getByRole("alert")
  await box.waitFor()
  await expect(box).toContainText("Non riesco a caricare il Pannello", {
    timeout: 15_000, // gli errori del server si ritentano prima dell'avviso
  })
  await expect(box).toContainText("(500)")
  await expect(box.getByRole("button", { name: "Riprova" })).toBeVisible()
})

test("un 403 mostra l'avviso senza far uscire l'utente", async ({ page }) => {
  await page.route("**/api/v1/dashboard?*", (r) =>
    r.fulfill({
      status: 403,
      json: { detail: "Non hai i permessi per questa operazione" },
    }),
  )
  await page.goto("/")
  await page.getByRole("alert").waitFor()
  await expect(page.getByRole("alert")).toContainText("(403)")
  await expect(page).not.toHaveURL(/\/login/)
})

test("un 401 (sessione non valida) riporta al login", async ({ page }) => {
  await page.route("**/api/v1/users/me", (r) =>
    r.fulfill({
      status: 401,
      json: { detail: "Sessione non valida: accedi di nuovo" },
    }),
  )
  // Il 401 fa uscire con una navigazione vera (`logout`): se arriva prima della fine del `goto`, questo
  // fallisce con ERR_ABORTED. Basta la risposta (`commit`), poi si aspetta l'URL.
  await page.goto("/", { waitUntil: "commit" })
  // Anche `waitForURL` aspetta il caricamento della pagina di arrivo e fallisce con ERR_ABORTED se la
  // navigazione di `logout` interrompe quella in corso: `toHaveURL` legge l'indirizzo a ogni tentativo.
  await expect(page).toHaveURL(/\/login/) // e2e-schemi: ok, aspetta l'URL (non un elemento): waitForURL fallirebbe con ERR_ABORTED
})

// Grafica M3: niente pagina bianca neanche sul guscio; la rete assente è una striscia, non un muro.

test("stato della cassaforte in errore: riquadro con «Riprova» che ricarica", async ({
  page,
}) => {
  let broken = true
  await page.route("**/api/v1/vault/status", (r) =>
    broken
      ? r.fulfill({ status: 500, json: { detail: "Errore di prova" } })
      : r.fulfill({ json: { initialized: true, unlocked: true } }),
  )
  await page.goto("/")
  const box = page.getByTestId("errore-pagina")
  await box.waitFor()
  await expect(box).toContainText(
    "Non riesco a caricare lo stato della cassaforte",
    {
      timeout: 15_000, // gli errori del server si ritentano prima del riquadro
    },
  )
  broken = false
  await box.getByRole("button", { name: "Riprova" }).click()
  await expect(
    page
      .getByTestId("dashboard")
      .or(page.getByTestId("dashboard-senza-profilo")),
  ).toBeVisible()
})

test("password della cassaforte sbagliata: «Password non corretta», si resta lì", async ({
  page,
}) => {
  await page.route("**/api/v1/vault/status", (r) =>
    r.fulfill({ json: { initialized: true, unlocked: false } }),
  )
  await page.route("**/api/v1/vault/unlock", (r) =>
    r.fulfill({ status: 400, json: { detail: "Password errata" } }),
  )
  await page.goto("/")
  await page.getByLabel("Master password").fill("password-sbagliata-1")
  await page.getByRole("button", { name: "Apri", exact: true }).click()
  await expect(page.getByText("Password non corretta")).toBeVisible()
  await expect(page.getByTestId("cassaforte-chiusa")).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
})

test("rete assente: striscia «Senza connessione», i dati restano, «Riprova ora» la toglie", async ({
  page,
}) => {
  await page.goto("/")
  const home = page
    .getByTestId("dashboard")
    .or(page.getByTestId("dashboard-senza-profilo"))
  await home.waitFor()
  await page.route("**/api/**", (r) => r.abort())
  await page.getByRole("link", { name: "Annunci", exact: true }).click()
  const strip = page.getByRole("alert").filter({ hasText: "Senza connessione" })
  await expect(strip).toBeVisible({ timeout: 20_000 }) // tre tentativi prima della striscia
  await expect(strip).toContainText("Riprovo tra")
  await page.unroute("**/api/**")
  await strip.getByRole("button", { name: "Riprova ora" }).click()
  await expect(strip).toBeHidden()
  await expect(page.getByText("Connessione ripristinata")).toBeVisible()
})
