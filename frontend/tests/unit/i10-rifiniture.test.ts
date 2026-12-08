// Rifiniture di I10: esito incerto, segnali leggibili, informativa di serie, errori visibili. Dati finti.
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"

import {
  recipeText,
  signalLines,
} from "../../src/components/Applications/eventLog"
import { nextStepLines } from "../../src/components/Applications/nextStep"
import { bucketOf } from "../../src/components/Applications/views"
import { DEFAULT_PRIVACY_NOTE } from "../../src/components/Settings/PrivacyNoteField"

const read = (path: string) =>
  readFileSync(new URL(path, import.meta.url), "utf-8")

const app = {
  status: "inviata",
  outcome: "incerto",
  interview_at: null,
  followup_draft: null,
  followup_sent_at: null,
  reason: null,
  self_reported: false,
  sent_at: "2026-11-03T08:00:00Z",
}

describe("esito incerto", () => {
  test("va in «Da fare» con il suo prossimo passo", () => {
    expect(bucketOf(app)).toBe("fare")
    expect(nextStepLines(app)).toEqual({
      when: "Oggi",
      what: "Controlla se è partita",
      urgent: true,
    })
  })
  test("confermata, o già chiusa: come prima", () => {
    expect(bucketOf({ ...app, outcome: "confermata" })).toBe("attesa")
    expect(bucketOf({ ...app, status: "rifiutata" })).toBe("chiuse")
  })
})

test("segnali su righe; un testo di forma diversa resta com'è", () => {
  expect(
    signalLines("pagina di conferma sì · email dell'azienda non ancora"),
  ).toEqual([
    { label: "Pagina di conferma", value: "sì" },
    { label: "Email dell'azienda", value: "non ancora" },
  ])
  expect(signalLines("testo libero")).toBe(null)
  expect(recipeText("greenhouse ditta-finta, versione 2")).toBe(
    "Modulo greenhouse, versione 2",
  )
  expect(recipeText("altro")).toBe("altro")
})

test("l'informativa mostrata è quella che il backend aggiunge", () => {
  const source = read("../../../backend/searchjob/applications/privacy_note.py")
  const block = /LINE = \(([\s\S]*?)\)\r?\n/.exec(source)?.[1] ?? ""
  const line = [...block.matchAll(/"(.*)"/g)].map((m) => m[1]).join("")
  expect(DEFAULT_PRIVACY_NOTE).toBe(line)
})

test("un collegamento non riuscito nella banca risposte si vede", () => {
  const source = read("../../src/components/Profile/AnswerBank.tsx")
  const link = source.slice(source.indexOf("const link = useMutation"))
  expect(link.slice(0, link.indexOf("const answers"))).toContain("onError")
})
