import { expect, type Page, test } from "@playwright/test"
import { firstSuperuser, firstSuperuserPassword } from "./config.ts"
import { randomPassword } from "./utils/random.ts"

test.use({ storageState: { cookies: [], origins: [] } })

const fillForm = async (page: Page, email: string, password: string) => {
  await page.getByTestId("email-input").fill(email)
  await page.getByTestId("password-input").fill(password)
}

const verifyInput = async (page: Page, testId: string) => {
  const input = page.getByTestId(testId)
  await expect(input).toBeVisible()
  await expect(input).toHaveText("")
  await expect(input).toBeEditable()
}

test("Inputs are visible, empty and editable", async ({ page }) => {
  await page.goto("/login")

  await verifyInput(page, "email-input")
  await verifyInput(page, "password-input")
})

test("Log In button is visible", async ({ page }) => {
  await page.goto("/login")

  await page.getByRole("button", { name: "Accedi", exact: true }).waitFor()
})

test("titolo «Accesso a SearchJob» e una sola colonna sul telefono", async ({
  page,
}) => {
  await page.goto("/login")
  await page
    .getByRole("heading", { name: "Accesso a SearchJob", level: 1 })
    .waitFor()
  await expect(page.getByText("Tutto resta su questo computer")).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(page.getByText("Tutto resta su questo computer")).toBeHidden()
  await expect(page.getByTestId("email-input")).toBeVisible()
})

test("con credenziali errate il messaggio resta nel modulo", async ({
  page,
}) => {
  await page.goto("/login")
  await fillForm(page, firstSuperuser, randomPassword())
  await page.getByRole("button", { name: "Accedi", exact: true }).click()
  const alert = page.getByRole("alert")
  await expect(alert).toContainText("Email o password errati")
  await expect(page).toHaveURL(/\/login/)
})

test("Forgot Password link is visible", async ({ page }) => {
  await page.goto("/login")

  await page.getByRole("link", { name: "Password dimenticata?" }).waitFor()
})

test("Log in with valid email and password ", async ({ page }) => {
  await page.goto("/login")

  await fillForm(page, firstSuperuser, firstSuperuserPassword)
  await page.getByRole("button", { name: "Accedi", exact: true }).click()

  await page.waitForURL("/")

  await expect(
    page
      .getByTestId("dashboard")
      .or(page.getByTestId("dashboard-senza-profilo")),
  ).toBeVisible()
})

test("Log in with invalid email", async ({ page }) => {
  await page.goto("/login")

  await fillForm(page, "invalidemail", firstSuperuserPassword)
  await page.getByRole("button", { name: "Accedi", exact: true }).click()

  await expect(page.getByText("Indirizzo email non valido")).toBeVisible()
})

test("Log in with invalid password", async ({ page }) => {
  const password = randomPassword()

  await page.goto("/login")
  await fillForm(page, firstSuperuser, password)
  await page.getByRole("button", { name: "Accedi", exact: true }).click()

  await expect(page.getByText("Email o password errati")).toBeVisible()
})

test("Successful log out", async ({ page }) => {
  await page.goto("/login")

  await fillForm(page, firstSuperuser, firstSuperuserPassword)
  await page.getByRole("button", { name: "Accedi", exact: true }).click()

  await page.waitForURL("/")

  await expect(
    page
      .getByTestId("dashboard")
      .or(page.getByTestId("dashboard-senza-profilo")),
  ).toBeVisible()

  await page.getByTestId("user-menu").click()
  await page.getByRole("menuitem", { name: "Esci", exact: true }).click()
  await page.waitForURL("/login")
})

test("Logged-out user cannot access protected routes", async ({ page }) => {
  await page.goto("/login")

  await fillForm(page, firstSuperuser, firstSuperuserPassword)
  await page.getByRole("button", { name: "Accedi", exact: true }).click()

  await page.waitForURL("/")

  await expect(
    page
      .getByTestId("dashboard")
      .or(page.getByTestId("dashboard-senza-profilo")),
  ).toBeVisible()

  await page.getByTestId("user-menu").click()
  await page.getByRole("menuitem", { name: "Esci", exact: true }).click()
  await page.waitForURL("/login")

  await page.goto("/settings")
  await page.waitForURL("/login")
})

test("Redirects to /login when token is wrong", async ({ page }) => {
  await page.goto("/settings")
  await page.evaluate(() => {
    // e2e-schemi: ok, scrive solo nel localStorage: serve il documento, non l'interfaccia
    localStorage.setItem("access_token", "invalid_token")
  })
  // Il 401 fa partire il logout (`window.location.href`) prima che il `goto` finisca: con `load` il goto
  // fallisce con ERR_ABORTED. Basta la risposta (`commit`), poi si aspetta l'URL.
  await page.goto("/settings", { waitUntil: "commit" })
  await page.waitForURL("/login")
  await expect(page).toHaveURL("/login")
})

// Solo tema scuro (spec 2026-11-10 §9.2): anche con il sistema in modalità chiara l'app resta scura, senza classe `dark`.
test.describe("tema", () => {
  test.use({ colorScheme: "light" })

  test("l'app resta scura con il sistema in modalità chiara", async ({
    page,
  }) => {
    await page.goto("/login")
    await page
      .getByRole("heading", { name: "Accesso a SearchJob", level: 1 })
      .waitFor()
    await expect(page.locator("body")).toHaveCSS(
      "background-color",
      // `--bg` è in oklch(19.6% …): il browser lo restituisce così, o come rgb(20, 21, 24) se lo converte
      /^(oklch\(0\.19\d* [\d.]+ 27\d\)|rgb\(20, 21, 24\))$/,
    )
    await expect(page.locator("html")).not.toHaveClass(/dark/)
  })
})
