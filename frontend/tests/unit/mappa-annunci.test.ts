// Mappa degli annunci (spec connettori e carriera §2.7): colori per tempo di tragitto, annunci dello stesso comune
// in un solo punto, annunci senza posizione contati e mai rotti.
import { describe, expect, test } from "bun:test"

import type { JobWithMatch, MapPoint } from "../../src/client"
import {
  bandLabels,
  clusterLabel,
  commuteBand,
  companyLabel,
  groupJobs,
  layoutCompanies,
  markerZ,
  placeLabel,
  placeVote,
  sameItems,
} from "../../src/lib/jobMap"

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

describe("aziende e annunci nello stesso punto", () => {
  test("le aziende stanno sotto gli annunci, l'annuncio scelto sopra tutti", () => {
    expect(markerZ("azienda")).toBeLessThan(markerZ("annuncio"))
    expect(markerZ("annuncio")).toBeLessThan(markerZ("scelto"))
  })
  test("un'azienda sul punto di un annuncio (o di un'altra azienda) si sposta di lato", () => {
    const { places } = groupJobs(
      [job("a")],
      [point("a", 45.69, 9.67, "Bergamo", 40)],
    )
    const companies = [
      { ...point("x", 45.69, 9.67, "Bergamo"), name: "Uno" },
      { ...point("y", 45.69, 9.67, "Bergamo"), name: "Due" },
      { ...point("z", 45.54, 10.22, "Brescia"), name: "Tre" },
    ]
    expect(
      layoutCompanies(companies, places).map((c) => [c.point.id, c.shift]),
    ).toEqual([
      ["x", 1],
      ["y", 2],
      ["z", 0],
    ])
    expect(layoutCompanies([], places)).toEqual([])
  })
})

describe("etichette lette dei punti", () => {
  test("annuncio scelto: lo dice l'etichetta", () => {
    const { places } = groupJobs(
      [job("a", "Saldatore"), job("b"), job("c")],
      [
        point("a", 45.54, 10.22, "Brescia", 25),
        point("b", 45.69, 9.67, "Bergamo", 40),
        point("c", 45.69, 9.67, "Bergamo", 40),
      ],
    )
    expect(placeLabel(places[0], null)).toBe(
      "Brescia: Saldatore, 25 min di tragitto",
    )
    expect(placeLabel(places[0], "a")).toBe(
      "Brescia: Saldatore, 25 min di tragitto, selezionato",
    )
    expect(placeLabel(places[1], "c")).toBe(
      "Bergamo: 2 annunci, 40 min di tragitto, uno selezionato",
    )
  })
  test("azienda senza nome o senza comune: niente parti vuote", () => {
    expect(
      companyLabel({ ...point("x", 45, 9, "Milano", 12), name: "Officina" }),
    ).toBe("Azienda Officina, Milano: 12 min di tragitto")
    expect(companyLabel({ ...point("x", 45, 9, ""), name: "Officina" })).toBe(
      "Azienda Officina: tempo non calcolato",
    )
    expect(companyLabel({ ...point("x", 45, 9, ""), name: null })).toBe(
      "Azienda: tempo non calcolato",
    )
  })
})

describe("gruppi di punti", () => {
  test("etichetta: singolare e plurale, senza parti a zero", () => {
    expect(clusterLabel(2, 0)).toBe("Gruppo: 2 annunci. Premi per aprirlo")
    expect(clusterLabel(1, 1)).toBe(
      "Gruppo: 1 annuncio e 1 azienda. Premi per aprirlo",
    )
    expect(clusterLabel(0, 3)).toBe("Gruppo: 3 aziende. Premi per aprirlo")
  })

  // la vista passa un array nuovo a ogni ridisegno: i punti non vanno rifatti sotto il clic
  test("stessi annunci in un array nuovo: uguali; cambiati, tolti o spostati: no", () => {
    const a = job("a")
    const b = job("b")
    expect(sameItems([a, b], [a, b])).toBe(true)
    expect(sameItems([], [])).toBe(true)
    expect(sameItems([a, b], [a, job("b")])).toBe(false)
    expect(sameItems([a, b], [a])).toBe(false)
    expect(sameItems([a, b], [b, a])).toBe(false)
  })
})

describe("voto nei cerchi (R4)", () => {
  const scored = (id: string, score: number | null) =>
    ({
      job: { id, profile_id: "p", data: { title: `Annuncio ${id}` } },
      match: score == null ? null : { job_id: id, score },
    }) as unknown as JobWithMatch
  const placeOf = (jobs: JobWithMatch[]) =>
    groupJobs(
      jobs,
      jobs.map((j) => point(j.job.id ?? "", 45.54, 10.22, "Brescia", 25)),
    ).places[0]

  test("il numero è il voto migliore del punto; senza valutazione resta vuoto", () => {
    expect(placeVote(placeOf([scored("a", 86), scored("b", 40)]))).toBe(9)
    expect(placeVote(placeOf([scored("a", null)]))).toBeNull()
    expect(placeVote(placeOf([scored("a", 64)]))).toBe(6)
  })

  test("l'etichetta letta dice il voto, e «migliore» se sono più annunci", () => {
    expect(placeLabel(placeOf([scored("a", 86)]), null)).toBe(
      "Brescia: Annuncio a, 25 min di tragitto, voto 9",
    )
    expect(placeLabel(placeOf([scored("a", 86), scored("b", 50)]), null)).toBe(
      "Brescia: 2 annunci, 25 min di tragitto, voto migliore 9",
    )
  })
})
