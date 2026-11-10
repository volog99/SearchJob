import { expect, type Page, type Route, test } from "@playwright/test"

// Finestra «Gestisci profili» (spec 2026-11-10 §2): crea, rinomina, elimina; profili finti con page.route.

const A = "aaaaaaaa-0000-4000-8000-000000000001"
const B = "bbbbbbbb-0000-4000-8000-000000000002"
const profile = (id: string, name: string) => ({
  id,
  name,
  owner_id: "u",
  sheet: {},
  preferences: {},
  contacts: {},
  apply_mode: "manuale",
  learned: {},
  cv_settings: {},
  created_at: "2026-11-01T09:00:00Z",
})

async function mockProfiles(page: Page, start: { id: string; name: string }[]) {
  const list = start.map((p) => profile(p.id, p.name))
  const deletes: string[] = []
  await page.addInitScript(
    (id) => localStorage.setItem("searchjob.activeProfile", id),
    start[0].id,
  )
  await page.route(/\/api\/v1\/profiles\/(\?.*)?$/, (route: Route) => {
    if (route.request().method() === "POST") {
      const created = profile(
        "cccccccc-0000-4000-8000-000000000003",
        route.request().postDataJSON().name,
      )
      list.push(created)
      return route.fulfill({ json: created })
    }
    return route.fulfill({ json: list })
  })
  await page.route(/\/api\/v1\/profiles\/[0-9a-f-]{36}(\?.*)?$/, (route) => {
    const req = route.request()
    const id = new URL(req.url()).pathname.split("/").pop() ?? ""
    const i = list.findIndex((p) => p.id === id)
    if (i < 0)
      return route.fulfill({
        status: 404,
        json: { detail: "Profilo non trovato" },
      })
    if (req.method() === "PATCH") {
      list[i] = { ...list[i], ...req.postDataJSON() }
      return route.fulfill({ json: list[i] })
    }
    if (req.method() === "DELETE") {
      deletes.push(new URL(req.url()).searchParams.get("confirm") ?? "")
      list.splice(i, 1)
      return route.fulfill({ json: { message: "Profilo eliminato" } })
    }
    return route.fulfill({ json: list[i] })
  })
  await page.route("**/api/v1/profiles/*/delete-summary", (route) =>
    route.fulfill({
      json: { jobs: 12, applications: 3, documents: 0, contacts: 4 },
    }),
  )
  return { list, deletes }
}

async function openManage(page: Page) {
  await page.goto("/settings")
  const select = page.getByLabel("Profilo attivo")
  await select.selectOption("__manage__")
  const dialog = page.getByRole("dialog", { name: "Gestisci profili" })
  await expect(dialog).toBeVisible()
  return { select, dialog }
}

test("«Gestisci profili…» apre la finestra e il selettore resta sul profilo attivo", async ({
  page,
}) => {
  await mockProfiles(page, [
    { id: A, name: "Magazzino" },
    { id: B, name: "Estate" },
  ])
  const { select, dialog } = await openManage(page)
  await expect(select).toHaveValue(A)
  await expect(dialog.getByText("attivo", { exact: true })).toBeVisible()
})

test("crea un profilo che diventa attivo; nome doppio rifiutato", async ({
  page,
}) => {
  await mockProfiles(page, [{ id: A, name: "Magazzino" }])
  const { select, dialog } = await openManage(page)
  const name = dialog.getByLabel("Nome del nuovo profilo")
  await name.fill(" magazzino ")
  await dialog.getByRole("button", { name: "Crea profilo" }).click()
  await expect(
    dialog.getByText("Hai già un profilo con questo nome"),
  ).toBeVisible()
  await name.fill("Estate")
  await dialog.getByRole("button", { name: "Crea profilo" }).click()
  await expect(dialog.getByText("Estate", { exact: true })).toBeVisible()
  await expect(select).toHaveValue("cccccccc-0000-4000-8000-000000000003")
})

test("rinomina con Invio, annulla con Esc senza chiudere la finestra", async ({
  page,
}) => {
  await mockProfiles(page, [
    { id: A, name: "Magazzino" },
    { id: B, name: "Estate" },
  ])
  const { dialog } = await openManage(page)
  await dialog.getByRole("button", { name: "Rinomina" }).first().click()
  const input = dialog.getByLabel("Nuovo nome per Magazzino")
  await input.fill("Logistica")
  await input.press("Escape")
  await expect(dialog).toBeVisible()
  await expect(dialog.getByText("Magazzino", { exact: true })).toBeVisible()
  await dialog.getByRole("button", { name: "Rinomina" }).first().click()
  await dialog.getByLabel("Nuovo nome per Magazzino").fill("Logistica")
  await dialog.getByLabel("Nuovo nome per Magazzino").press("Enter")
  await expect(dialog.getByText("Logistica", { exact: true })).toBeVisible()
})

test("elimina il profilo attivo: conferma col nome, si passa al primo rimasto", async ({
  page,
}) => {
  const api = await mockProfiles(page, [
    { id: A, name: "Magazzino" },
    { id: B, name: "Estate" },
  ])
  const { select, dialog } = await openManage(page)
  await dialog.getByRole("button", { name: "Elimina" }).first().click()
  const confirm = page.getByRole("alertdialog", {
    name: "Eliminare il profilo «Magazzino»?",
  })
  await expect(confirm).toContainText(
    "Si perdono per sempre: 12 annunci, 3 candidature, 4 contatti.",
  )
  const button = confirm.getByRole("button", { name: "Elimina per sempre" })
  await expect(button).toBeDisabled()
  await confirm.getByLabel(/Per confermare scrivi il nome/).fill("Magazz")
  await expect(button).toBeDisabled()
  await confirm.getByLabel(/Per confermare scrivi il nome/).fill("  magazzino ")
  await button.click()
  await expect(page.getByText("Profilo «Magazzino» eliminato")).toBeVisible()
  await expect(select).toHaveValue(B)
  expect(api.deletes).toEqual(["magazzino"])
})

test("con l'ultimo profilo «Elimina» è spento, con la spiegazione", async ({
  page,
}) => {
  await mockProfiles(page, [{ id: A, name: "Magazzino" }])
  const { dialog } = await openManage(page)
  await expect(dialog.getByRole("button", { name: "Elimina" })).toBeDisabled()
  await expect(
    dialog.getByText("È il tuo unico profilo: non si può eliminare"),
  ).toBeVisible()
})
