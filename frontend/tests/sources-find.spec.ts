import { expect, test } from "@playwright/test"
import { withExpert } from "./utils/expert"

const SITE = {
  name: "Lavora con noi",
  url: "https://a.it/lavora",
  kind: "jsonld_ats",
  reason: "Annunci strutturati",
  summary: "",
  cost: 0,
  guide: null,
}
const FOUND = {
  review_cost_estimate: 18000,
  sites: [
    { ...SITE, domain: "alta-pertinenza.it", pertinence: 100, score: 3 },
    {
      ...SITE,
      domain: "alto-voto.it",
      pertinence: 30,
      score: 9,
      kind: "layout",
      cost: 4200,
    },
  ],
}

async function emptyJobsPage(page: import("@playwright/test").Page) {
  for (const path of ["sources", "applications", "jobs"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
}

test("siti trovati: ordinamento, recensioni e attivazione", async ({
  page,
}) => {
  await emptyJobsPage(page)
  await page.route("**/api/v1/profiles/*/sources/find", (r) =>
    r.fulfill({ json: FOUND }),
  )
  await page.route("**/api/v1/sources/reviews/alto-voto.it", (r) =>
    r.fulfill({
      json: [
        {
          id: "r1",
          domain: "alto-voto.it",
          origin_site: "forum-finto.it",
          published_at: "2026-10-01",
          excerpt: "Annunci veri, mi hanno richiamato",
          tone: "positivo",
          url: "https://forum-finto.it/1",
        },
      ],
    }),
  )
  let activateBody: unknown
  await page.route("**/api/v1/profiles/*/sources/activate", (r) => {
    activateBody = r.request().postDataJSON()
    r.fulfill({
      json: [
        {
          domain: "alto-voto.it",
          status: "conferma_costo",
          estimate: 4200,
          preview: [],
          reason: "",
        },
      ],
    })
  })
  await withExpert(page)
  await page.goto("/annunci")
  await page.getByRole("button", { name: "Trova fonti" }).click()
  const rows = page.getByTestId("siti-trovati").locator("tbody tr")
  await expect(rows.first()).toContainText("alta-pertinenza.it")
  await page.getByRole("button", { name: "Ordina per voto" }).click()
  await expect(rows.first()).toContainText("alto-voto.it")
  await expect(rows.first()).toContainText("Layout da imparare")

  await page.getByRole("button", { name: "Recensioni di alto-voto.it" }).click()
  await expect(page.getByRole("dialog")).toContainText(
    "Annunci veri, mi hanno richiamato",
  )
  await page.keyboard.press("Escape")

  await page.getByRole("checkbox", { name: "Seleziona alto-voto.it" }).check()
  await page.getByRole("button", { name: "Attiva selezionati" }).click()
  await expect(page.getByTestId("esito-attivazione")).toContainText(
    "circa 4200 token",
  )
  expect(activateBody).toEqual({
    items: [{ domain: "alto-voto.it", kind: "layout" }],
    confirmed: false,
  })
  await expect(
    page.getByRole("button", { name: "Confermo il costo e imparo i siti" }),
  ).toBeVisible()
})

test("download degli annunci in Excel", async ({ page }) => {
  await emptyJobsPage(page)
  await page.route("**/api/v1/profiles/*/jobs/export*", (r) =>
    r.fulfill({
      body: "PK finto",
      contentType:
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }),
  )
  await page.goto("/annunci")
  const download = page.waitForEvent("download")
  await page.getByRole("button", { name: "Scarica Excel" }).click()
  expect((await download).suggestedFilename()).toBe("annunci.xlsx")
})

test("interruttore delicato chiede conferma", async ({ page }) => {
  const state = {
    moderate_rate: true,
    confirm_cost: true,
    respect_robots: true,
    blocked_list: true,
  }
  const bodies: Record<string, unknown>[] = []
  await page.route("**/api/v1/settings/sources-limits", (r) => {
    if (r.request().method() === "GET") return r.fulfill({ json: state })
    const body = r.request().postDataJSON()
    bodies.push(body)
    if (!body.conferma)
      return r.fulfill({
        status: 409,
        json: { detail: "Leggere questi siti viola i loro termini d'uso" },
      })
    state.blocked_list = false
    return r.fulfill({ json: state })
  })
  await page.goto("/settings/ricerca")
  const box = page.getByRole("switch", {
    name: "Lista dei portali che vietano la lettura",
  })
  await box.click() // resta acceso finché non si conferma: niente uncheck()
  await expect(page.getByTestId("avviso-limiti")).toContainText("termini d'uso")
  await expect(box).toBeChecked()
  await page.getByRole("button", { name: "Confermo, spegni" }).click()
  await expect(box).not.toBeChecked()
  expect(bodies).toEqual([
    { blocked_list: false },
    { blocked_list: false, conferma: true },
  ])
})
