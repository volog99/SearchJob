// Filtri degli Annunci: stessi casi del backend (fixture condivisa), così i due lati non divergono.
import { describe, expect, test } from "bun:test"

import {
  activeFilters,
  matchesFilters,
  readFilters,
  sameFilters,
} from "../../src/lib/jobFilters"
import fixture from "./fixtures/job-filters.json"

const now = new Date(fixture.now).getTime()
const jobs = fixture.jobs as Record<
  string,
  Parameters<typeof matchesFilters>[0]
>

describe("filtri degli annunci", () => {
  for (const c of fixture.cases) {
    test(JSON.stringify(c.filters), () => {
      const found = Object.keys(jobs).filter((k) =>
        matchesFilters(jobs[k], c.filters as never, now),
      )
      expect(found.sort()).toEqual([...c.match].sort())
    })
  }

  test("l'URL con valori strani dà filtri puliti", () => {
    expect(
      readFilters({ q: "  ", minuti: "abc", remoto: "true", ral: "30000" }),
    ).toEqual({ remoto: true, ral: 30000 })
    expect(activeFilters({ q: "", remoto: false, ral: 0 })).toEqual({})
  })

  test("stessi filtri in ordine diverso sono la stessa ricerca", () => {
    expect(sameFilters({ q: "a", luogo: "b" }, { luogo: "b", q: "a" })).toBe(
      true,
    )
    expect(sameFilters({ q: "a" }, { q: "a", remoto: true })).toBe(false)
  })
})
