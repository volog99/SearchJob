import {
  type APIRequestContext,
  expect,
  type Page,
  test,
} from "@playwright/test"

import { firstSuperuser, firstSuperuserPassword } from "./config.ts"
import { randomEmail, randomPassword } from "./utils/random"

test.use({ storageState: { cookies: [], origins: [] } })
// la registrazione è chiusa di default: questo file la apre per i suoi test e la richiude alla fine,
// quindi i test girano in fila nello stesso worker
test.describe.configure({ mode: "serial" })

const API = `${process.env.VITE_API_URL}/api/v1`

async function setSignup(request: APIRequestContext, open: boolean) {
  const login = await request.post(`${API}/login/access-token`, {
    form: { username: firstSuperuser, password: firstSuperuserPassword },
  })
  const { access_token } = await login.json()
  const saved = await request.put(`${API}/settings/app`, {
    headers: { Authorization: `Bearer ${access_token}` },
    data: { allow_signup: open },
  })
  expect(saved.ok()).toBeTruthy()
}

test.beforeAll(async ({ request }) => setSignup(request, true))
test.afterAll(async ({ request }) => setSignup(request, false))

test("Registrazione chiusa: la pagina lo dice e non mostra il modulo", async ({
  page,
}) => {
  await page.route("**/api/v1/users/signup-open", (route) =>
    route.fulfill({ json: { open: false } }),
  )
  await page.goto("/signup")
  await expect(
    page.getByRole("heading", { name: "La registrazione è chiusa" }),
  ).toBeVisible()
  await expect(page.getByTestId("email-input")).toHaveCount(0)
})

const fillForm = async (
  page: Page,
  full_name: string,
  email: string,
  password: string,
  confirm_password: string,
) => {
  await page.getByTestId("full-name-input").fill(full_name)
  await page.getByTestId("email-input").fill(email)
  await page.getByTestId("password-input").fill(password)
  await page.getByTestId("confirm-password-input").fill(confirm_password)
}

const verifyInput = async (page: Page, testId: string) => {
  const input = page.getByTestId(testId)
  await expect(input).toBeVisible()
  await expect(input).toHaveText("")
  await expect(input).toBeEditable()
}

test("Inputs are visible, empty and editable", async ({ page }) => {
  await page.goto("/signup")

  await verifyInput(page, "full-name-input")
  await verifyInput(page, "email-input")
  await verifyInput(page, "password-input")
  await verifyInput(page, "confirm-password-input")
})

test("Sign Up button is visible", async ({ page }) => {
  await page.goto("/signup")

  await expect(
    page.getByRole("button", { name: "Registrati", exact: true }),
  ).toBeVisible()
})

test("Log In link is visible", async ({ page }) => {
  await page.goto("/signup")

  await expect(
    page.getByRole("link", { name: "Accedi", exact: true }),
  ).toBeVisible()
})

test("Sign up with valid name, email, and password", async ({ page }) => {
  const full_name = "Test User"
  const email = randomEmail()
  const password = randomPassword()

  await page.goto("/signup")
  await fillForm(page, full_name, email, password, password)
  await page.getByRole("button", { name: "Registrati", exact: true }).click()
})

test("Sign up with invalid email", async ({ page }) => {
  await page.goto("/signup")

  await fillForm(
    page,
    "Playwright Test",
    "invalid-email",
    "changethis",
    "changethis",
  )
  await page.getByRole("button", { name: "Registrati", exact: true }).click()

  await expect(page.getByText("Indirizzo email non valido")).toBeVisible()
})

test("Sign up with existing email", async ({ page }) => {
  const fullName = "Test User"
  const email = randomEmail()
  const password = randomPassword()

  await page.goto("/signup")

  await fillForm(page, fullName, email, password, password)
  await page.getByRole("button", { name: "Registrati", exact: true }).click()
  await expect(page).toHaveURL(/\/login$/)

  await page.goto("/signup")

  await fillForm(page, fullName, email, password, password)
  await page.getByRole("button", { name: "Registrati", exact: true }).click()

  await expect(
    page.getByText("Esiste già un utente con questa email"),
  ).toBeVisible()
})

test("Sign up with weak password", async ({ page }) => {
  const fullName = "Test User"
  const email = randomEmail()
  const password = "weak"

  await page.goto("/signup")

  await fillForm(page, fullName, email, password, password)
  await page.getByRole("button", { name: "Registrati", exact: true }).click()

  await expect(
    page.getByText("La password deve avere almeno 8 caratteri"),
  ).toBeVisible()
})

test("Sign up with mismatched passwords", async ({ page }) => {
  const fullName = "Test User"
  const email = randomEmail()
  const password = randomPassword()
  const password2 = randomPassword()

  await page.goto("/signup")

  await fillForm(page, fullName, email, password, password2)
  await page.getByRole("button", { name: "Registrati", exact: true }).click()

  await expect(page.getByText("Le password non coincidono")).toBeVisible()
})

test("Sign up with missing full name", async ({ page }) => {
  const fullName = ""
  const email = randomEmail()
  const password = randomPassword()

  await page.goto("/signup")

  await fillForm(page, fullName, email, password, password)
  await page.getByRole("button", { name: "Registrati", exact: true }).click()

  await expect(page.getByText("Il nome è obbligatorio")).toBeVisible()
})

test("Sign up with missing email", async ({ page }) => {
  const fullName = "Test User"
  const email = ""
  const password = randomPassword()

  await page.goto("/signup")

  await fillForm(page, fullName, email, password, password)
  await page.getByRole("button", { name: "Registrati", exact: true }).click()

  await expect(page.getByText("Indirizzo email non valido")).toBeVisible()
})

test("Sign up with missing password", async ({ page }) => {
  const fullName = ""
  const email = randomEmail()
  const password = ""

  await page.goto("/signup")

  await fillForm(page, fullName, email, password, password)
  await page.getByRole("button", { name: "Registrati", exact: true }).click()

  await expect(page.getByText("La password è obbligatoria")).toBeVisible()
})
