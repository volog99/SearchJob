// R10 Candidature: copia dell'annuncio (F26), «Chi conosco qui», conferma dalla posta (F24). API simulate, dati finti.
import { expect, type Page, test } from "@playwright/test"

test.use({ viewport: { width: 1366, height: 768 } })

const BASE = {
  job_id: "j1",
  title: "Magazziniere",
  company: "Ditta Finta",
  location: "Bologna",
  recipient: "hr@ditta-finta.example",
  channel: "email",
  reason: null,
  sent_at: "2026-11-03T08:00:00Z",
  created_at: "2026-11-02T08:00:00Z",
  attachments: ["CV_finto.pdf"],
  followup_draft: null,
  followup_sent_at: null,
  interview_at: null,
  interview_location: null,
  status_manual: false,
  kind: "job",
  self_reported: false,
}

async function mock(
  page: Page,
  app: Record<string, unknown>,
  events: unknown[] = [],
  posting: unknown = {
    title: "Magazziniere",
    company: "Ditta Finta",
    url: "https://esempio.example/lavoro/1",
    text: "Carico e scarico merci.",
    requirements: ["Patentino carrelli"],
    saved_at: "2026-11-02T08:00:00Z",
  },
) {
  await page.route("**/api/v1/profiles/*/applications", (route) =>
    route.fulfill({ json: [app] }),
  )
  await page.route("**/api/v1/profiles/*/notifications*", (route) =>
    route.fulfill({ json: [] }),
  )
  await page.route("**/api/v1/applications/*/events", (route) =>
    route.fulfill({ json: events }),
  )
  await page.route("**/api/v1/applications/*/posting", (route) =>
    route.fulfill({ json: posting }),
  )
  await page.route("**/api/v1/profiles/*/jobs/*/known-contacts", (route) =>
    route.fulfill({
      json: [
        {
          id: "k1",
          title: "Anna Finta",
          role: "Responsabile magazzino",
          email: "anna@ditta-finta.example",
          tie_strength: "forte",
          last_contact: null,
        },
      ],
    }),
  )
}

test("copia dell'annuncio e «Chi conosco qui» nel dettaglio", async ({
  page,
}) => {
  await mock(page, { ...BASE, id: "a1", status: "inviata" })
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(detail).toContainText("Chi conosco in questa azienda")
  await expect(detail).toContainText("Anna Finta")
  const copy = page.getByTestId("copia-annuncio")
  await copy.getByText("Copia dell'annuncio").click()
  await expect(copy).toContainText("Carico e scarico merci.")
  await expect(copy).toContainText("Patentino carrelli")
  await expect(copy).toContainText("Come era il")
  await expect(
    copy.getByRole("button", { name: "Copia il testo" }),
  ).toBeVisible()
})

test("annuncio senza testo salvato: lo dice e non finge", async ({ page }) => {
  await mock(page, { ...BASE, id: "a2", status: "inviata" }, [], {
    title: "Magazziniere",
    company: "Ditta Finta",
    url: null,
    text: null,
    requirements: [],
    saved_at: null,
  })
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const copy = page.getByTestId("copia-annuncio")
  await copy.getByText("Copia dell'annuncio").click()
  await expect(copy).toContainText("non è stato salvato il testo")
})

test("segnata da te: in attesa della posta, poi confermata", async ({
  page,
}) => {
  const outside = {
    ...BASE,
    id: "a3",
    status: "inviata",
    channel: "fuori:passaparola",
    self_reported: true,
  }
  await mock(page, outside)
  await page.goto("/candidature")
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  const detail = page.getByTestId("dettaglio-candidatura")
  await expect(detail).toContainText("segnata da te")
  await expect(detail).toContainText("Si chiude da sola")
  await expect(page.getByTestId("copia-annuncio")).toHaveCount(0)
  await page.unrouteAll({ behavior: "ignoreErrors" })
  await mock(page, outside, [
    {
      id: "e1",
      kind: "conferma_da_posta",
      detail: "L'azienda ha risposto",
      screenshot: false,
      created_at: "2026-11-10T09:00:00Z",
    },
  ])
  await page.reload()
  await page.getByRole("heading", { level: 1 }).first().waitFor()
  await expect(page.getByTestId("dettaglio-candidatura")).toContainText(
    "Confermata dalla posta il",
  )
})
