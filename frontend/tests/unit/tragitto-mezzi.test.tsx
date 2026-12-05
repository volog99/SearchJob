// Tragitto con i mezzi da Transitous (piano fonti-mappa F1): link visibile alle fonti, niente km inventati.
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { renderToStaticMarkup } from "react-dom/server"

import type { CommuteOut, OfferColumn } from "../../src/client"
import {
  CommuteAttribution,
  commuteText,
} from "../../src/components/Jobs/CommuteLine"
import { TransitSourcesNote } from "../../src/components/Jobs/TransitSources"
import { ROWS } from "../../src/components/Offers/offerRows"

const source = (path: string) =>
  readFileSync(join(import.meta.dir, "../../src", path), "utf-8")

describe("minuti dei mezzi in elenco, confronto e mappa", () => {
  test("con il modo «mezzi» il link alle fonti di Transitous è visibile", () => {
    const html = renderToStaticMarkup(<TransitSourcesNote mode="mezzi" />)
    expect(html).toContain('href="https://transitous.org/sources/"')
    expect(html).toContain("OpenStreetMap")
  })

  test("avvisa che i minuti possono essere stime, fuori dal link", () => {
    const html = renderToStaticMarkup(<TransitSourcesNote mode="mezzi" />)
    const link = html.slice(html.indexOf("<a "), html.indexOf("</a>"))
    expect(html).toContain("possono essere stime dai km")
    expect(link).toContain("Orari veri")
    expect(link).not.toContain("stime")
  })

  test("con gli altri modi o senza preferenze nessun link", () => {
    for (const mode of ["auto", "bici", "piedi", null, undefined])
      expect(renderToStaticMarkup(<TransitSourcesNote mode={mode} />)).toBe("")
  })

  test("ogni vista che mostra i minuti dall'elenco ha il link", () => {
    for (const file of [
      "components/Jobs/CommuteLine.tsx",
      "components/Jobs/CompareView.tsx",
      "components/Jobs/JobsMap.tsx",
    ])
      expect(source(file).includes("<TransitSources ")).toBe(true)
  })
})

const transit: CommuteOut = {
  minutes: 43,
  km: null,
  mode: "mezzi",
  estimate: false,
  monthly_cost: 45,
  attribution: "© OpenStreetMap contributors · orari dei mezzi Transitous",
  attribution_url: "https://transitous.org/sources/",
}

describe("tragitto con i mezzi", () => {
  test("tempo senza km quando Transitous non li dà", () => {
    expect(commuteText(transit)).toBe("43 min con i mezzi · circa 45 €/mese")
  })

  test("confronto offerte: niente «0 km» quando i km mancano", () => {
    const row = ROWS.find((r) => r.key === "minutes")
    const column = (commute: CommuteOut) => ({ commute }) as OfferColumn
    expect(row?.value(column(transit))).toBe("43 min")
    expect(row?.value(column({ ...transit, km: 18, estimate: true }))).toBe(
      "43 min · 18 km (stima)",
    )
  })

  test("l'attribuzione di Transitous è un link visibile alle fonti", () => {
    const html = renderToStaticMarkup(<CommuteAttribution commute={transit} />)
    expect(html).toContain('href="https://transitous.org/sources/"')
    expect(html).toContain('rel="noopener noreferrer"')
    expect(html).toContain("OpenStreetMap")
  })

  test("senza link resta il testo di oggi (OSRM)", () => {
    const html = renderToStaticMarkup(
      <CommuteAttribution
        commute={{
          ...transit,
          attribution: "percorsi OSRM",
          attribution_url: null,
        }}
      />,
    )
    expect(html).not.toContain("<a")
    expect(html).toContain("percorsi OSRM")
  })
})
