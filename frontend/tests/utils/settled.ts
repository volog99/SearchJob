import type { Locator, Page } from "@playwright/test"

/**
 * La pagina ha smesso di spostarsi (errore 521): c'è `ready` e nessuno scheletro di caricamento è rimasto.
 * Va chiamata prima di aprire un menù a comparsa sotto parti che caricano dopo: se la pagina si sposta col menù
 * aperto, il menù può finire fuori dallo schermo e il clic sull'opzione aspetta fino al timeout.
 * Le parti che compaiono senza scheletro (per esempio la scheda MCP di /collegamenti) si aspettano a parte.
 */
export async function settled(page: Page, ready: Locator) {
  await ready.waitFor()
  await page
    .locator('[data-slot="skeleton"]')
    .first()
    .waitFor({ state: "detached" })
}
