import { expect, test } from "@playwright/test"

const PROPOSED = {
  id: "s1",
  profile_id: "p",
  titolo: "Riorganizzazione del magazzino",
  situazione: "Il magazzino era disordinato",
  compito: "",
  azione: "Ho riorganizzato il magazzino",
  risultato: "",
  riflessione: "",
  competenze: ["Organizzazione"],
  confermata: false,
}

test("storie: proposta, completamento e conferma", async ({ page }) => {
  let stories: (typeof PROPOSED)[] = []
  let saved: Record<string, unknown> | undefined
  await page.route("**/api/v1/profiles/*/stories", (r) =>
    r.fulfill({ json: stories }),
  )
  await page.route("**/api/v1/profiles/*/stories/propose", (r) => {
    stories = [PROPOSED]
    return r.fulfill({ json: stories })
  })
  await page.route("**/api/v1/stories/s1", (r) => {
    saved = r.request().postDataJSON()
    stories = [{ ...PROPOSED, ...(saved as object) }]
    return r.fulfill({ json: stories[0] })
  })
  await page.goto("/profilo")
  await page.getByRole("button", { name: "Proponi storie" }).click()
  const story = page.getByTestId("storia")
  await expect(story).toContainText("Da confermare")
  await expect(
    page.getByLabel("Risultato di Riorganizzazione del magazzino"),
  ).toHaveValue("")
  await page
    .getByLabel("Riflessione di Riorganizzazione del magazzino")
    .fill("Coinvolgerei prima i colleghi")
  await page.getByRole("button", { name: "Conferma storia" }).click()
  await expect.poll(() => saved?.confermata).toBe(true)
  expect(saved?.riflessione).toBe("Coinvolgerei prima i colleghi")
  await expect(story).not.toContainText("Da confermare")
})

test("storie: la proposta arrivata mentre l'elenco si carica non si perde", async ({
  page,
}) => {
  // la prima lettura dell'elenco parte vuota e risponde solo dopo la proposta (PC lento, errore 317)
  let stories: (typeof PROPOSED)[] = []
  let release = () => {}
  const firstRead = new Promise<void>((r) => {
    release = r
  })
  let reads = 0
  await page.route("**/api/v1/profiles/*/stories", async (r) => {
    const answer = stories
    if (reads++ === 0) await firstRead
    return r.fulfill({ json: answer })
  })
  await page.route("**/api/v1/profiles/*/stories/propose", (r) => {
    stories = [PROPOSED]
    return r.fulfill({ json: stories })
  })
  await page.goto("/profilo")
  const proposed = page.waitForResponse("**/stories/propose")
  await page.getByRole("button", { name: "Proponi storie" }).click()
  await proposed
  release()
  await expect(page.getByTestId("storia")).toContainText("Da confermare")
})
