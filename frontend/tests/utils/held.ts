import type { Page } from "@playwright/test"

/**
 * Tiene in sospeso le risposte di un'API finché il test non chiama `release()` (errore 319): lo stato «in
 * caricamento» si controlla senza finestre a tempo. `requested` si risolve alla prima richiesta, cioè quando
 * la pagina è montata, qualunque sia il tempo di avvio dell'interfaccia (sul runner Windows anche oltre 5 s).
 */
export async function holdApi(page: Page, url: string, method = "GET") {
  let release = () => {}
  const open = new Promise<void>((r) => {
    release = r
  })
  let asked = () => {}
  const requested = new Promise<void>((r) => {
    asked = r
  })
  await page.route(url, async (route) => {
    if (route.request().method() !== method) return route.continue()
    asked()
    await open
    return route.continue()
  })
  return { requested, release }
}

/**
 * Lo stesso per le risposte simulate con `route.fulfill`: nella route si chiama `await held.wait()`, che segna la
 * richiesta (`requested`) e la tiene in sospeso finché il test non chiama `release()`. Al posto dei ritardi fissi
 * (`setTimeout` nella route), che scadono prima o dopo a seconda della velocità del PC (errore 319).
 */
export function gate() {
  let release = () => {}
  const open = new Promise<void>((r) => {
    release = r
  })
  let asked = () => {}
  const requested = new Promise<void>((r) => {
    asked = r
  })
  const wait = () => {
    asked()
    return open
  }
  return { requested, release, wait }
}
