// Affinità in locale (T7): «Annunci simili» nel dettaglio e modello nelle Impostazioni (dati finti, nessuna rete).
import { expect, test } from "@playwright/test"

const ID = "33333333-3333-3333-3333-333333333333"
const JOB = {
  job: {
    id: ID,
    profile_id: "p",
    source: "manuale",
    url: null,
    status: "pronto",
    data: {
      title: "Magazziniere notturno",
      company: "Logistica Finta",
      comune: "Bergamo",
    },
  },
  match: {
    job_id: ID,
    profile_id: "p",
    score: 80,
    pros: [],
    gaps: [],
    scam_flags: [],
    excluded_reasons: [],
    status: "nuovo",
  },
}

test("nel dettaglio compaiono gli annunci simili con il possibile doppione", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: [JOB] }),
  )
  await page.route("**/api/v1/profiles/*/jobs/*/similar", (r) =>
    r.fulfill({
      json: [
        {
          id: "s1",
          title: "Magazziniere di notte",
          company: "Logistica Finta",
          affinity: 96,
          duplicate: true,
        },
        {
          id: "s2",
          title: "Addetto logistica",
          company: "Altra Finta",
          affinity: 71,
          duplicate: false,
        },
      ],
    }),
  )
  // si controlla dopo la risposta, non entro 5 s da goto: sul runner Windows l'avvio può superarli (errore 319)
  const similar = page.waitForResponse("**/api/v1/profiles/*/jobs/*/similar")
  await page.goto(`/annunci?annuncio=${ID}`)
  await similar
  const box = page.getByRole("region", { name: "Annunci simili" })
  await expect(box).toBeVisible()
  await expect(box.getByText("Possibile doppione")).toHaveCount(1)
  await expect(box.getByText("96%", { exact: true })).toBeVisible()
})

test("senza modello: niente riquadro e nelle Impostazioni il pulsante per scaricarlo", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/jobs", (r) =>
    r.fulfill({ json: [JOB] }),
  )
  await page.route("**/api/v1/affinity/status", (r) =>
    r.fulfill({ json: { available: false, size_mb: 0 } }),
  )
  const similar = page.waitForResponse("**/api/v1/profiles/*/jobs/*/similar")
  await page.goto(`/annunci?annuncio=${ID}`)
  await similar // errore 319; «niente riquadro» vale solo a risposta dei simili arrivata
  await expect(
    page.getByRole("heading", { name: "Magazziniere notturno" }),
  ).toBeVisible()
  await expect(
    page.getByRole("region", { name: "Annunci simili" }),
  ).toHaveCount(0)
  await page.goto("/settings/valutazione")
  const card = page.getByTestId("modello-affinita")
  await card.waitFor()
  await expect(card).toContainText("Non ancora scaricato")
  await expect(
    card.getByRole("button", { name: "Scarica il modello" }),
  ).toBeVisible()
})
