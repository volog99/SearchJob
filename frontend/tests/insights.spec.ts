import { expect, test } from "@playwright/test"

const EMPTY = {
  funnel: { inviate: 0, risposte: 0, positive: 0, colloqui: 0, offerte: 0 },
  groups: [],
  experiments: [],
}
const FULL = {
  funnel: { inviate: 30, risposte: 9, positive: 5, colloqui: 3, offerte: 1 },
  groups: [
    {
      key: "adzuna",
      n: 20,
      any_rate: 0.4,
      positive_rate: 0.25,
      interview_rate: 0.1,
      avg_reply_days: 4.5,
      sufficient: true,
    },
    {
      key: "jsonld",
      n: 10,
      any_rate: 0.1,
      positive_rate: 0,
      interview_rate: 0,
      avg_reply_days: null,
      sufficient: false,
    },
  ],
  experiments: [
    {
      key: "lettera",
      nome: "Lunghezza della lettera",
      status: "active",
      result: null,
      a: { label: "lettera breve", positive: 2, n: 9 },
      b: { label: "lettera lunga", positive: 3, n: 9 },
      verdict: "insufficient",
    },
  ],
}

test("risultati: stato vuoto", async ({ page }) => {
  await page.route("**/api/v1/profiles/*/insights?*", (r) =>
    r.fulfill({ json: EMPTY }),
  )
  await page.route("**/api/v1/profiles/*/insights/proposals", (r) =>
    r.fulfill({ json: [] }),
  )
  await page.goto("/risultati")
  await page.getByTestId("risultati-vuoti").waitFor()
  await expect(page.getByTestId("risultati-vuoti")).toContainText(
    "Ancora nessuna candidatura",
  )
})

test("risultati: esperimento in corso, Applica e Annulla", async ({ page }) => {
  let proposal = {
    id: "p1",
    profile_id: "p",
    kind: "disattiva_fonte",
    target: "s1",
    status: "new",
    evidence: { fonte: "Sito inutile", candidature: 15, positive: 0 },
    new_value: {},
  }
  const actions: string[] = []
  await page.route("**/api/v1/profiles/*/insights?*", (r) =>
    r.fulfill({ json: FULL }),
  )
  await page.route("**/api/v1/profiles/*/insights/proposals", (r) =>
    r.fulfill({ json: [proposal] }),
  )
  await page.route("**/api/v1/insights/proposals/p1/*", (r) => {
    const action = r.request().url().split("/").pop() ?? ""
    actions.push(action)
    proposal = {
      ...proposal,
      status: action === "apply" ? "applied" : "reverted",
    }
    return r.fulfill({ json: proposal })
  })
  await page.goto("/risultati")
  await page.getByTestId("imbuto").waitFor()
  await expect(page.getByTestId("imbuto")).toContainText("30")
  await expect(page.getByTestId("tabella-gruppi")).toContainText(
    "dati ancora insufficienti",
  )
  await expect(page.getByTestId("esperimenti")).toContainText("2 positive su 9")
  await expect(page.getByTestId("esperimenti")).toContainText(
    "dati ancora insufficienti",
  )
  const cards = page.getByTestId("proposte")
  await expect(cards).toContainText(
    "Sito inutile: 15 candidature, nessuna risposta positiva",
  )
  await cards.getByRole("button", { name: "Applica" }).click()
  await expect(cards.getByRole("button", { name: "Annulla" })).toBeVisible()
  await cards.getByRole("button", { name: "Annulla" }).click()
  await expect.poll(() => actions).toEqual(["apply", "revert"])
})
