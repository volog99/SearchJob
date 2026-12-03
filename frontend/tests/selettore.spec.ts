// Selettore del catalogo: Invio premuto mentre l'elenco si aggiorna sceglie la prima voce appena arriva
// (prima la scelta andava persa: gara tra attesa della ricerca e tasto).
import { expect, test } from "@playwright/test"
import { gate } from "./utils/held"
import { newProfile } from "./utils/profiles"

test("Invio prima dei risultati: la zona viene scelta quando arrivano", async ({
  page,
}) => {
  // profilo proprio: le preferenze scritte qui non cambiano gli altri test (errore 304)
  await newProfile(page, `Zona E2E ${Date.now()}`)
  const search = gate() // ricerca in sospeso finché il test non ha premuto Invio (errore 319)
  await page.route("**/api/v1/catalog/comuni?*", async (route) => {
    const q = new URL(route.request().url()).searchParams.get("q") ?? ""
    if (q) await search.wait()
    return route.fulfill({
      json: {
        items: q
          ? [{ id: "016203", label: "Seriate", group: "Lombardia" }]
          : [{ id: "015146", label: "Milano", group: "Lombardia" }],
        total: 1,
      },
    })
  })
  await page.goto("/preferenze")
  const zone = page.getByRole("combobox", { name: "Zona (comune)" })
  await zone.waitFor()
  await expect(zone).not.toContainText("Seriate") // il valore non c'era già
  await zone.click()
  await page.getByLabel("Cerca", { exact: true }).fill("Seriate")
  await search.requested
  await page.keyboard.press("Enter") // prima della risposta
  search.release()
  await expect(zone).toContainText("Seriate")
})
