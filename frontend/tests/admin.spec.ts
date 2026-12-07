import { expect, type Page, test } from "@playwright/test"
import { firstSuperuser, firstSuperuserPassword } from "./config.ts"
import { createUser } from "./utils/privateApi"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

async function openForm(page: Page) {
  await page.goto("/admin")
  await page.getByRole("button", { name: "Aggiungi utente" }).click()
}

async function createRow(page: Page, name = "") {
  const email = randomEmail()
  const password = randomPassword()
  await openForm(page)
  await page.getByPlaceholder("Email").fill(email)
  if (name) await page.getByPlaceholder("Nome e cognome").fill(name)
  await page.getByPlaceholder("Password").first().fill(password)
  await page.getByPlaceholder("Password").last().fill(password)
  await page.getByRole("button", { name: "Crea utente" }).click()
  await expect(page.getByText("Utente creato")).toBeVisible()
  const row = page.getByRole("row").filter({ hasText: email })
  await expect(row).toBeVisible()
  return { email, row }
}

test("Admin: titolo, linguette e note", async ({ page }) => {
  await page.goto("/admin")
  await page.getByRole("heading", { name: "Admin" }).waitFor()
  await expect(page.getByRole("tab", { name: /^Utenti/ })).toHaveAttribute(
    "aria-selected",
    "true",
  )
  await expect(page.getByRole("tab", { name: /^Errori/ })).toBeVisible()
  await expect(
    page.getByRole("link", { name: "Impostazioni › Sistema" }),
  ).toBeVisible()
})

test.describe("Admin user management", () => {
  test("Create a new user successfully", async ({ page }) => {
    await createRow(page, "Test User Admin")
    await expect(page.getByRole("button", { name: "Crea utente" })).toHaveCount(
      0,
    )
  })

  test("Create a superuser", async ({ page }) => {
    const { row } = await createRow(page)
    await expect(row.getByText("Utente", { exact: true })).toBeVisible()
    // il ruolo si cambia nella riga: si salva appena si spunta
    await row.getByRole("button", { name: /^Modifica/ }).click()
    // `click`, non `check`: la spunta cambia quando il server ha salvato
    const admin = page.getByLabel("Amministratore")
    await admin.click()
    await expect(admin).toBeChecked()
    await expect(row.getByText("Amministratore")).toBeVisible()
  })

  test("Admin con Annulla: ogni campo si salva da solo e si rimette com'era", async ({
    page,
  }) => {
    const { row } = await createRow(page, "Nome Di Prima")
    await row.getByRole("button", { name: /^Modifica/ }).click()
    const name = page.getByLabel("Nome e cognome")
    await name.fill("Nome Di Dopo")
    await name.blur()
    await expect(
      page.getByText(/Ultima modifica alle \d\d:\d\d: nome → Nome Di Dopo/),
    ).toBeVisible()
    await expect(row).toContainText("Nome Di Dopo")
    await page.getByRole("button", { name: "Annulla", exact: true }).click()
    await expect(row).toContainText("Nome Di Prima")
    await expect(name).toHaveValue("Nome Di Prima")

    const email = page.getByLabel("Email")
    await email.fill("non-valida")
    await email.blur()
    await expect(
      page.getByText(/Indirizzo email non valido: resta/),
    ).toBeVisible()
    await email.fill(firstSuperuser)
    await email.blur()
    // anche il toast ripete il messaggio: si guarda quello accanto al campo
    await expect(
      page
        .getByRole("tabpanel", { name: "Utenti" })
        .getByText("Esiste già un utente con questa email"),
    ).toBeVisible()
  })

  test("Delete a user successfully", async ({ page }) => {
    const { row } = await createRow(page)
    await row.getByRole("button", { name: /^Elimina/ }).click()
    await page.getByRole("button", { name: "Elimina utente" }).click()
    await expect(row).toHaveCount(0)
    await page.getByRole("button", { name: "Annulla", exact: true }).click()
    await expect(row).toBeVisible()
  })

  test("Cancel user creation", async ({ page }) => {
    await openForm(page)
    await page.getByPlaceholder("Email").fill("test@example.com")
    await page.getByRole("button", { name: "Annulla", exact: true }).click()
    await expect(page.getByRole("button", { name: "Crea utente" })).toHaveCount(
      0,
    )
  })

  test("Email is required and must be valid", async ({ page }) => {
    await openForm(page)
    await page.getByPlaceholder("Email").fill("invalid-email")
    await page.getByPlaceholder("Email").blur()
    await expect(page.getByText("Indirizzo email non valido")).toBeVisible()
  })

  test("La password deve avere almeno 8 caratteri", async ({ page }) => {
    await openForm(page)
    await page.getByPlaceholder("Email").fill(randomEmail())
    await page.getByPlaceholder("Password").first().fill("short")
    await page.getByPlaceholder("Password").last().fill("short")
    await page.getByRole("button", { name: "Crea utente" }).click()
    await expect(
      page.getByText("La password deve avere almeno 8 caratteri"),
    ).toBeVisible()
  })

  test("Passwords must match", async ({ page }) => {
    await openForm(page)
    await page.getByPlaceholder("Email").fill(randomEmail())
    await page.getByPlaceholder("Password").first().fill(randomPassword())
    await page.getByPlaceholder("Password").last().fill("different12345")
    await page.getByPlaceholder("Password").last().blur()
    await expect(page.getByText("Le password non coincidono")).toBeVisible()
  })
})

test.describe("Admin page access control", () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test("chi non è amministratore vede solo gli errori", async ({ page }) => {
    const email = randomEmail()
    const password = randomPassword()
    await createUser({ email, password })
    await logInUser(page, email, password)
    await page.goto("/admin?tab=utenti")
    await page.getByRole("tab", { name: /^Errori/ }).waitFor()
    await expect(page.getByRole("tab", { name: /^Errori/ })).toHaveAttribute(
      "aria-selected",
      "true",
    )
    await expect(page.getByRole("tab", { name: /^Utenti/ })).toHaveCount(0)
    await expect(
      page.getByRole("link", { name: "Admin", exact: true }),
    ).toHaveCount(0)
  })

  test("Superuser can access admin page", async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto("/admin")
    await page.getByRole("tab", { name: /^Utenti/ }).waitFor()
  })
})
