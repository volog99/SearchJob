import { expect, type Page, test } from "@playwright/test"

const ID = "55555555-5555-4555-8555-555555555555"

function job(status: string, extra: Record<string, unknown> = {}) {
  return {
    job: {
      id: ID,
      profile_id: "p",
      source: "adzuna",
      url: "https://example.com/annuncio",
      status: "pronto",
      data: { title: "Magazziniere finto", company: "Ditta Finta" },
    },
    match: {
      job_id: ID,
      profile_id: "p",
      score: 75,
      pros: [],
      gaps: [],
      labels: [],
      requirements: [],
      scam_flags: [],
      excluded_reasons: [],
      status,
      ...extra,
    },
  }
}

// API simulate: l'elenco segue lo stato inviato con POST /jobs/{id}/status.
async function mockJobs(page: Page, start: ReturnType<typeof job>[]) {
  let list = start
  const sent: Record<string, unknown>[] = []
  for (const path of ["sources", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: list }),
  )
  await page.route(`**/api/v1/jobs/${ID}/status`, (r) => {
    const body = r.request().postDataJSON()
    sent.push(body)
    const extra =
      body.status === "scartato"
        ? {
            discard_reason: body.reason,
            discarded_at: new Date().toISOString(),
          }
        : {}
    list = [job(body.status, extra)]
    return r.fulfill({ json: list[0].match })
  })
  return sent
}

test("lo scarto mostra «Annulla», che rimette lo stato precedente", async ({
  page,
}) => {
  const sent = await mockJobs(page, [job("salvato")])
  await page.goto("/annunci")
  await page
    .getByTestId("riga-annuncio")
    .first()
    .getByRole("button")
    .first()
    .click() // apre il dettaglio
  await page.getByRole("button", { name: "Scarta", exact: true }).click()
  await page.getByLabel("Ruolo").check()
  await page.getByRole("button", { name: "Scarta annuncio" }).click()
  await expect(page.getByText("Annuncio scartato")).toBeVisible()
  await expect(
    page.getByTestId("riga-annuncio").getByText("Magazziniere finto"),
  ).toBeHidden()
  await page.getByRole("button", { name: "Annulla" }).click()
  await expect(
    page.getByTestId("riga-annuncio").getByText("Magazziniere finto"),
  ).toBeVisible()
  expect(sent.at(-1)).toEqual({ status: "salvato" })
})

test("«Scartati (N)» mostra motivo, data e «Ripristina»", async ({ page }) => {
  const sent = await mockJobs(page, [
    job("scartato", {
      discard_reason: "ruolo",
      discarded_at: new Date().toISOString(),
    }),
  ])
  await page.goto("/annunci")
  // «nascosto» vale solo a elenco caricato: prima si aspetta la scheda con il conteggio (errore 320)
  const discardedTab = page.getByRole("tab", { name: "Scartati 1" })
  await discardedTab.waitFor()
  await expect(
    page.getByTestId("riga-annuncio").getByText("Magazziniere finto"),
  ).toBeHidden()
  await discardedTab.click()
  await page
    .getByTestId("riga-annuncio")
    .first()
    .getByRole("button")
    .first()
    .click() // apre il dettaglio
  await expect(page.getByText("Scartato: Ruolo · oggi")).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Scarta", exact: true }),
  ).toHaveCount(0)
  await page.getByRole("button", { name: "Ripristina" }).click()
  await expect(page.getByText("Annuncio ripristinato")).toBeVisible()
  expect(sent.at(-1)).toEqual({ status: "nuovo" })
  await page.getByRole("tab", { name: "Tutti" }).click()
  await expect(
    page.getByTestId("riga-annuncio").getByText("Magazziniere finto"),
  ).toBeVisible()
})

test("senza scartati compare l'elenco vuoto", async ({ page }) => {
  await mockJobs(page, [job("nuovo")])
  await page.goto("/annunci")
  await page.getByRole("tab", { name: "Scartati 0" }).click()
  await expect(page.getByText("Nessun annuncio scartato.")).toBeVisible()
})
