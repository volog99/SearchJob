import { expect, test } from "@playwright/test"

// «Aggiungi al calendario» sulla scheda Concorsi (T6 + T9): la scadenza arriva dal server in .ics, con lo stesso UID
// del feed in abbonamento. Elenco e file simulati: nessun bando vero.
const ROW = {
  job_id: "j1",
  ente: "Comune Finto",
  titolo: "Concorso per istruttori finti",
  scadenza: "2026-12-20",
  url: null,
  fonte: "inpa",
  requisiti: [],
  esito: "unknown",
  seguito: true,
  valutato: true,
  pdf: false,
  ai_letto: false,
  ai_possibile: false,
}

test("concorso: la scadenza si aggiunge al calendario", async ({ page }) => {
  await page.route("**/api/v1/profiles/*/concorsi*", (route) =>
    route.fulfill({
      json: [ROW, { ...ROW, job_id: "j2", scadenza: null }],
    }),
  )
  const asked: string[] = []
  await page.route("**/api/v1/profiles/*/jobs/*/scadenza.ics", (route) => {
    asked.push(route.request().url())
    return route.fulfill({
      body: "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n",
      contentType: "text/calendar",
    })
  })
  await page.goto("/annunci?scheda=concorsi")
  const card = page.getByTestId("concorso-j1")
  await card.waitFor()
  await expect(
    page
      .getByTestId("concorso-j2")
      .getByRole("button", { name: "Aggiungi al calendario" }),
  ).toHaveCount(0) // senza scadenza non c'è nulla da aggiungere
  const download = page.waitForEvent("download")
  await card.getByRole("button", { name: "Aggiungi al calendario" }).click()
  expect((await download).suggestedFilename()).toBe("Scadenza_concorso.ics")
  expect(asked.some((u) => u.includes("/jobs/j1/scadenza.ics"))).toBe(true)
})
