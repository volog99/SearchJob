// Grafica dal vivo (T5): errori con «Riprova», errore presto, link di salto, Appunti con Esc.
import { expect, test } from "@playwright/test"

const fail = { status: 500, json: { detail: "errore di prova" } }

test("preferenze in errore: riquadro con «Riprova», non lo scheletro senza fine (G1)", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/preferences", (route) =>
    route.request().method() === "GET" ? route.fulfill(fail) : route.continue(),
  )
  await page.goto("/preferenze")
  await page.getByRole("button", { name: "Riprova" }).waitFor()
})

test("aziende in errore: riquadro con «Riprova» al posto della tabella (G5)", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/companies", (route) =>
    route.request().method() === "GET" ? route.fulfill(fail) : route.continue(),
  )
  await page.goto("/aziende?tab=trova")
  await page.getByRole("button", { name: "Riprova" }).waitFor()
})

test("«Vai al contenuto» è il primo elemento raggiungibile con Tab (G14)", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("button", { name: "Appunti" }).first().waitFor()
  await page.keyboard.press("Tab")
  const link = page.getByRole("link", { name: "Vai al contenuto" })
  await expect(link).toBeFocused()
  await page.keyboard.press("Enter")
  // il fuoco va sul titolo della pagina (o sul contenuto se non ce n'è uno), non resta sul link
  await expect
    .poll(() =>
      page.evaluate(() => !!document.activeElement?.closest("#contenuto")),
    )
    .toBe(true)
})

test("gli Appunti si chiudono con Esc (G16)", async ({ page }) => {
  await page.goto("/")
  await page.getByRole("button", { name: "Appunti" }).first().click()
  const panel = page.getByTestId("notes-panel")
  await expect(panel).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(panel).toHaveCount(0)
})

test("il filtro degli annunci resta nell'URL dopo il ricaricamento (G13)", async ({
  page,
}) => {
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Salvati/ }).click()
  await expect(page).toHaveURL(/filtro=Salvati/)
  await page.reload()
  await page.getByRole("tab", { name: /Salvati/ }).waitFor()
  await expect(page.getByRole("tab", { name: /Salvati/ })).toHaveAttribute(
    "aria-selected",
    "true",
  )
})

test("contatto già presente: avviso «Esiste già» con «Apri» (G9)", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/address-book", (route) =>
    route.request().method() === "POST"
      ? route.fulfill({
          json: {
            id: "c-doppio",
            profile_id: "p",
            name: "Mario Doppio",
            email: "mario@finto.it",
            created_at: "2026-01-01T09:00:00",
          },
        })
      : route.continue(),
  )
  await page.goto("/contatti")
  await page.getByRole("button", { name: "Aggiungi contatto" }).click()
  await page.locator("#nuovo-email").fill("mario@finto.it")
  await page.getByRole("button", { name: "Salva" }).click()
  await expect(page.getByText("Esiste già: Mario Doppio")).toBeVisible()
  await expect(page.getByRole("button", { name: "Apri" })).toBeVisible()
})
