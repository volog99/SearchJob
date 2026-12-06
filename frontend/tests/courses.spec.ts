import { expect, test } from "@playwright/test"
import { withExpert } from "./utils/expert"

// Corsi gratuiti (spec Corsi gratuiti §7): lacune e ricerca simulate, nessuna ricerca web vera.
test("lacuna → Cerca corsi gratuiti → risultati → Segna come seguito", async ({
  page,
}) => {
  await page.route("**/api/v1/profiles/*/improvements", (route) =>
    route.fulfill({
      json: [
        {
          id: "lacuna:haccp",
          kind: "lacuna",
          title: "Haccp",
          why: "Richiesto in 4 annunci.",
          weight: "medio",
          weight_text: "Pesa abbastanza",
          action: "corsi",
          gap: "haccp",
          courses: [],
        },
      ],
    }),
  )
  await page.route("**/api/v1/profiles/*/courses/search", (route) =>
    route.fulfill({
      json: {
        items: [
          {
            id: "k1",
            title: "Corso HACCP gratuito GOL",
            provider: "regione.lombardia.it",
            url: "https://www.regione.lombardia.it/corso-haccp",
            free: true,
            deadline: "2026-12-15",
            fallback: false,
          },
        ],
        fallback: false,
        notice: null,
        summary_tokens: 2400,
      },
    }),
  )
  await page.route("**/api/v1/profiles/*/courses/k1/summary", (route) =>
    route.fulfill({
      json: {
        riassunto: "Corso HACCP online per disoccupati.",
        durata: "12 ore",
        requisiti: ["disoccupato"],
      },
    }),
  )
  let taken = false
  await page.route("**/api/v1/profiles/*/courses/taken", (route) => {
    taken = true
    return route.fulfill({
      json: { id: "t", profile_id: "p", title: "Corso HACCP gratuito GOL" },
    })
  })
  await withExpert(page)
  await page.goto("/profilo")
  await page.getByRole("button", { name: "Corsi", exact: true }).click()
  await page.getByRole("button", { name: "Cerca corsi gratuiti" }).click()
  await expect(page.getByText("gratuito/finanziato")).toBeVisible()
  await expect(page.getByText(/iscrizioni entro 1?5\/12\/2026/)).toBeVisible()
  await page
    .getByRole("button", {
      name: /Riassumi con l'AI.*\(al massimo ~2400 token\)/, // con la stima del costo
    })
    .click()
  await expect(page.getByTestId("riassunto-corso")).toContainText("12 ore")
  await page.getByRole("button", { name: "Segna come seguito" }).click()
  await expect(page.getByRole("button", { name: "Seguito ✓" })).toBeVisible()
  expect(taken).toBe(true)
})
