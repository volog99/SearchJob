// Riquadro «Servizi per te» negli Obblighi (T17): servizi pubblici e avvisi con fonte e data, mai consulenza.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import type { PublicServicesOut } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let View: typeof import("../../src/components/Obligations/PublicServicesCard").PublicServicesView

beforeAll(async () => {
  registerDom()
  View = (await import("../../src/components/Obligations/PublicServicesCard"))
    .PublicServicesView
})
afterAll(unregisterDom)

const data: PublicServicesOut = {
  region: "Lombardia",
  age_known: false,
  disclaimer: "Informazioni generali, non consulenza.",
  services: [
    {
      key: "garanzia_giovani",
      title: "Garanzia Giovani (fino a 29 anni)",
      text: "Chiedi al Centro per l'impiego della tua Regione (Lombardia).",
      link: "https://lavoro.gov.it/pn-giovani-donne-lavoro/",
      source: "https://lavoro.gov.it/pn-giovani-donne-lavoro/",
      verified_on: "2026-12-03",
      uncertain: true,
    },
  ],
  notices: [
    {
      key: "collocamento_mirato",
      title: "Collocamento mirato (L. 68/1999)",
      text: "Se vuoi, indicalo nelle Preferenze.",
      law: "L. 68/1999",
      law_date: "1999-03-12",
      source: "https://www.normattiva.it/",
      verified_on: "2026-12-03",
      app_link: "/preferenze",
    },
  ],
}

describe("servizi pubblici", () => {
  test("servizi e avvisi con fonte, data di verifica e avvertenza", async () => {
    const m = await mountInRouter(<View data={data} />)
    const text = m.container.textContent ?? ""
    expect(text).toContain("Garanzia Giovani")
    expect(text).toContain("verificato il 03/12/2026")
    expect(text).toContain("da confermare con il CPI")
    expect(text).toContain("L. 68/1999 del 12/03/1999")
    expect(text).toContain("non consulenza")
    expect(text).not.toContain("Indica età e comune")
    const external = m.container.querySelector(
      'a[href="https://lavoro.gov.it/pn-giovani-donne-lavoro/"]',
    )
    expect(external?.getAttribute("rel")).toContain("noreferrer")
    expect(m.container.querySelector('a[href="/preferenze"]')).not.toBeNull()
    m.unmount()
  })

  test("senza regione suggerisce di completare il profilo, senza obbligarlo", async () => {
    const m = await mountInRouter(
      <View data={{ ...data, region: null, services: [], notices: [] }} />,
    )
    expect(m.container.textContent).toContain("Indica età e comune")
    m.unmount()
  })
})
