// R8b: pagina dell'offerta. Le voci per chiedere di più hanno una fonte, «rispetto al mercato» non inventa, l'email si
// apre nel programma di posta e non parte da SearchJob. Dati finti.
import { describe, expect, test } from "bun:test"

import {
  askMore,
  mailtoLink,
  marketPosition,
  marketSentence,
  referenceSentence,
  replyText,
} from "../../src/components/Offers/offerReply"

const col = {
  ccnl: "CCNL Logistica",
  ccnl_status: null,
  commute: null,
  details: { benefit: [{ nome: "Buoni pasto" }] },
}
const market = {
  count: 12,
  days: 60,
  radius_km: 30,
  enough: true,
  low: 1300,
  high: 1700,
  median: 1500,
  offer_net: 1400,
  position: "sotto",
  note: "",
}

describe("Se vuoi chiedere di più", () => {
  test("ogni voce ha la sua fonte", () => {
    const items = askMore(
      {
        ...col,
        ccnl_status: "sotto",
        commute: { monthly_cost: 80 } as never,
        details: { benefit: [], prova_giorni: 90 },
      },
      market as never,
    )
    expect(items.length).toBe(5)
    for (const p of items) expect(p.source.length).toBeGreaterThan(3)
  })
  test("niente da dire se i dati non mostrano punti deboli", () => {
    expect(
      askMore(col as never, { ...market, position: "sopra" } as never),
    ).toEqual([])
    expect(
      askMore(
        { ccnl: "", ccnl_status: null, commute: null, details: {} } as never,
        null,
      ).length,
    ).toBe(1) // senza benefit
  })
  test("con pochi annunci non si cita il mercato", () => {
    const out = askMore(
      col as never,
      { ...market, enough: false, position: null } as never,
    )
    expect(out.some((p) => p.source.includes("annunci"))).toBe(false)
  })
})

describe("rispetto al mercato", () => {
  test("pochi annunci: lo dice e non dà cifre", () => {
    const m = {
      ...market,
      enough: false,
      count: 3,
      median: null,
      low: null,
      high: null,
      position: null,
    }
    expect(marketSentence(m as never, "Coop")).toContain("non bastano")
    expect(marketPosition(m as never)).toBeNull()
    expect(marketSentence({ ...m, count: 0 } as never, null)).toContain(
      "Non ho ancora annunci",
    )
  })
  test("con abbastanza annunci dice dove cade e che non è ufficiale", () => {
    expect(marketPosition(market as never)).toBe(25)
    const s = marketSentence(market as never, "Coop")
    expect(s).toContain("Coop offre circa 1400 €")
    expect(s).toContain("Non è una statistica ufficiale")
  })
  test("senza la RAL dell'offerta non si dice dove cade", () => {
    expect(marketPosition({ ...market, offer_net: null } as never)).toBeNull()
    expect(
      marketSentence({ ...market, offer_net: null } as never, "Coop"),
    ).toContain("Scrivi la RAL")
  })
})

describe("media ufficiale Eurostat", () => {
  const ref = {
    group: "OC2",
    label: "professioni intellettuali e scientifiche",
    gross_month: 3172,
    year: 2022,
    updated: "2026-02-09",
    source_url: "https://example.org",
    net_month: 2210,
  }

  test("cita anno, gruppo, fonte e dice che il netto è una nostra stima", () => {
    const text = referenceSentence(ref)
    expect(text).toContain(
      "Media ufficiale 2022 in Italia, professioni intellettuali e scientifiche",
    )
    expect(text).toMatch(/3\.?172 € lordi al mese \(Eurostat\)/)
    expect(text).toMatch(/Netto stimato da SearchJob: 2\.?210 €/)
    expect(text).toContain("lordo del mese × 12")
    expect(text).toContain("Eurostat non ne risponde")
    expect(text).toContain("non rivalutato")
  })

  test("senza netto non inventa la cifra", () => {
    expect(referenceSentence({ ...ref, net_month: null })).not.toContain(
      "Netto stimato",
    )
  })
})

describe("risposta", () => {
  test("il testo non inventa nulla e «Vorrei trattare» elenca i punti", () => {
    const t = replyText("tra", "Coop", "Mulettista", [
      { text: "Nessun benefit scritto", source: "x" },
    ])
    expect(t).toContain("offerta di Coop per il posto di Mulettista")
    expect(t).toContain("- Nessun benefit scritto")
    expect(replyText("acc", null, null, [])).toContain(
      "vi ringrazio per l'offerta.",
    )
  })
  test("l'email è un link mailto: nessun invio", () => {
    const link = mailtoLink(
      "hr@coop.example",
      "Re: offerta",
      "Buongiorno,\n\nsì",
    )
    expect(
      link.startsWith("mailto:hr%40coop.example?subject=Re%3A%20offerta&body="),
    ).toBe(true)
    expect(link).toContain("%0A")
  })
})

describe("Nomi dei file", () => {
  test("nessuna coppia di file nelle cartelle dell'offerta e del colloquio differisce solo per le maiuscole", async () => {
    const { readdirSync } = await import("node:fs")
    for (const dir of [
      "src/components/Offers",
      "src/components/Applications",
    ]) {
      const names = readdirSync(dir).map((n) => n.toLowerCase())
      expect(names.length).toBe(new Set(names).size)
    }
  })
})
