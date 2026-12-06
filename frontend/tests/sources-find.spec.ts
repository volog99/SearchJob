import { expect, test } from "@playwright/test"

const PROPOSAL = {
  id: "s-layout",
  profile_id: "p",
  kind: "sito",
  name: "Magazzini Bianchi",
  status: "proposta",
  config: {
    domain: "alto-voto.it",
    url: "https://alto-voto.it/lavora",
    classe: "layout",
    pertinenza: 70,
  },
}
const BROKEN = {
  id: "s-err",
  profile_id: "p",
  kind: "jooble",
  name: "Jooble",
  status: "errore",
  last_error: "Jooble: inserisci la chiave API nelle impostazioni delle fonti",
  config: {},
}

async function emptyJobsPage(page: import("@playwright/test").Page) {
  for (const path of ["applications", "jobs"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
}

test("scheda Fonti: cerca, impara con conferma del costo e aggiungi a mano", async ({
  page,
}) => {
  await emptyJobsPage(page)
  const calls: { url: string; body: unknown }[] = []
  let sources: object[] = [BROKEN]
  await page.route("**/api/v1/profiles/*/sources", (r) =>
    r.fulfill({ json: sources }),
  )
  await page.route("**/api/v1/profiles/*/sources/discover", (r) => {
    calls.push({ url: r.request().url(), body: r.request().postDataJSON() })
    sources = [BROKEN, PROPOSAL]
    return r.fulfill({
      json: { id: "t-d", kind: "discovery.run", status: "queued", payload: {} },
    })
  })
  await page.route("**/api/v1/tasks/t-d", (r) =>
    r.fulfill({
      json: {
        id: "t-d",
        kind: "discovery.run",
        status: "done",
        progress: 100,
        payload: {},
      },
    }),
  )
  await page.route("**/api/v1/profiles/*/sources/activate", (r) => {
    const body = r.request().postDataJSON()
    calls.push({ url: r.request().url(), body })
    return r.fulfill({
      json: [
        body.confirmed
          ? {
              domain: "alto-voto.it",
              status: "proposta",
              source_id: "s-layout",
              preview: [
                { title: "Magazziniere notturno" },
                { title: "Carrellista" },
              ],
            }
          : {
              domain: "alto-voto.it",
              status: "conferma_costo",
              estimate: 4200,
            },
      ],
    })
  })
  await page.route("**/api/v1/sources/s-layout", (r) => {
    calls.push({ url: r.request().url(), body: r.request().postDataJSON() })
    return r.fulfill({ json: { ...PROPOSAL, status: "attiva" } })
  })
  await page.route("**/api/v1/profiles/*/sources/manual", (r) => {
    calls.push({ url: r.request().url(), body: r.request().postDataJSON() })
    return r.fulfill({
      json: { ...PROPOSAL, id: "s-mano", name: "Azienda a mano" },
    })
  })
  await page.route("**/api/v1/sources/reviews/*", (r) =>
    r.fulfill({ json: [] }),
  )
  // le Preferenze devono essere arrivate prima di scrivere (su Windows lento arrivavano dopo)
  const prefsLoaded = page.waitForResponse("**/api/v1/profiles/*/preferences")
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  const tab = page.getByTestId("scheda-fonti")
  await expect(tab.getByTestId("tabella-fonti")).toContainText("Errore")
  await expect(tab).toContainText("inserisci la chiave API")
  await prefsLoaded
  await tab.getByLabel("Mansioni (dalle Preferenze)").fill("Carrellista")
  await tab.getByLabel("Zona").fill("Brescia")
  await tab.getByRole("button", { name: "Cerca nuove fonti" }).click()
  await expect(tab.getByTestId("proposte-fonti")).toContainText(
    "Sito da imparare",
  )
  expect(calls[0].body).toEqual({ roles: ["Carrellista"], zone: "Brescia" })
  await tab.getByRole("button", { name: "Impara Magazzini Bianchi" }).click()
  await expect(page.getByTestId("conferma")).toContainText("4200 token")
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Impara" })
    .click()
  // anteprima prima di usare il sito (revisione Fasi 9–10, errore 5)
  await expect(page.getByTestId("conferma")).toContainText(
    "Ho letto 2 annunci di prova",
  )
  await expect(page.getByTestId("conferma")).toContainText(
    "Magazziniere notturno",
  )
  expect(calls.some((c) => c.url.endsWith("/sources/s-layout"))).toBe(false)
  await page
    .getByTestId("conferma")
    .getByRole("button", { name: "Usa questo sito" })
    .click()
  await expect
    .poll(() => calls.some((c) => c.url.endsWith("/sources/s-layout")))
    .toBe(true)
  const activations = calls.filter((c) => c.url.endsWith("/activate"))
  expect(
    activations.map((c) => (c.body as { confirmed: boolean }).confirmed),
  ).toEqual([false, true])
  await tab
    .getByLabel(/Aggiungi a mano/)
    .fill("https://www.azienda.it/lavora-con-noi")
  await tab.getByRole("button", { name: "Aggiungi" }).click()
  await expect
    .poll(() => calls.find((c) => c.url.endsWith("/sources/manual"))?.body)
    .toEqual({ url: "https://www.azienda.it/lavora-con-noi" })
})

test("cercando un'azienda per nome si propone il suo indirizzo, senza aggiungere nulla", async ({
  page,
}) => {
  await emptyJobsPage(page)
  const added: unknown[] = []
  await page.route("**/api/v1/profiles/*/sources", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/profiles/*/sources/manual", (r) => {
    added.push(r.request().postDataJSON())
    return r.fulfill({ json: PROPOSAL })
  })
  await page.route("**/api/v1/sources/ats-companies*", (r) =>
    r.fulfill({
      json: [
        {
          name: "Acme Italia",
          vendor: "join",
          url: "https://join.com/companies/acme",
        },
      ],
    }),
  )
  await page.goto("/annunci")
  await page.getByRole("tab", { name: /Fonti/ }).click()
  const tab = page.getByTestId("scheda-fonti")
  await tab.getByLabel("Cerca un'azienda per nome").fill("acme")
  await tab.getByRole("button", { name: /Acme Italia/ }).click()
  await expect(tab.getByLabel(/Aggiungi a mano/)).toHaveValue(
    "https://join.com/companies/acme",
  )
  expect(added).toEqual([])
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
  await page.getByRole("button", { name: "Scarica", exact: true }).click()
  await page.getByRole("menuitem", { name: "Scarica Excel" }).click()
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
