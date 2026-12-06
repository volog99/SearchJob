// R5: la bozza della «Nuova ricerca» (filtri a gruppi, chip, nome automatico, periodicità) e le frasi degli eventi.
// Ogni funzione si prova anche vuota: nessun campo è obbligatorio.
import { describe, expect, test } from "bun:test"
import {
  activeChips,
  autoName,
  draftFromFilters,
  EMPTY_DRAFT,
  filtersFromDraft,
  removeChip,
} from "../../src/components/Jobs/NewSearch/draft"
import { eventText } from "../../src/components/Jobs/NewSearch/SearchEvents"

const PROFILE = ["Magazziniere", "Carrellista"]

describe("bozza della nuova ricerca", () => {
  test("vuota: nessun filtro e nessun chip, il nome dice che si parte dal profilo", () => {
    expect(filtersFromDraft(EMPTY_DRAFT, [])).toEqual({})
    expect(activeChips(EMPTY_DRAFT, [], {})).toEqual([])
    expect(autoName(EMPTY_DRAFT, {})).toBe("Dal profilo")
  })

  test("le mansioni del profilo, lasciate come sono, non diventano un filtro", () => {
    const d = { ...EMPTY_DRAFT, ruoli: ["carrellista", "Magazziniere"] }
    expect(filtersFromDraft(d, PROFILE)).toEqual({}) // stesso insieme, maiuscole e ordine a parte
    const changed = { ...EMPTY_DRAFT, ruoli: ["Magazziniere", "Mulettista"] }
    expect(filtersFromDraft(changed, PROFILE)).toEqual({
      ruoli: "Magazziniere, Mulettista",
    })
  })

  test("va e torna dai filtri salvati, con elenchi, numeri e interruttore", () => {
    const filters = {
      ruoli: "Cuoco; Aiuto cuoco",
      escludi: "notte, picking",
      luogo: "Imola",
      raggio: 40,
      contratto: "indeterminato",
      minuti: 30,
      remoto: true,
      ral: 20000,
      punteggio: 65,
      fonte: "adzuna",
      giorni: 7,
    }
    const d = draftFromFilters(filters)
    expect(d.ruoli).toEqual(["Cuoco", "Aiuto cuoco"])
    expect(d.escludi).toEqual(["notte", "picking"])
    expect(filtersFromDraft(d, [])).toEqual({
      ...filters,
      ruoli: "Cuoco, Aiuto cuoco",
      escludi: "notte, picking",
    })
  })

  test("un filtro vuoto, zero o spento non entra", () => {
    const d = draftFromFilters({ q: "", luogo: " ", minuti: 0, remoto: false })
    expect(filtersFromDraft(d, [])).toEqual({})
  })

  test("i chip dicono ogni filtro e si tolgono uno alla volta", () => {
    const d = draftFromFilters({
      ruoli: "Cuoco",
      escludi: "notte",
      raggio: 30,
      contratto: "indeterminato",
      giorni: 3,
    })
    const chips = activeChips(d, [], { zone: "Bologna" })
    expect(chips.map((c) => c.label)).toEqual([
      "Cuoco",
      "senza «notte»",
      "entro 30 km da Bologna",
      "Indeterminato",
      "ultimi 3 giorni",
    ])
    const [cuoco, senza] = chips
    expect(removeChip(d, senza.key, senza.value).escludi).toEqual([])
    expect(removeChip(d, cuoco.key, cuoco.value).ruoli).toEqual([])
    expect(removeChip(d, "giorni", "").giorni).toBeUndefined()
  })

  test("il nome automatico segue mansioni, luogo e distanza", () => {
    const d = draftFromFilters({ ruoli: "Magazziniere, Carrellista, Cuoco" })
    expect(autoName(d, { zone: "Bologna", radius: 30 })).toBe(
      "Magazziniere e Carrellista, Bologna e 30 km",
    )
    const near = draftFromFilters({ luogo: "Imola", raggio: 40 })
    expect(autoName(near, {})).toBe("Dal profilo, Imola e 40 km")
    expect(autoName(EMPTY_DRAFT, { zone: "Bologna" })).toBe(
      "Dal profilo, Bologna",
    )
  })
})

describe("frasi degli eventi della ricerca", () => {
  test("risposta con il numero, errore, nuovo tentativo, fermata", () => {
    expect(
      eventText({ source: "Jooble", state: "risposta", count: 12 }).text,
    ).toBe("Jooble: 12 annunci")
    expect(
      eventText({ source: "Jooble", state: "risposta", count: 1 }).text,
    ).toBe("Jooble: 1 annuncio")
    expect(
      eventText({ source: "Jooble", state: "risposta", count: 0 }).text,
    ).toBe("Jooble: nessun annuncio")
    const err = eventText({
      source: "Adzuna",
      state: "errore",
      message: "Adzuna non risponde",
    })
    expect(err.tone).toBe("warn")
    expect(err.text).toBe("Adzuna: non ha risposto (Adzuna non risponde)")
    expect(eventText({ source: "Adzuna", state: "nuovo_tentativo" }).text).toBe(
      "Adzuna: riprovo",
    )
    expect(
      eventText({ source: "Ricerca", state: "fermata", count: 5 }).text,
    ).toBe("Ricerca fermata: tenuti i 5 annunci raccolti")
  })

  test("uno stato sconosciuto non rompe: si legge il nome della fonte", () => {
    expect(eventText({ source: "Boh", state: "xyz" }).text).toBe("Boh")
  })
})
