// «Salva da qualunque sito» (spec otto funzioni §2.2): pulsante nei preferiti e finestra /importa.
import { expect, test } from "@playwright/test"

test("il pulsante dei preferiti è in Impostazioni → Generale", async ({
  page,
}) => {
  await page.goto("/settings/generale")
  const link = page.getByTestId("bookmarklet")
  await link.waitFor()
  await expect(link).toHaveAttribute("href", /^javascript:/)
  await expect(page.getByText("Trascina il pulsante")).toBeVisible()
})

test("aperta a mano, /importa spiega da dove si usa", async ({ page }) => {
  await page.goto("/importa")
  await page.getByText(/si apre dal pulsante/).waitFor()
})

test("riceve l'annuncio dalla pagina che l'ha aperta e lo salva", async ({
  page,
  context,
}) => {
  let body: Record<string, unknown> = {}
  await context.route("**/api/v1/profiles/*/jobs", (route) => {
    if (route.request().method() !== "POST") return route.continue()
    body = route.request().postDataJSON()
    return route.fulfill({ json: { id: "compito-finto", status: "queued" } })
  })
  await context.route("**/api/v1/tasks/compito-finto", (route) =>
    route.fulfill({
      json: {
        id: "compito-finto",
        status: "done",
        result: { job_id: "annuncio-finto" },
      },
    }),
  )
  await page.goto("/settings/generale") // la pagina «dell'annuncio» che apre la finestra
  const [popup] = await Promise.all([
    context.waitForEvent("page"),
    page.evaluate(() => {
      // e2e-schemi: ok, apre solo la finestra e manda un messaggio: serve il documento, non l'interfaccia
      const w = window.open("/importa", "searchjob")
      window.addEventListener("message", (e) => {
        if (e.source === w && e.data === "searchjob-ready")
          w?.postMessage(
            {
              type: "searchjob-import",
              url: "https://portale.example/annuncio/1",
              title: "Magazziniere",
              text: "Cercasi magazziniere a Bergamo",
              jsonld: ['{"@type":"JobPosting","validThrough":"2026-12-01"}'],
            },
            location.origin,
          )
      })
    }),
  ])
  // la finestra nuova carica l'app da zero: su Windows può superare i 5 s di expect (errore 320)
  await popup.getByText("Salvato in SearchJob").waitFor()
  await expect(popup.getByRole("link", { name: "Apri" })).toHaveAttribute(
    "href",
    "/annunci?annuncio=annuncio-finto",
  )
  expect(body.url).toBe("https://portale.example/annuncio/1")
  expect(String(body.text)).toContain("Cercasi magazziniere")
  expect(body.jsonld).toEqual([
    '{"@type":"JobPosting","validThrough":"2026-12-01"}',
  ])
})
