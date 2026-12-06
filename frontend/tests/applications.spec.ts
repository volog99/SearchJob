import { expect, type Page, test } from "@playwright/test"

const BASE = {
  job_id: "j1",
  title: "Magazziniere",
  company: "Acme Finta",
  recipient: "hr@acmefinta.it",
  channel: "form",
  reason: null,
  sent_at: "2026-11-01T09:00:00Z",
  attachments: ["cv"],
  followup_draft: null,
  followup_sent_at: null,
  interview_at: null,
  interview_location: null,
  status_manual: false,
}

async function mockApplications(page: Page, apps: object[]) {
  const calls: { url: string; body: unknown }[] = []
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: apps }),
  )
  await page.route("**/api/v1/applications/**", (route) => {
    const url = route.request().url()
    calls.push({ url, body: route.request().postDataJSON?.() ?? null })
    // elenchi: un oggetto al posto di un elenco romperebbe il dettaglio (es. Debrief)
    if (url.endsWith("/events") || url.endsWith("/debrief"))
      return route.fulfill({ json: [] })
    if (url.endsWith("/interview/prep")) return route.fulfill({ json: null })
    if (url.endsWith("interview.ics"))
      return route.fulfill({
        body: "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n",
        contentType: "text/calendar",
      })
    return route.fulfill({
      json: {
        ...(apps[0] as object),
        followup_sent_at: "2026-11-12T10:00:00Z",
      },
    })
  })
  await page.route("**/api/v1/profiles/*/notifications*", (route) =>
    route.fulfill({ json: [] }),
  )
  return calls
}

test("conferma invio form pronto", async ({ page }) => {
  const calls = await mockApplications(page, [
    {
      ...BASE,
      id: "a1",
      status: "pronta",
      reason: "Modulo compilato: controlla e conferma l'invio",
    },
  ])
  await page.goto("/candidature")
  await page.getByRole("button", { name: "Conferma invio" }).click()
  await expect
    .poll(() => calls.some((c) => c.url.endsWith("/a1/confirm")))
    .toBe(true)
})

test("invia sollecito una volta", async ({ page }) => {
  const calls = await mockApplications(page, [
    {
      ...BASE,
      id: "a2",
      status: "inviata",
      channel: "email",
      followup_draft: "Buongiorno, le scrivo per la candidatura.",
    },
  ])
  await page.goto("/candidature")
  await page.getByRole("button", { name: "Dettagli Magazziniere" }).click()
  await page
    .getByLabel("Testo del sollecito")
    .fill("Buongiorno, testo rivisto.")
  await page.getByRole("button", { name: "Invia sollecito" }).click()
  await expect
    .poll(() => calls.find((c) => c.url.endsWith("/followup/send"))?.body)
    .toEqual({
      text: "Buongiorno, testo rivisto.",
    })
  await expect(page.getByText("✓ Sollecito inviato")).toBeVisible()
})

test("scarica ics", async ({ page }) => {
  const calls = await mockApplications(page, [
    {
      ...BASE,
      id: "a3",
      status: "colloquio",
      interview_at: "2026-11-20T09:30:00Z",
      interview_location: "Bergamo",
    },
  ])
  await page.goto("/candidature")
  await page.getByRole("button", { name: "Dettagli Magazziniere" }).click()
  const download = page.waitForEvent("download")
  await page.getByRole("button", { name: "Scarica evento calendario" }).click()
  expect((await download).suggestedFilename()).toMatch(/\.ics$/)
  expect(calls.some((c) => c.url.endsWith("interview.ics"))).toBe(true)
})

test("stato modificato a mano", async ({ page }) => {
  const calls = await mockApplications(page, [
    { ...BASE, id: "a4", status: "inviata" },
  ])
  await page.goto("/candidature")
  await page.getByRole("button", { name: "Dettagli Magazziniere" }).click()
  const stato = page.getByRole("combobox", { name: "Stato" })
  await stato.waitFor()
  await stato.click()
  await page.getByRole("option", { name: "Offerta" }).click()
  await expect
    .poll(() => calls.find((c) => c.url.endsWith("/a4/status"))?.body)
    .toEqual({ status: "offerta" })
})

test("notizie lette dal centro «Avvisi»", async ({ page }) => {
  let read = false
  await page.route("**/api/v1/profiles/*/avvisi", (route) =>
    route.fulfill({
      json: {
        da_fare: [],
        non_lette: read ? 0 : 1,
        notizie: [
          {
            id: "n1",
            kind: "colloquio",
            title: "Risposta da Acme: colloquio",
            body: null,
            link: "/candidature",
            read,
            created_at: "2026-11-12T10:00:00Z",
          },
        ],
      },
    }),
  )
  await page.route("**/api/v1/notifications/n1/read", (route) => {
    read = true
    return route.fulfill({ json: {} })
  })
  await page.goto("/")
  await page
    .getByRole("button", { name: "Avvisi, 1 notizia non letta" })
    .click()
  await page.getByText("Risposta da Acme: colloquio").click()
  await expect.poll(() => read).toBe(true)
})

test("impostazioni salvate da sole, «Salvato» dopo la risposta", async ({
  page,
}) => {
  let saved: Record<string, unknown> = {}
  await page.route("**/api/v1/settings/app", (route) => {
    if (route.request().method() === "PUT")
      saved = { ...saved, ...route.request().postDataJSON() }
    return route.fulfill({
      json: {
        id: 1,
        score_threshold: 7,
        search_every_hours: 24,
        discovery_every_days: 30,
        followup_days: 10,
        daily_apply_cap: null,
        min_apply_score: null,
        portals: {},
        notify_above_threshold: true,
        weekly_summary_email: false,
      },
    })
  })
  await page.goto("/settings/ricerca")
  await page
    .getByLabel("Soglia di punteggio", { exact: true })
    .selectOption("8") // valori consigliati in tendina (spec Fase 10 §10.4)
  await expect(page.getByTestId("stato-salvataggio")).toContainText(
    "Salvato alle",
  )
  await page.goto("/settings/candidature")
  await page.locator("#campo-followup_days").selectOption("7")
  await expect
    .poll(() => saved)
    .toMatchObject({ score_threshold: 8, followup_days: 7 })
})

test("ricerca in corso si aggiorna", async ({ page }) => {
  let polls = 0
  await page.route("**/api/v1/profiles/*/search/last", (route) => {
    polls += 1
    return route.fulfill({
      json: {
        id: "r",
        profile_id: "p",
        started_at: "2026-11-12T08:00:00Z",
        finished_at: null,
        collected: 5,
        new: 2,
        merged: 0,
        excluded: 0,
        scored: 2,
        above_threshold: 1,
        errors: [],
        status: polls < 2 ? "in_corso" : "completata",
      },
    })
  })
  for (const path of ["sources", "jobs", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (route) =>
      route.fulfill({ json: [] }),
    )
  await page.goto("/annunci")
  await page.getByRole("button", { name: "Ricerca in corso…" }).waitFor()
  await expect(page.getByTestId("riepilogo-ricerca")).toContainText(
    "5 raccolti",
    { timeout: 10000 },
  )
})

test("possibile doppio invio: solo con conferma esplicita", async ({
  page,
}) => {
  const calls = await mockApplications(page, [
    {
      ...BASE,
      id: "a5",
      status: "serve_intervento",
      sent_at: null,
      reason:
        "Potrebbe essere già stata inviata: controlla sul sito o nella posta prima di inviarla di nuovo",
    },
    {
      ...BASE,
      id: "a6",
      job_id: "j2",
      title: "Contabile",
      status: "serve_intervento",
      reason: "L'azienda chiede documenti o informazioni: rispondi tu",
    },
  ])
  await page.goto("/candidature")
  const resend = page.getByRole("button", {
    name: "Non è arrivata: invia di nuovo",
  })
  await resend.waitFor() // «nessun Riprova» vale solo a elenco caricato (errore 320)
  await expect(page.getByRole("button", { name: "Riprova" })).toHaveCount(0)
  await resend.click()
  await expect
    .poll(() => calls.find((c) => c.url.endsWith("/a5/confirm"))?.body)
    .toEqual({ resend: true })
})

test("notifica apre la candidatura giusta", async ({ page }) => {
  await mockApplications(page, [
    { ...BASE, id: "a7", status: "inviata", followup_draft: "Bozza." },
  ])
  await page.goto("/candidature?app=a7")
  await page.getByLabel("Testo del sollecito").waitFor()
})
