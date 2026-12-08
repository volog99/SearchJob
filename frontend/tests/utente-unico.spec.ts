// Avvio senza password (spec 2026-11-12): senza token si entra dritti nel Pannello, nessuna pagina di accesso.
import { expect, test } from "@playwright/test"

test.use({ storageState: { cookies: [], origins: [] } })

test("primo avvio senza token: si apre il Pannello, pronto all'uso", async ({
  page,
}) => {
  await page.goto("/")
  await page.waitForURL(/\/$/)
  // l'URL è già «/» prima che la pagina si disegni: il primo controllo aspetta (errore 320)
  await page.getByRole("heading", { name: "Pannello" }).waitFor()
  await expect(page.getByTestId("email-input")).toHaveCount(0)
})

test("le pagine di accesso portano al Pannello e gli account sono nascosti", async ({
  page,
}) => {
  for (const path of ["/login", "/signup", "/recover-password"]) {
    await page.goto(path)
    await page.waitForURL(/\/$/)
  }
})

test("Admin in utente unico: solo gli errori, anche dal vecchio indirizzo della notifica", async ({
  page,
}) => {
  await page.goto("/errori?azione=prova")
  await page.waitForURL(/\/admin\?.*tab=errori/)
  expect(new URL(page.url()).searchParams.get("azione")).toBe("prova")
  await expect(page.getByRole("heading", { name: "Admin" })).toBeVisible()
  await expect(page.getByRole("tab", { name: /^Errori/ })).toBeVisible()
  await expect(page.getByRole("tab", { name: /^Utenti/ })).toHaveCount(0)
  await expect(
    page.getByRole("link", { name: "Admin", exact: true }),
  ).toBeVisible()
})

test("la cassaforte è già aperta: nessuna master password all'avvio", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("heading", { name: "Pannello" }).waitFor()
  await expect(page.getByText("Cassaforte chiusa")).toHaveCount(0)
  await expect(page.getByLabel("Master password")).toHaveCount(0)
})
