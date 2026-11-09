import { expect, test } from "@playwright/test"

const company = (id: string, name: string, extra: object = {}) => ({
  company: {
    id,
    profile_id: "p",
    name,
    domain: `${id}.it`,
    municipality: "Bergamo",
    found_by: ["osm", "web"],
  },
  excluded: null,
  contacts: [
    { id: `c${id}`, company_id: id, kind: "email", value: `hr@${id}.it` },
  ],
  score: null,
  summary: "",
  ...extra,
})
const COMPANIES = [
  company("a", "Logistica Rossi"),
  company("b", "Ditta Bloccata", {
    excluded: "Bloccata: non contattare (lo ha chiesto l'azienda)",
  }),
  company("c", "Bar Centrale", { contacts: [] }),
]

test("aziende: trova, prepara, invia, contatto a mano e spontanea", async ({
  page,
}) => {
  let outreach: Record<string, unknown>[] = []
  const bodies: Record<string, unknown> = {}
  await page.route("**/api/v1/companies/sectors", (r) =>
    r.fulfill({ json: [{ key: "logistica", nome: "Logistica e magazzino" }] }),
  )
  await page.route("**/api/v1/profiles/*/companies", (r) =>
    r.fulfill({ json: COMPANIES }),
  )
  await page.route("**/api/v1/profiles/*/companies/find", (r) =>
    r.fulfill({
      json: {
        companies: COMPANIES,
        warnings: [],
        attribution: "© OpenStreetMap contributors",
      },
    }),
  )
  await page.route("**/api/v1/profiles/*/outreach", (r) => {
    if (r.request().method() === "POST") {
      bodies.prepare = r.request().postDataJSON()
      outreach = [
        {
          id: "o1",
          company_id: "a",
          profile_id: "p",
          status: "draft",
          recipient: "hr@a.it",
          letter: "Gentile Logistica Rossi",
        },
        {
          id: "o2",
          company_id: "c",
          profile_id: "p",
          status: "manual",
          channel: "manual",
        },
      ]
    }
    return r.fulfill({ json: outreach })
  })
  await page.route("**/api/v1/profiles/*/outreach/approve", (r) => {
    bodies.approve = r.request().postDataJSON()
    outreach[0] = { ...outreach[0], status: "queued" }
    return r.fulfill({ json: [outreach[0]] })
  })
  await page.route("**/api/v1/outreach/o2/manual", (r) => {
    bodies.manual = r.request().postDataJSON()
    outreach = outreach.filter((o) => o.id !== "o2")
    return r.fulfill({ json: { id: "o2", status: "sent" } })
  })
  await page.goto("/aziende")
  await page.getByRole("button", { name: "Trova aziende" }).click()
  const table = page.getByTestId("aziende-trovate")
  await expect(table).toContainText("Logistica Rossi")
  await expect(
    page.getByRole("checkbox", { name: "Seleziona Ditta Bloccata" }),
  ).toBeDisabled()
  await page
    .getByRole("checkbox", { name: "Seleziona Logistica Rossi" })
    .check()
  await page.getByRole("checkbox", { name: "Seleziona Bar Centrale" }).check()
  await page.getByRole("button", { name: "Prepara selezionate" }).click()
  await expect(page.getByTestId("da-inviare")).toContainText("Da approvare")
  expect(bodies.prepare).toMatchObject({ company_ids: ["a", "c"] })

  await page.getByRole("checkbox", { name: "Approva Logistica Rossi" }).check()
  await page.getByRole("button", { name: "Invia selezionate" }).click()
  await expect(page.getByTestId("da-inviare")).toContainText("In coda")
  expect(bodies.approve).toEqual({ outreach_ids: ["o1"] })

  await page.getByRole("tab", { name: "Da contattare a mano" }).click()
  await expect(page.getByTestId("da-contattare-a-mano")).toContainText(
    "Bar Centrale",
  )
  await page.getByRole("button", { name: "Fatto: contattata" }).click()
  await expect.poll(() => bodies.manual).toEqual({ outcome: "contattata" })
})

test("etichetta Spontanea in Candidature", async ({ page }) => {
  await page.route("**/api/v1/profiles/*/applications", (r) =>
    r.fulfill({
      json: [
        {
          id: "x1",
          job_id: "j1",
          title: "Candidatura spontanea",
          company: "Logistica Rossi",
          recipient: "hr@a.it",
          channel: "email",
          status: "inviata",
          reason: null,
          sent_at: "2026-11-09T10:00:00",
          attachments: [],
          kind: "spontaneous",
        },
      ],
    }),
  )
  await page.goto("/candidature")
  await expect(page.getByText("Spontanea", { exact: true })).toBeVisible()
})
