// Impostazioni viste da un utente non amministratore: serve la modalità classica (progetto «classico»).
import { expect, test } from "@playwright/test"
import { createUser } from "./utils/privateApi"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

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
