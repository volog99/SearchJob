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

test("scheda Fonti: cerca, impara con la finestra di apprendimento e aggiungi a mano", async ({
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
  // «Impara» apre la finestra di apprendimento (F56): il backend finto risponde con l'anteprima
  const learned = {
    source_id: "s-layout",
    status: "anteprima",
    step: "ricetta",
    question: null,
    needs_attention: true,
    window_open: false,
    can_resume: false,
    captchas: 0,
    session_saved: false,
    session_expires: null,
    captchas_30d: 0,
    events: [{ n: 1, at: "2026-12-07T10:00:00Z", text: "Ricetta pronta" }],
    last_n: 1,
    preview: [
      { title: "Magazziniere notturno", location: "Brescia" },
      { title: "Carrellista", location: "Brescia" },
    ],
    reason: "",
    recipe: null,
  }
  await page.route("**/api/v1/sources/s-layout/learn*", (r) => {
    calls.push({
      url: r.request().url(),
      body: r.request().postData() ? r.request().postDataJSON() : null,
    })
    return r.request().method() === "GET"
      ? r.fulfill({
          status: 404,
          json: { detail: "Nessun apprendimento in corso per questo sito" },
        })
      : r.fulfill({ json: learned })
  })
  await page.route("**/api/v1/sources/s-layout/learn/confirm", (r) => {
    calls.push({ url: r.request().url(), body: r.request().postDataJSON() })
    return r.fulfill({
      json: { ...learned, status: "finita", needs_attention: false },
    })
  })
  await page.route("**/api/v1/profiles/*/learning", (r) =>
    r.fulfill({ json: [] }),
  )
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
  const finestra = page.getByRole("dialog", { name: /Apprendimento sito/ })
  await expect(finestra).toContainText("https://alto-voto.it/lavora")
  await finestra.getByRole("button", { name: "Impara questo sito" }).click()
  // anteprima prima di usare il sito (revisione Fasi 9–10, errore 5)
  await expect(finestra.getByTestId("anteprima-apprendimento")).toContainText(
    "Magazziniere notturno",
  )
  expect(calls.some((c) => c.url.endsWith("/learn/confirm"))).toBe(false)
  await finestra.getByRole("button", { name: "Usa questo sito" }).click()
  await expect
    .poll(() => calls.some((c) => c.url.endsWith("/learn/confirm")))
    .toBe(true)
  expect(calls.find((c) => c.url.endsWith("/learn") && c.body)?.body).toEqual({
    login_url: null,
    confirmed: true,
  })
  await page.keyboard.press("Escape") // la finestra resta aperta a fine lavoro: si chiude prima di proseguire
  await expect(finestra).toHaveCount(0)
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

test("robots.txt si accende e si spegne senza conferma", async ({ page }) => {
  const state = {
    moderate_rate: true,
    confirm_cost: true,
    respect_robots: true,
    blocked_list: false,
  }
  const bodies: Record<string, unknown>[] = []
  await page.route("**/api/v1/settings/sources-limits", (r) => {
    if (r.request().method() === "GET") return r.fulfill({ json: state })
    const body = r.request().postDataJSON()
    bodies.push(body)
    Object.assign(state, body)
    return r.fulfill({ json: state })
  })
  await page.goto("/settings/ricerca")
  const box = page.getByRole("switch", {
    name: "Rispetto di robots.txt (parte spento",
  })
  await box.waitFor()
  await expect(box).toBeChecked()
  await box.click()
  await expect(box).not.toBeChecked()
  expect(bodies).toEqual([{ respect_robots: false }])
})
