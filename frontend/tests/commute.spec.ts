import { expect, test } from "@playwright/test"
import { newProfile } from "./utils/profiles"

// Tragitto reale (spec Tragitto reale §3): elenco e percorso simulati, nessuna richiesta di rete vera.
const JOB = {
  job: {
    id: "33333333-3333-3333-3333-333333333333",
    profile_id: "p",
    source: "manuale",
    status: "pronto",
    data: { title: "Magazziniere", company: "Ditta Finta", comune: "Bergamo" },
  },
  match: null,
  commute_minutes: 25,
}

test("Preferenze del tragitto e riga con netto reale nella scheda", async ({
  page,
}) => {
  // profilo proprio: le preferenze scritte qui non cambiano gli altri test (errore 304)
  await newProfile(page, `Tragitto E2E ${Date.now()}`)
  await page.route("**/api/v1/commute/fuel-prices", (route) =>
    route.fulfill({
      json: [
        { fuel: "benzina", price: 2.001, week: "2026-11-02", source: "MASE" },
      ],
    }),
  )
  await page.goto("/preferenze")
  await page.getByLabel("Mezzo abituale").selectOption("auto")
  await expect(page.getByLabel("Prezzo (€/l)")).toHaveAttribute(
    "placeholder",
    /media nazionale 2,001 €\/l \(MASE/,
  )
  await page.getByLabel("Consumo (litri ogni 100 km)").fill("6,5")
  await expect(page.getByLabel("Consumo (litri ogni 100 km)")).toHaveValue(
    "6,5",
  )
  await page.getByLabel("Entro").selectOption("30")
  // salvataggio automatico: nessun pulsante «Salva»
  await expect(page.getByTestId("stato-salvataggio")).toContainText(
    "Salvato alle",
  )
  await page.reload()
  await page.getByLabel("Consumo (litri ogni 100 km)").waitFor()
  await expect(page.getByLabel("Consumo (litri ogni 100 km)")).toHaveValue(
    "6,5",
  )

  await page.route("**/api/v1/profiles/*/jobs", (route) =>
    route.fulfill({ json: [JOB] }),
  )
  await page.route("**/api/v1/profiles/*/jobs/*/commute", (route) =>
    // la lettura dice che il percorso manca: la pagina chiede il calcolo (POST)
    route.fulfill({
      json:
        route.request().method() === "GET"
          ? { pending: true }
          : {
              minutes: 25,
              km: 18,
              mode: "auto",
              estimate: false,
              remote: false,
              monthly_cost: 95,
              net: 1500,
              real_net: 1405,
              attribution:
                "© OpenStreetMap contributors · percorsi FOSSGIS/OSRM",
            },
    }),
  )
  await page.goto("/annunci")
  await page.getByRole("button", { name: /Magazziniere/ }).click()
  await expect(page.getByText("≈ 25 min di viaggio")).toBeVisible()
  await page.getByRole("button", { name: "Tragitto e netto reale" }).click()
  await expect(page.getByTestId("tragitto")).toContainText(
    "25 min in auto · 18 km · circa 95 €/mese · netto reale 1405 €",
  )
  await expect(page.getByTestId("tragitto")).toContainText("OpenStreetMap")

  // pulizia: le preferenze tornano vuote (errore n. 46)
  await page.goto("/preferenze")
  await page.getByLabel("Mezzo abituale").selectOption("")
  await page.getByLabel("Consumo (litri ogni 100 km)").fill("")
  await page.getByLabel("Entro").selectOption("")
  // salvataggio automatico: nessun pulsante «Salva»
  await expect(page.getByTestId("stato-salvataggio")).toContainText(
    "Salvato alle",
  )
})
