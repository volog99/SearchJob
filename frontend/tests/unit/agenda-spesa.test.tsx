// Agenda del Pannello e spesa AI nella barra di stato (R9, F54): testi, stati vuoti e frasi per chi legge.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import type { AgendaOut, SpendOut } from "../../src/client"
import {
  dayLabel,
  euro,
  spendHint,
  spendLabel,
  timeLabel,
} from "../../src/lib/agenda"
import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let Agenda: typeof import("../../src/components/Dashboard/Agenda").default
let AiSpendView: typeof import("../../src/components/Common/AiSpend").AiSpendView

beforeAll(async () => {
  registerDom()
  Agenda = (await import("../../src/components/Dashboard/Agenda")).default
  AiSpendView = (await import("../../src/components/Common/AiSpend"))
    .AiSpendView
})
afterAll(unregisterDom)

const NOW = new Date("2026-12-03T10:00:00Z")
const spend = (o: Partial<SpendOut> = {}): SpendOut => ({
  month: "2026-12",
  month_name: "dicembre",
  spent_eur: 0.38,
  capped_eur: 0.38,
  uncapped_eur: 0,
  cap_eur: 5,
  percent_of_cap: 7.6,
  pace_percent: 10,
  under_pace: true,
  per_provider: [],
  ...o,
})

describe("testi", () => {
  test("giorni in parole, sempre ora di Roma", () => {
    expect(dayLabel("2026-12-03T15:30:00Z", NOW)).toBe("oggi")
    expect(dayLabel("2026-12-04T09:00:00Z", NOW)).toBe("domani")
    expect(dayLabel("2026-12-06T09:00:00Z", NOW)).toBe("tra 3 giorni")
    expect(dayLabel("2026-12-20T09:00:00Z", NOW)).toContain("20 dicembre")
    // alle 23:30 UTC in Italia è già il giorno dopo
    expect(dayLabel("2026-12-03T23:30:00Z", NOW)).toBe("domani")
  })
  test("ora e scadenza", () => {
    expect(timeLabel({ when: "2026-12-03T15:30:00Z", all_day: false })).toBe(
      "16:30",
    )
    expect(timeLabel({ when: "2026-12-04T23:00:00Z", all_day: true })).toBe(
      "scade",
    )
  })
  test("euro con la virgola", () => {
    expect(euro(0.38)).toBe("0,38 €")
    expect(euro(5)).toBe("5 €")
  })
  test("spesa con e senza tetto", () => {
    expect(spendLabel(spend())).toBe("Spesa AI di dicembre 0,38 € di 5 €")
    expect(spendLabel(spend({ spent_eur: 3.38, uncapped_eur: 3 }))).toBe(
      "Spesa AI di dicembre 0,38 € di 5 € (e 3 € senza tetto)",
    )
    expect(spendLabel(spend({ cap_eur: null }))).toBe(
      "Spesa AI di dicembre 0,38 €",
    )
    expect(spendHint(spend())).toContain("La paghi tu al fornitore")
    expect(spendHint(spend())).toContain("sotto il ritmo")
    expect(spendHint(spend({ under_pace: false }))).toContain("più in fretta")
    expect(spendHint(spend({ cap_eur: null, under_pace: null }))).toContain(
      "Nessun tetto",
    )
  })
})

describe("Agenda", () => {
  test("vuota: dice che cosa comparirà qui", async () => {
    const m = await mountInRouter(
      <Agenda agenda={{ next: null, later: [] } as AgendaOut} now={NOW} />,
    )
    expect(
      m.container.querySelector("[data-testid=agenda-vuota]")?.textContent,
    ).toContain("Nessun impegno")
    m.unmount()
  })
  test("prossimo impegno e poi in agenda", async () => {
    const agenda: AgendaOut = {
      next: {
        kind: "colloquio",
        when: "2026-12-03T15:30:00Z",
        all_day: false,
        title: "Magazziniere – Ditta Finta",
        link: "/candidature?app=1",
        place: "Via Prova 1",
      },
      later: [
        {
          kind: "scadenza",
          when: "2026-12-05T23:00:00Z",
          all_day: true,
          title: "Autista – Altra Ditta",
          link: "/annunci?annuncio=2",
        },
      ],
    }
    const m = await mountInRouter(<Agenda agenda={agenda} now={NOW} />)
    const text = m.container.textContent ?? ""
    expect(text).toContain("Prossimo impegno")
    expect(text).toContain("16:30")
    expect(text).toContain("Via Prova 1")
    expect(text).toContain("Poi, in agenda")
    expect(text).toContain("Scade: Autista")
    m.unmount()
  })
  test("scheda del colloquio già pronta: lo dice e l'azione cambia (R10a)", async () => {
    const colloquio = (prep: boolean, id: string) => ({
      kind: "colloquio" as const,
      when: "2026-12-03T15:30:00Z",
      all_day: false,
      title: `Colloquio ${id}`,
      link: `/candidature?app=${id}`,
      application_id: id,
      prep_ready: prep,
    })
    const m = await mountInRouter(
      <Agenda
        agenda={{ next: colloquio(true, "1"), later: [colloquio(true, "2")] }}
        now={NOW}
      />,
    )
    const text = m.container.textContent ?? ""
    expect(text).toContain("Rileggi la scheda del colloquio")
    expect(text).toContain("scheda pronta")
    expect(text).not.toContain("Prepara il colloquio")
    m.unmount()
    const without = await mountInRouter(
      <Agenda
        agenda={{ next: colloquio(false, "3"), later: [colloquio(false, "4")] }}
        now={NOW}
      />,
    )
    expect(without.container.textContent).toContain("Prepara il colloquio")
    expect(without.container.textContent).not.toContain("scheda pronta")
    without.unmount()
  })
  test("senza dati dal server non mostra niente", async () => {
    const m = await mountInRouter(<Agenda />)
    expect(m.container.querySelector("[data-testid=agenda]")).toBeNull()
    m.unmount()
  })
})

describe("Spesa AI nella barra", () => {
  test("mostra spesa e tetto, con la frase per chi legge con la voce", async () => {
    const m = await mountInRouter(<AiSpendView spend={spend()} />)
    const link = m.container.querySelector("[data-testid=spesa-ai]")
    expect(link?.textContent).toContain("Spesa AI di dicembre 0,38 € di 5 €")
    expect(link?.textContent).toContain("La paghi tu al fornitore")
    m.unmount()
  })
  test("niente spesa e niente tetto: la barra non cambia", async () => {
    const m = await mountInRouter(
      <AiSpendView
        spend={spend({ spent_eur: 0, cap_eur: null, under_pace: null })}
      />,
    )
    expect(m.container.querySelector("[data-testid=spesa-ai]")).toBeNull()
    m.unmount()
    const none = await mountInRouter(<AiSpendView />)
    expect(none.container.querySelector("[data-testid=spesa-ai]")).toBeNull()
    none.unmount()
  })
})

describe("Spesa AI nella fascia del Pannello", () => {
  test("riquadro con barra, ritmo del mese e collegamento al budget", async () => {
    const { SpendTile } = await import("../../src/components/Common/AiSpend")
    const m = await mountInRouter(<SpendTile spend={spend()} />)
    const box = m.container.querySelector("[data-testid=spesa-ai-riquadro]")
    expect(box?.textContent).toContain("Spesa AI di dicembre")
    expect(box?.textContent).toContain("0,38 €")
    expect(box?.textContent).toContain("di 5 €")
    expect(box?.textContent).toContain("sotto il ritmo del mese")
    expect(
      box?.querySelector("[role=img]")?.getAttribute("aria-label"),
    ).toContain("ritmo del mese")
    m.unmount()
    const over = await mountInRouter(
      <SpendTile spend={spend({ under_pace: false })} />,
    )
    expect(over.container.textContent).toContain("sopra il ritmo del mese")
    over.unmount()
  })
  test("senza tetto niente barra, senza dati niente riquadro", async () => {
    const { SpendTile } = await import("../../src/components/Common/AiSpend")
    const m = await mountInRouter(
      <SpendTile
        spend={spend({ cap_eur: null, under_pace: null, percent_of_cap: null })}
      />,
    )
    expect(m.container.querySelector("[role=img]")).toBeNull()
    m.unmount()
    const none = await mountInRouter(<SpendTile />)
    expect(
      none.container.querySelector("[data-testid=spesa-ai-riquadro]"),
    ).toBeNull()
    none.unmount()
  })
})
