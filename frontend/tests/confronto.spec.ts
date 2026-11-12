// Confronto annunci (spec otto funzioni §2.4): casella sulle righe, tabella affiancata, consiglio dell'AI finto.
import { expect, test } from "@playwright/test"

const job = (id: string, title: string, score: number, minutes: number) => ({
  job: {
    id,
    profile_id: "p",
    source: "prova",
    status: "pronto",
    active: true,
    created_at: "2026-11-11T08:00:00",
    data: {
      title,
      company: "Ditta Finta",
      comune: "Bergamo",
      contract: "Tempo indeterminato",
    },
  },
  match: {
    job_id: id,
    profile_id: "p",
    score,
    ai_fit: score,
    pros: ["Esperienza"],
    gaps: [],
    status: "nuovo",
    labels: [],
    excluded_reasons: [],
  },
  commute_minutes: minutes,
})
const JOBS = [
  job("a1", "Magazziniere notturno", 86, 25),
  job("b2", "Carrellista", 78, 40),
  job("c3", "Addetto picking", 71, 30),
  job("d4", "Mulettista", 65, 50),
]

test("sceglie fino a 3 annunci, li confronta e chiede all'AI", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.request().method() === "GET" ? r.fulfill({ json: JOBS }) : r.continue(),
  )
  await page.route("**/api/v1/profiles/*/jobs/compare", (r) =>
    r.fulfill({
      json: {
        scelta: "a1",
        motivi: [
          {
            job_id: "a1",
            campo: "tragitto_minuti",
            testo: "25 minuti contro 40",
          },
        ],
      },
    }),
  )
  await page.goto("/annunci")
  for (const t of [
    "Magazziniere notturno",
    "Carrellista",
    "Addetto picking",
    "Mulettista",
  ])
    await page.getByRole("checkbox", { name: `Confronta «${t}»` }).click()
  const bar = page.getByRole("region", { name: "Confronto" })
  await expect(bar).toContainText("3 annunci scelti (al massimo 3)") // la quarta spiega il limite
  await bar.getByRole("button", { name: "Confronta (3)" }).click()
  await expect(page).toHaveURL(/\/annunci\/confronta\?ids=a1(%2C|,)b2(%2C|,)c3/)
  await expect(
    page.getByRole("columnheader", { name: "Carrellista" }),
  ).toBeVisible()
  const commute = page.getByRole("row", { name: /Tragitto/ })
  await expect(commute.locator('[data-best="true"]')).toHaveText("25 min") // il migliore evidenziato
  await page
    .getByRole("button", { name: "Chiedi all'AI quale conviene" })
    .click()
  const advice = page.getByTestId("consiglio")
  await expect(advice).toContainText("Conviene di più: Magazziniere notturno")
  await expect(advice).toContainText("25 minuti contro 40")
})

test("con meno di 2 annunci spiega cosa fare", async ({ page }) => {
  await page.goto("/annunci/confronta?ids=solo-uno")
  await expect(page.getByText("Servono almeno 2 annunci.")).toBeVisible()
})
