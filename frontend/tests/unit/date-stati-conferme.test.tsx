// F10, F12, A1, A3, F14: date a Roma, stati veri, conferme accessibili, barra di stato sobria, uscita pulita.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { renderToStaticMarkup } from "react-dom/server"

import { TasksService } from "../../src/client"
import { StatusBarView } from "../../src/components/Common/StatusBar"
import { cancelWaits } from "../../src/lib/cancel"
import { romeDay, romeInputToIso, romeInputValue } from "../../src/lib/dates"
import { waitTask } from "../../src/lib/waitTask"
import { registerDom, unregisterDom } from "./dom"

const SRC = join(import.meta.dir, "../../src")
const has = (p: string, s: string | RegExp) => {
  const t = readFileSync(join(SRC, p), "utf8")
  return typeof s === "string" ? t.includes(s) : s.test(t)
}

describe("date nell'ora di Roma (F10)", () => {
  test("orario del colloquio nel campo: ora di Roma, anche senza fuso dal server", () => {
    expect(romeInputValue("2026-11-14T09:30:00")).toBe("2026-11-14T10:30")
    expect(romeInputValue("2026-07-01T08:00:00Z")).toBe("2026-07-01T10:00")
    expect(romeInputValue(null)).toBe("")
    expect(romeInputValue("")).toBe("")
  })

  test("dal campo al server: l'ora scritta è quella di Roma", () => {
    expect(romeInputToIso("2026-11-14T10:30")).toBe("2026-11-14T09:30:00.000Z")
    expect(romeInputToIso("2026-07-01T10:00")).toBe("2026-07-01T08:00:00.000Z")
    expect(romeInputToIso("")).toBeNull()
  })

  test("giorno di Roma vicino a mezzanotte", () => {
    expect(romeDay(new Date("2026-11-10T23:30:00Z"))).toBe("2026-11-11")
    expect(romeDay(new Date("2026-11-10T12:00:00Z"))).toBe("2026-11-10")
  })

  test("nessuna data formattata con il fuso del browser", () => {
    for (const f of [
      "components/Applications/ApplicationDetail.tsx",
      "components/Applications/Board.tsx",
      "components/Contacts/ContactsTable.tsx",
      "routes/_layout/obblighi.tsx",
      // le sezioni della pagina Obblighi (divisa in S5)
      "components/Obligations/ActivityJournal.tsx",
      "components/Obligations/NextDue.tsx",
      "components/Obligations/ObligationsCalendar.tsx",
      "components/Obligations/SummonsForm.tsx",
      "components/Obligations/SupportsCard.tsx",
    ]) {
      expect([
        f,
        has(
          f,
          /toLocaleDateString|getTimezoneOffset|toISOString\(\)\.slice\(0, 10\)/,
        ),
      ]).toEqual([f, false])
    }
    expect(has("components/Jobs/JobsView.tsx", "serverDate(")).toBe(true)
  })
})

describe("stati veri (F12)", () => {
  test("le schede Aziende e il CV distinguono caricamento ed errore dal vuoto", () => {
    expect(has("components/Companies/ToSendTab.tsx", "<QueryState")).toBe(true)
    expect(has("components/Companies/ManualTab.tsx", "<QueryState")).toBe(true)
    expect(
      has("routes/_layout/cv.tsx", /saved\.isError[\s\S]{0,80}PageError/),
    ).toBe(true)
  })
})

describe("conferme e barra di stato (A1, A3)", () => {
  test("bacheca e «Ripristina predefiniti» usano useConfirm", () => {
    expect(has("components/Applications/Board.tsx", "useConfirm()")).toBe(true)
    expect(has("components/Applications/Board.tsx", 'role="alertdialog"')).toBe(
      false,
    )
    expect(has("components/Settings/SettingsUi.tsx", "useConfirm()")).toBe(true)
  })

  test("la percentuale non si annuncia: solo il cambio di stato", () => {
    const html = renderToStaticMarkup(
      <StatusBarView
        running={[{ label: "Ricerca annunci", progress: 60 }]}
        savedAt={null}
        online
        pageLoading={false}
      />,
    )
    const live = html.match(/role="status"[^>]*>([^<]*)</)?.[1]
    expect(live).toBe("Ricerca annunci")
  })
})

describe("uscita (F14)", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)
  test("all'uscita la cache si svuota e le attese si fermano", () => {
    expect(has("hooks/useAuth.ts", "queryClient.clear()")).toBe(true)
    expect(has("hooks/useAuth.ts", "cancelWaits()")).toBe(true)
    expect(has("lib/sse.ts", "signal")).toBe(true)
    expect(has("components/Settings/GeneralSection.tsx", "saveBlob(")).toBe(
      true,
    )
  })

  test("waitTask si ferma subito quando si annulla", async () => {
    const original = TasksService.getTask
    ;(TasksService as { getTask: unknown }).getTask = async () => ({
      data: { status: "running" },
    })
    try {
      const started = Date.now()
      const waiting = waitTask("t1")
      await new Promise((r) => setTimeout(r, 20))
      cancelWaits()
      await expect(waiting).rejects.toThrow("annullata")
      expect(Date.now() - started).toBeLessThan(1000)
    } finally {
      ;(TasksService as { getTask: unknown }).getTask = original
    }
  })
})
