import { expect, test } from "@playwright/test"

// Indagine su chi assume (spec indagine §12): pulsante, avanzamento, giudizio con fonti, fonte bloccata con
// «Incolla il testo». Tutto con risposte finte: nessuna ricerca vera.
const JOB_ID = "55555555-5555-5555-5555-555555555555"
const JOB = {
  job: {
    id: JOB_ID,
    profile_id: "p",
    source: "adzuna",
    url: "https://example.com/annuncio",
    status: "pronto",
    data: { title: "Magazziniere", company: "Ditta Finta" },
  },
  match: null,
}

const BASE = {
  created_at: "2026-12-03T10:00:00Z",
  updated_at: "2026-12-03T10:00:00Z",
  subjects: [{ kind: "azienda", name: "Ditta Finta", included: true }],
}
const RUNNING = {
  ...BASE,
  status: "in_corso",
  progress: 30,
  detail: "Cerco nei motori (3/14)",
}
const READY = {
  ...BASE,
  status: "pronta",
  report: {
    giudizio: [{ frase: "Pagamenti spesso lenti.", fonti: [1] }],
    allarmi: [],
    sezioni: {},
  },
  sources: [
    {
      site: "www.glassdoor.it",
      status: "bloccata",
      url: "https://www.glassdoor.it/finta",
    },
  ],
  evidence: [
    {
      n: 1,
      category: "clienti",
      site: "it.trustpilot.com",
      url: "https://it.trustpilot.com/review/finta",
      excerpt: "Pagano tardi",
      published_at: "2026-03-10",
      match: "certa",
    },
  ],
}

test("indagine: avvio, avanzamento, giudizio e testo incollato", async ({
  page,
}) => {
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
  let current: object | null = null
  let finished = false
  const pasted: unknown[] = []
  await page.route(`**/api/v1/jobs/${JOB_ID}/inquiry`, (r) => {
    if (r.request().method() === "POST") current = RUNNING
    else if (current === RUNNING && finished) current = READY
    return r.fulfill({ json: current })
  })
  await page.route(`**/api/v1/jobs/${JOB_ID}/inquiry/paste`, (r) => {
    pasted.push(r.request().postDataJSON())
    return r.fulfill({ json: READY })
  })

  await page.goto("/annunci")
  // il clic chiede un'indagine nuova solo dopo la prima lettura: la si aspetta
  const read = page.waitForResponse(`**/api/v1/jobs/${JOB_ID}/inquiry`)
  await page
    .getByTestId("riga-annuncio")
    .first()
    .getByRole("button")
    .first()
    .click()
  await read
  await page.getByRole("button", { name: "Indaga su chi assume" }).click()

  const dialog = page.getByRole("dialog", { name: "Indagine su chi assume" })
  await expect(dialog.getByText("Cerco nei motori (3/14)")).toBeVisible()
  finished = true
  await expect(dialog.getByText("Pagamenti spesso lenti.")).toBeVisible()
  await expect(
    dialog.getByRole("link", { name: "Trustpilot · 03/2026" }).first(),
  ).toHaveAttribute("href", "https://it.trustpilot.com/review/finta")

  await dialog.getByRole("button", { name: "Incolla il testo" }).click()
  await dialog
    .getByRole("textbox", { name: "Testo copiato da Glassdoor" })
    .fill("Recensione copiata")
  await dialog.getByRole("button", { name: "Aggiungi alle prove" }).click()
  await expect
    .poll(() => pasted)
    .toEqual([
      {
        site: "www.glassdoor.it",
        url: "https://www.glassdoor.it/finta",
        text: "Recensione copiata",
        subject: "azienda",
      },
    ])
})
