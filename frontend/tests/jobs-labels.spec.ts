import { expect, test } from "@playwright/test"

const JOB = {
  job: {
    id: "44444444-4444-4444-4444-444444444444",
    profile_id: "p",
    source: "adzuna",
    url: "https://example.com/annuncio",
    status: "pronto",
    data: {
      title: "Addetto vendite",
      company: "Negozio Finto",
      comune: "Bergamo",
    },
  },
  match: {
    job_id: "44444444-4444-4444-4444-444444444444",
    profile_id: "p",
    score: 42,
    ai_fit: 85,
    ats_score: 70,
    pros: ["Esperienza in vendita richiesta", "Vicino a casa"],
    gaps: ["Turni nel weekend"],
    origins: { pros: ["annuncio", "stima"], gaps: ["stima"] },
    labels: [
      { kind: "netto", text: "≈ 1.802 € netti al mese (stima)", malus: 0 },
      {
        kind: "sotto_minimi",
        text: "⚠ Sotto i minimi contrattuali",
        malus: 15,
      },
      { kind: "requisito_mancante", text: "✗ Requisito mancante: C", malus: 0 },
      { kind: "fantasma", text: "Probabilmente non più attivo", malus: 10 },
    ],
    requirements: [],
    scam_flags: ["Commissioni o depositi in criptovalute"],
    excluded_reasons: [],
    status: "nuovo",
  },
}

test("etichette, netto e origine dei motivi", async ({ page }) => {
  for (const path of ["sources", "applications"])
    await page.route(`**/api/v1/profiles/*/${path}`, (r) =>
      r.fulfill({ json: [] }),
    )
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: [JOB] }),
  )
  await page.route("**/api/v1/profiles/*/search/last", (r) =>
    r.fulfill({ json: null }),
  )
  await page.goto("/annunci")
  await page
    .getByTestId("riga-annuncio")
    .first()
    .getByRole("button")
    .first()
    .click() // apre il dettaglio
  const labels = page.getByTestId("etichette-annuncio")
  await expect(labels).toContainText("≈ 1.802 € netti al mese (stima)")
  await expect(labels).toContainText("Sotto i minimi contrattuali")
  await expect(labels).toContainText("Requisito mancante: C")
  await expect(labels).toContainText("Probabilmente non più attivo")
  await expect(page.getByText("Vicino a casa (stima)")).toBeVisible()
  await expect(
    page.getByText("Esperienza in vendita richiesta (stima)"),
  ).toHaveCount(0)
  await expect(
    page.getByRole("link", { name: "Segnala alla Polizia Postale" }),
  ).toBeVisible()
})
