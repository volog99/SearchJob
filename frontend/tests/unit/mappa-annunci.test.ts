// Mappa degli annunci (spec connettori e carriera §2.7): colori per tempo di tragitto, annunci dello stesso comune
// in un solo punto, annunci senza posizione contati e mai rotti.
import { describe, expect, test } from "bun:test"

import type { JobWithMatch, MapPoint } from "../../src/client"
import { bandLabels, commuteBand, groupJobs } from "../../src/lib/jobMap"

const job = (id: string, title = `Annuncio ${id}`) =>
  ({ job: { id, profile_id: "p", data: { title } } }) as unknown as JobWithMatch
const point = (
  id: string,
  lat: number,
  lon: number,
  place: string,
  minutes: number | null = null,
): MapPoint => ({
  id,
  lat,
  lon,
  place,
  minutes,
})

describe("commuteBand", () => {
  test("fasce rispetto al limite delle preferenze", () => {
    expect(commuteBand(20, 30)).toBe("vicino")
    expect(commuteBand(30, 30)).toBe("vicino")
    expect(commuteBand(40, 30)).toBe("medio")
    expect(commuteBand(46, 30)).toBe("lontano")
    expect(commuteBand(null, 30)).toBe("ignoto")
  })
  test("senza limite nelle preferenze vale 30 minuti", () => {
    expect(commuteBand(31, null)).toBe("medio")
    expect(commuteBand(25, undefined)).toBe("vicino")
    expect(bandLabels(null).vicino).toBe("entro 30 min")
  })
  test("etichette in italiano con i numeri", () => {
    expect(bandLabels(40)).toEqual({
      vicino: "entro 40 min",
      medio: "40–60 min",
      lontano: "oltre 60 min",
      ignoto: "tempo non calcolato",
    })
  })
})

describe("groupJobs", () => {
  test("annunci dello stesso comune in un punto, nell'ordine dell'elenco", () => {
    const jobs = [job("a"), job("b"), job("c")]
    const points = [
      point("c", 45.69, 9.67, "Bergamo", 40),
      point("a", 45.54, 10.22, "Brescia", 25),
      point("b", 45.69, 9.67, "Bergamo", 40),
    ]
    const { places, missing } = groupJobs(jobs, points)
    expect(missing).toBe(0)
    expect(places.map((p) => [p.place, p.jobs.map((j) => j.job.id)])).toEqual([
      ["Brescia", ["a"]],
      ["Bergamo", ["b", "c"]],
    ])
    expect(places[1].minutes).toBe(40)
  })
  test("solo gli annunci visibili; quelli senza posizione si contano", () => {
    const { places, missing } = groupJobs(
      [job("a"), job("senza-luogo")],
      [
        point("a", 45.54, 10.22, "Brescia"),
        point("filtrato", 45.4, 9.1, "Milano"),
      ],
    )
    expect(places.map((p) => p.place)).toEqual(["Brescia"])
    expect(places[0].minutes).toBeNull()
    expect(missing).toBe(1)
  })
  test("elenco e punti vuoti non rompono nulla", () => {
    expect(groupJobs([], [])).toEqual({ places: [], missing: 0 })
    expect(groupJobs([job("a")], undefined)).toEqual({ places: [], missing: 1 })
  })
})
