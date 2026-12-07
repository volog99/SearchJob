// R8b: le linguette della pagina Candidature. Ogni candidatura sta in una sola delle ultime tre. Dati finti.
import { describe, expect, test } from "bun:test"

import {
  bucketOf,
  countBy,
  FILTERS,
  inFilter,
} from "../../src/components/Applications/views"

const base = {
  status: "inviata",
  interview_at: null,
  followup_draft: null,
  followup_sent_at: null,
}
const NOW = new Date(2026, 11, 6, 10, 0, 0) // ora locale: 6 dicembre

describe("linguette delle Candidature", () => {
  test("bozze, blocchi, risposte e offerte sono da fare", () => {
    for (const status of [
      "anteprima",
      "pronta",
      "serve_intervento",
      "preparazione",
      "in_compilazione",
      "risposta",
      "offerta",
    ])
      expect(bucketOf({ ...base, status }, NOW)).toBe("fare")
  })
  test("inviata: in attesa, ma con il sollecito pronto è da fare", () => {
    expect(bucketOf(base, NOW)).toBe("attesa")
    expect(bucketOf({ ...base, followup_draft: "Buongiorno" }, NOW)).toBe(
      "fare",
    )
    expect(
      bucketOf(
        {
          ...base,
          followup_draft: "Buongiorno",
          followup_sent_at: "2026-12-05T09:00:00Z",
        },
        NOW,
      ),
    ).toBe("attesa")
  })
  test("colloquio: entro domani è da fare, più in là si aspetta, senza data è da fare", () => {
    const at = (d: Date) => ({
      ...base,
      status: "colloquio",
      interview_at: d.toISOString(),
    })
    expect(bucketOf(at(new Date(2026, 11, 7, 16, 30)), NOW)).toBe("fare")
    expect(bucketOf(at(new Date(2026, 11, 8, 9, 0)), NOW)).toBe("attesa")
    expect(bucketOf({ ...base, status: "colloquio" }, NOW)).toBe("fare")
  })
  test("rifiutata e ritirata sono chiuse", () => {
    expect(bucketOf({ ...base, status: "rifiutata" }, NOW)).toBe("chiuse")
    expect(bucketOf({ ...base, status: "ritirata" }, NOW)).toBe("chiuse")
  })
  test("i conteggi sommano alle «Tutte»; lista vuota non rompe nulla", () => {
    const apps = [
      { ...base, status: "anteprima" },
      base,
      { ...base, status: "rifiutata" },
    ]
    const n = countBy(apps, NOW)
    expect(n.fare + n.attesa + n.chiuse).toBe(n.tutte)
    expect(n).toEqual({ tutte: 3, fare: 1, attesa: 1, chiuse: 1, da_solo: 0 })
    expect(countBy([], NOW)).toEqual({
      tutte: 0,
      fare: 0,
      attesa: 0,
      chiuse: 0,
      da_solo: 0,
    })
    expect(FILTERS.map(([, label]) => label)).toEqual([
      "Tutte",
      "Da fare entro domani",
      "In attesa di risposta",
      "Chiuse",
      "Inviate da solo",
    ])
    const auto = { ...base, sent_by: "da_solo" }
    expect(inFilter(auto, "da_solo", NOW)).toBe(true)
    expect(inFilter(base, "da_solo", NOW)).toBe(false)
    expect(countBy([auto, base], NOW).da_solo).toBe(1)
    expect(inFilter(apps[0], "tutte", NOW)).toBe(true)
    expect(inFilter(apps[0], "chiuse", NOW)).toBe(false)
  })
})

import { summaryLine } from "../../src/components/Applications/views"

describe("sottotitolo", () => {
  const fmt = (iso: string) => `[${iso.slice(0, 10)}]`
  test("senza candidature dice solo «0 inviate»", () => {
    expect(summaryLine([], fmt, NOW)).toBe("0 inviate")
  })
  test("risposte con colloquio e offerta, bozze da controllare", () => {
    const apps = [
      { ...base, sent_at: "2026-12-01T10:00:00Z" },
      {
        ...base,
        status: "colloquio",
        sent_at: "2026-12-02T10:00:00Z",
        interview_at: "2026-12-07T15:30:00Z",
      },
      { ...base, status: "offerta", sent_at: "2026-12-02T10:00:00Z" },
      { ...base, status: "anteprima", sent_at: null },
    ]
    expect(summaryLine(apps, fmt, NOW)).toBe(
      "3 inviate · 2 risposte: un colloquio [2026-12-07] e un'offerta da valutare · 1 bozza da controllare",
    )
  })
  test("un colloquio già passato non si annuncia", () => {
    const apps = [
      {
        ...base,
        status: "colloquio",
        sent_at: "2026-11-01T10:00:00Z",
        interview_at: "2026-11-20T10:00:00Z",
      },
    ]
    expect(summaryLine(apps, fmt, NOW)).toBe("1 inviata · 1 risposta")
  })
})
