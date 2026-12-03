import { expect, test } from "@playwright/test"
import { gate } from "./utils/held"

import { newProfile } from "./utils/profiles"

// Supporto Formazione e Lavoro in Obblighi (lavori rimandati R4): non più nelle Preferenze.

test("SFL in Obblighi con la prossima scadenza; le Preferenze rimandano lì", async ({
  page,
}) => {
  await newProfile(page, `Sfl ${Date.now()}`)
  await page.goto("/preferenze")
  const obligations = page.getByRole("link", { name: "Obblighi" }).last()
  await obligations.waitFor() // l'assenza vale solo a pagina caricata (errore 320)
  await expect(
    page.getByText("Ricevo il Supporto Formazione e Lavoro"),
  ).toHaveCount(0)
  await obligations.click()
  // la prima scrittura arriva al server per ultima: non deve cancellare la data scritta dopo (S3)
  let puts = 0
  let first = true
  const firstPut = gate() // trattenuta finché la data non è cambiata, senza ritardi fissi (errore 320)
  await page.route("**/api/v1/profiles/*/preferences", async (route) => {
    if (route.request().method() !== "PUT") return route.continue()
    if (first) {
      first = false
      await firstPut.wait()
    }
    await route.continue()
  })
  page.on("response", (r) => {
    if (r.url().includes("/preferences") && r.request().method() === "PUT")
      puts++
  })
  const sfl = page.getByTestId("sfl")
  await sfl.getByLabel(/Ricevo il Supporto Formazione e Lavoro/).check()
  await sfl.getByLabel("Data dell'ultima conferma su SIISL").fill("2026-11-01")
  // la prima scrittura è in viaggio (trattenuta) mentre si cambia la data; l'app mette la seconda in fila
  // (`scope` della mutazione) e la manda dopo la prima: alla fine le scritture sono due
  await firstPut.requested
  await expect(page.getByTestId("sfl-scadenza")).toContainText("30/01/2027")
  firstPut.release()
  await expect.poll(() => puts).toBe(2) // ricaricare prima perderebbe un salvataggio ancora in viaggio
  await page.reload()
  await page.getByTestId("sfl-scadenza").waitFor()
  await expect(page.getByTestId("sfl-scadenza")).toContainText("30/01/2027")
})

test("una preferenza cambiata resta dopo il ricaricamento senza premere nulla", async ({
  page,
}) => {
  await newProfile(page, `Auto ${Date.now()}`)
  await page.goto("/preferenze")
  await page.getByLabel("Consumo (litri ogni 100 km)").fill("7")
  await expect(page.getByTestId("stato-salvataggio")).toContainText(
    "Salvato alle",
  )
  await page.reload()
  await page.getByLabel("Consumo (litri ogni 100 km)").waitFor()
  await expect(page.getByLabel("Consumo (litri ogni 100 km)")).toHaveValue("7")
})
