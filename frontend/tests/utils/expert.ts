import type { Page } from "@playwright/test"

/** Accende «Mostra dettagli tecnici» solo per questa pagina (risposta delle impostazioni modificata). */
export async function withExpert(page: Page) {
  await page.route("**/api/v1/settings/app", async (route) => {
    if (route.request().method() !== "GET") return route.fallback()
    try {
      const res = await route.fetch()
      const data = await res.json()
      await route.fulfill({ json: { ...data, show_technical: true } })
    } catch {
      // pagina già chiusa a fine test: niente da fare
    }
  })
}
