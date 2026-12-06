// Tabella Fonti (R9c): ciò che la riga dice viene dai dati veri della fonte, mai inventato.
import { describe, expect, test } from "bun:test"

import type { SourceOut } from "../../src/client"
import {
  descriptionOf,
  groupSources,
  rowState,
  tableSummary,
  whenText,
} from "../../src/components/Sources/sourceRows"

const src = (over: Partial<SourceOut>) =>
  ({
    id: "s1",
    profile_id: "p",
    kind: "adzuna",
    name: "Adzuna",
    config: {},
    status: "attiva",
    last_error: null,
    last_run_at: null,
    created_at: "2026-12-01T10:00:00",
    key_missing: null,
    ...over,
  }) as SourceOut

describe("stato della riga", () => {
  test("spenta, in coda, fatta ed errore", () => {
    expect(rowState(src({ status: "disattiva" })).label).toBe("Spenta")
    expect(rowState(src({})).label).toBe("In coda")
    expect(rowState(src({ last_run_at: "2026-12-06T10:30:00" })).label).toBe(
      "Fatto",
    )
    expect(rowState(src({ status: "errore" })).label).toBe("Errore")
  })
  test("senza la chiave API una fonte accesa non risulta «Fatto»", () => {
    expect(
      rowState(
        src({
          key_missing: "inserisci la chiave API",
          last_run_at: "2026-12-06T10:30:00",
        }),
      ).label,
    ).toBe("Serve la chiave")
  })
  test("avvisi email accesi senza posta: «Da configurare», non «In coda»", () => {
    const email = src({ kind: "email_alert", name: "Avvisi email" })
    expect(rowState(email, { mail: false }).label).toBe("Da configurare")
    expect(rowState(email, { mail: true }).label).toBe("In coda")
    expect(rowState(email).label).toBe("In coda")
  })
  test("gli annunci a mano non sono mai «in coda»", () => {
    expect(rowState(src({ kind: "manual" })).label).toBe("Attiva")
  })
})

describe("quando legge", () => {
  test("dice solo ciò che il backend fa davvero", () => {
    expect(whenText(src({ kind: "manual" }))).toBe("Quando li aggiungi tu")
    expect(whenText(src({ kind: "email_alert" }))).toContain("posta")
    expect(whenText(src({}))).toBe("Con la ricerca automatica")
  })
})

describe("riepilogo", () => {
  test("conta attive, totale e fonti nella ricerca automatica", () => {
    const all = [
      src({ id: "a" }),
      src({ id: "b", status: "disattiva" }),
      src({ id: "c", kind: "manual" }),
    ]
    expect(tableSummary(all)).toBe("2 attive su 3 · 1 nella ricerca automatica")
  })
  test("elenco vuoto non rompe nulla", () => {
    expect(tableSummary([])).toBe("0 attive su 0 · 0 nella ricerca automatica")
  })
})

describe("gruppi", () => {
  test("le fonti da remoto vanno nel loro gruppo, le proposte restano fuori", () => {
    const g = groupSources([
      src({ id: "a", kind: "remotive", name: "Remotive" }),
      src({ id: "b", kind: "remoteok", status: "disattiva" }),
      src({ id: "c", kind: "inpa" }),
      src({ id: "d", kind: "recipe_page", status: "proposta" }),
    ])
    expect(g.remote.map((s) => s.id)).toEqual(["a", "b"])
    expect(g.main.map((s) => s.id)).toEqual(["c"])
  })
})

describe("descrizione sotto il nome", () => {
  test("il nome non compare due volte", () => {
    expect(
      descriptionOf(src({ name: "Adzuna (serve una chiave gratuita)" })),
    ).toBe("")
    expect(
      descriptionOf(
        src({ kind: "hn_hiring", name: "Hacker News, «Who is hiring?»" }),
      ),
    ).toBe("")
    expect(descriptionOf(src({ kind: "adzuna", name: "" }))).toBe("")
  })
  test("resta solo ciò che il nome non dice", () => {
    expect(descriptionOf(src({ kind: "eures", name: "EURES" }))).toBe(
      "centri per l'impiego italiani e UE",
    )
    expect(descriptionOf(src({ kind: "jsonld", name: "Azienda" }))).toBe(
      "Annunci letti direttamente",
    )
  })
})
