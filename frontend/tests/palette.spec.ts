// Ricerca veloce e comandi (T6): solo tastiera — apri, cerca, vai al risultato; scorciatoie e loro elenco.
import { expect, test } from "@playwright/test"
import { gate } from "./utils/held"

const ready = async (page: import("@playwright/test").Page) =>
  expect(page.getByRole("button", { name: "Appunti" }).first()).toBeVisible()

test("Ctrl+K, cerco un annuncio e con Invio lo apro", async ({ page }) => {
  await page.route("**/api/v1/profiles/*/search?q=*", (route) =>
    route.fulfill({
      json: {
        jobs: [
          {
            id: "job-finto-1",
            title: "Magazziniere notturno",
            subtitle: "Ditta Finta · Bergamo",
          },
        ],
        companies: [],
        contacts: [],
      },
    }),
  )
  await page.goto("/")
  await ready(page)
  await page.keyboard.press("Control+k")
  const input = page.getByPlaceholder(
    "Cerca pagine, azioni, annunci, aziende, contatti…",
  )
  await expect(input).toBeFocused()
  await input.fill("magazz")
  await expect(
    page.getByRole("option", { name: /Magazziniere notturno/ }),
  ).toBeVisible()
  await page.keyboard.press("Enter")
  await expect(page).toHaveURL(/\/annunci\?.*annuncio=job-finto-1/)
})

test("dalla palette si va a una pagina e si apre l'assistente", async ({
  page,
}) => {
  await page.goto("/")
  await ready(page)
  await page.getByRole("button", { name: "Cerca ovunque" }).click()
  await page.keyboard.type("contatti")
  await page.getByRole("option", { name: "Contatti" }).first().click() // e2e-schemi: ok, la palette è un dialogo fisso: la pagina sotto non la sposta
  await expect(page).toHaveURL(/\/contatti/)
  await page.keyboard.press("Control+k")
  await expect(
    page.getByPlaceholder("Cerca pagine, azioni, annunci, aziende, contatti…"),
  ).toBeFocused()
  await page.keyboard.type("assistente")
  // i risultati del server per «as»/«ass» (Impostazioni) restano finché non arriva la risposta per «assistente»:
  // Enter prima sceglierebbe quelli (rosso su Windows in CI); si aspetta che l'azione sia la voce scelta
  await expect(
    page.getByRole("option", { name: "Apri l'assistente" }),
  ).toHaveAttribute("aria-selected", "true")
  await page.keyboard.press("Enter")
  await expect(page.getByRole("dialog", { name: "Assistente" })).toBeVisible()
})

test("g poi a porta agli Annunci; ? mostra l'elenco; nei campi non scattano", async ({
  page,
}) => {
  await page.goto("/")
  await ready(page)
  await page.keyboard.press("g")
  await page.keyboard.press("a")
  await expect(page).toHaveURL(/\/annunci/)
  await page.keyboard.type("?")
  await expect(
    page.getByRole("dialog", { name: "Scorciatoie da tastiera" }),
  ).toBeVisible()
  await page.keyboard.press("Escape")
  await page.goto("/contatti")
  const search = page.getByPlaceholder("Cerca nome, azienda, email…")
  await search.click()
  await page.keyboard.type("ga")
  await expect(page).toHaveURL(/\/contatti/)
  await expect(search).toHaveValue("ga")
})

test("scrivo «assistente» e premo subito Invio: mai un risultato della query vecchia", async ({
  page,
}) => {
  const slow = gate()
  await page.route("**/api/v1/profiles/*/search?q=*", async (route) => {
    const q = new URL(route.request().url()).searchParams.get("q") ?? ""
    // «ass» risponde subito con una sezione che porta alle Impostazioni; «assistente» arriva dopo
    if (q.length < 10) {
      return route.fulfill({
        json: {
          sections: [
            { id: "/settings/sicurezza", title: "Account e sicurezza" },
          ],
          jobs: [],
          companies: [],
          contacts: [],
        },
      })
    }
    await slow.wait()
    return route.fulfill({
      json: { jobs: [], companies: [], contacts: [] },
    })
  })
  try {
    await page.goto("/")
    await ready(page)
    await page.keyboard.press("Control+k")
    const input = page.getByPlaceholder(
      "Cerca pagine, azioni, annunci, aziende, contatti…",
    )
    await expect(input).toBeFocused()
    await input.pressSequentially("ass")
    await expect(
      page.getByRole("option", { name: /Account e sicurezza/ }),
    ).toBeVisible()
    await input.pressSequentially("istente")
    await page.keyboard.press("Enter")
    await expect(page.getByRole("dialog", { name: "Assistente" })).toBeVisible()
    await expect(page).not.toHaveURL(/settings/)
  } finally {
    slow.release() // anche se il test fallisce, la richiesta tenuta non resta appesa
  }
})

test("in fondo alla barra laterale c'è la firma, letta dagli screen reader", async ({
  page,
}) => {
  await page.goto("/")
  await ready(page)
  await expect(page.getByText("SearchJob · di Volodymyr Ryzhuk")).toBeVisible()
})
