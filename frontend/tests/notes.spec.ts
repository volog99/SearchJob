import { expect, type Page, test } from "@playwright/test"

const openNotes = async (page: Page) => {
  await page.getByRole("button", { name: "Appunti" }).click()
  const panel = page.getByTestId("notes-panel")
  await expect(panel).toBeVisible()
  return panel
}

const write = async (page: Page, text: string) => {
  const editor = page.getByTestId("notes-panel").locator(".ProseMirror")
  await editor.click()
  await page.keyboard.press("ControlOrMeta+a")
  await page.keyboard.type(text)
}

test("appunti: pannello aperto tra le pagine, salvataggio, liste di controllo", async ({
  page,
}) => {
  await page.goto("/")
  const panel = await openNotes(page)
  await page.getByRole("link", { name: "Annunci" }).click()
  await page.getByRole("link", { name: "Candidature" }).click()
  await expect(panel).toBeVisible()

  const text = `Nota ${Date.now()}`
  await write(page, text)
  await expect(panel.getByText("Salvato", { exact: true })).toBeVisible()
  await page.reload()
  await openNotes(page)
  await expect(
    page.getByTestId("notes-panel").locator(".ProseMirror"),
  ).toContainText(text)

  const editor = page.getByTestId("notes-panel").locator(".ProseMirror")
  await editor.click()
  await page.keyboard.press("End")
  await page.keyboard.press("Enter")
  await page.getByRole("button", { name: "Lista di controllo" }).click()
  await page.keyboard.type("chiamare Mario")
  await editor.locator('input[type="checkbox"]').first().check()
  await expect(
    page.getByTestId("notes-panel").getByText("Salvato", { exact: true }),
  ).toBeVisible()
  await page.waitForTimeout(1500) // il salvataggio parte dopo 1 secondo di pausa
  await expect(
    page.getByTestId("notes-panel").getByText("Salvato", { exact: true }),
  ).toBeVisible()
  await page.reload()
  await openNotes(page)
  await expect(
    page.getByTestId("notes-panel").locator('input[type="checkbox"]').first(),
  ).toBeChecked()
})

test("appunti: conflitto tra due schede e rete assente", async ({
  page,
  context,
}) => {
  await page.goto("/")
  await openNotes(page)
  const other = await context.newPage()
  await other.goto("/")
  await openNotes(other)

  await write(page, `Prima scheda ${Date.now()}`)
  await expect(
    page.getByTestId("notes-panel").getByText("Salvato", { exact: true }),
  ).toBeVisible()
  await write(other, "Seconda scheda")
  await expect(other.getByText("Testo non salvato")).toBeVisible()
  await expect(other.getByText("Seconda scheda").first()).toBeVisible()

  await page.route("**/api/v1/notes/*", (r) =>
    r.request().method() === "PUT" ? r.abort() : r.continue(),
  )
  await write(page, `Senza rete ${Date.now()}`)
  await expect(page.getByText("Non salvato: nuovo tentativo")).toBeVisible()
  await page.unroute("**/api/v1/notes/*")
  await page.evaluate(() => window.dispatchEvent(new Event("online")))
  await expect(
    page.getByTestId("notes-panel").getByText("Salvato", { exact: true }),
  ).toBeVisible()
})
