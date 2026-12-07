// R10(a) Aziende: funzioni pure della panoramica (filtro, linguette, ricerca del link, richiamo delle agenzie).
import { describe, expect, test } from "bun:test"

import type { CompanyRow } from "../../src/client"
import {
  atsName,
  findRow,
  lastContactText,
  matchesQuery,
  matchesTab,
  recallText,
  sortRows,
  spontaneousTarget,
} from "../../src/components/Companies/overview"

const row = (o: Partial<CompanyRow> = {}) =>
  ({
    key: "rossi logistica",
    aliases: ["Rossi Logistica S.r.l.", "ROSSI LOGISTICA"],
    name: "Rossi Logistica",
    company_id: null,
    jobs: [],
    applications: [],
    contacts: [],
    forms: [],
    last_contact: null,
    excluded: false,
    notes: null,
    agency: null,
    ...o,
  }) as CompanyRow

describe("linguette e filtro", () => {
  const job = { id: "j", title: "x", source: "s", score: 1, posted_at: null }
  const app = {
    id: "a",
    title: "x",
    status: "inviata",
    sent_at: null,
    channel: "email",
  }
  const agency = { id: "g", company_id: "c" } as CompanyRow["agency"]
  test("ogni linguetta tiene le righe giuste", () => {
    const rows = [
      row({ jobs: [job] }),
      row({ applications: [app] }),
      row({ agency }),
    ]
    expect(rows.filter((r) => matchesTab(r, "tutte")).length).toBe(3)
    expect(rows.filter((r) => matchesTab(r, "annunci")).length).toBe(1)
    expect(rows.filter((r) => matchesTab(r, "cand")).length).toBe(1)
    expect(rows.filter((r) => matchesTab(r, "agenzie")).length).toBe(1)
  })
  test("il filtro cerca nel nome, nel comune e nel settore senza badare alle maiuscole", () => {
    const r = row({ municipality: "Casalecchio di Reno", sector: "logistica" })
    expect(matchesQuery(r, "ROSSI")).toBe(true)
    expect(matchesQuery(r, "casalecchio")).toBe(true)
    expect(matchesQuery(r, "logist")).toBe(true)
    expect(matchesQuery(r, "bianchi")).toBe(false)
    expect(matchesQuery(r, "  ")).toBe(true)
  })
})

describe("findRow: il link porta all'azienda giusta", () => {
  const rows = [
    row({ company_id: "id-1" }),
    row({ key: "altra", name: "Altra Ditta", aliases: ["Altra Ditta"] }),
  ]
  test("per id, per nome normalizzato o per come è scritta nell'annuncio", () => {
    expect(findRow(rows, "id-1")?.name).toBe("Rossi Logistica")
    expect(findRow(rows, "rossi logistica")?.name).toBe("Rossi Logistica")
    expect(findRow(rows, "rossi logistica s.r.l.")?.name).toBe(
      "Rossi Logistica",
    )
    expect(findRow(rows, "  altra ditta ")?.name).toBe("Altra Ditta")
  })
  test("un nome che non c'è non porta a un'azienda a caso", () => {
    expect(findRow(rows, "Sconosciuta")).toBeUndefined()
    expect(findRow(rows, undefined)).toBeUndefined()
    expect(findRow([], "x")).toBeUndefined()
  })
})

describe("ordine, ultimo contatto, sistemi di candidatura", () => {
  test("ordine per ultimo contatto: i più recenti prima, «mai» in fondo", () => {
    const rows = [
      row({ name: "A", last_contact: null }),
      row({ name: "B", last_contact: "2026-12-01T10:00:00Z" }),
      row({ name: "C", last_contact: "2026-12-05T10:00:00Z" }),
    ]
    expect(sortRows(rows, "ultimo").map((r) => r.name)).toEqual(["C", "B", "A"])
    expect(sortRows(rows, "nome").map((r) => r.name)).toEqual(["A", "B", "C"])
  })
  test("ultimo contatto vuoto dice «mai»", () => {
    expect(lastContactText(row())).toBe("mai")
    expect(
      lastContactText(row({ last_contact: "2026-12-05T10:00:00Z" })),
    ).not.toBe("mai")
  })
  test("nomi dei sistemi, con un nome sconosciuto lasciato com'è", () => {
    expect(atsName("greenhouse")).toBe("Greenhouse")
    expect(atsName("smartrecruiters")).toBe("SmartRecruiters")
    expect(atsName("nuovo-sistema")).toBe("nuovo-sistema")
  })
})

describe("richiamo dell'agenzia", () => {
  const base = {
    id: "g",
    company_id: "c",
    enrolled_on: null,
    enrolled_how: null,
    referent_contact_id: null,
    last_call_on: null,
    recall_every_days: 14,
    next_recall_on: null,
    overdue: false,
    missions: null,
    notes: null,
  }
  test("senza date non si inventa un richiamo", () => {
    expect(recallText(base)).toBe(
      "ogni 14 giorni · manca la data dell'iscrizione o della prima chiamata",
    )
  })
  test("in ritardo lo dice, in regola dà il giorno", () => {
    expect(
      recallText({ ...base, next_recall_on: "2026-12-09", overdue: true }),
    ).toContain("in ritardo")
    const ok = recallText({ ...base, next_recall_on: "2026-12-20" })
    expect(ok).toContain("ogni 14 giorni")
    expect(ok).not.toContain("ritardo")
  })
})

describe("candidatura spontanea dalla scheda", () => {
  const found = (o: object = {}) => [
    {
      company: { id: "c1" },
      excluded: null,
      contacts: [{ kind: "email" }],
      ...o,
    },
  ]
  const mine = row({ company_id: "c1" })
  test("con id, email e non esclusa", () => {
    expect(spontaneousTarget(mine, found())).toBe("c1")
  })
  test("niente pulsante senza id, senza email, esclusa o già contattata", () => {
    expect(spontaneousTarget(row(), found())).toBeNull()
    expect(spontaneousTarget(mine, undefined)).toBeNull()
    expect(spontaneousTarget(mine, [])).toBeNull()
    expect(
      spontaneousTarget(mine, found({ contacts: [{ kind: "phone" }] })),
    ).toBeNull()
    expect(
      spontaneousTarget(row({ company_id: "c1", excluded: true }), found()),
    ).toBeNull()
    expect(
      spontaneousTarget(mine, found({ excluded: "contattata di recente" })),
    ).toBeNull()
  })
})
