// R10(a) Aziende, Contatti, Registro, Assistente e agenda: funzioni pure e viste senza rete.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import type { ContactRow } from "../../src/client"
import { countdownLabel } from "../../src/lib/agenda"
import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let ContactsTable: typeof import("../../src/components/Contacts/ContactsTable").default
let ChatHeader: typeof import("../../src/components/Assistant/ChatHeader").default
let ChangeRowView: typeof import("../../src/components/Settings/RegistroSection").ChangeRowView
let isSplit: typeof import("../../src/components/Contacts/contactRows").isSplit

beforeAll(async () => {
  registerDom()
  ContactsTable = (await import("../../src/components/Contacts/ContactsTable"))
    .default
  ChatHeader = (await import("../../src/components/Assistant/ChatHeader"))
    .default
  ChangeRowView = (
    await import("../../src/components/Settings/RegistroSection")
  ).ChangeRowView
  isSplit = (await import("../../src/components/Contacts/contactRows")).isSplit
})
afterAll(unregisterDom)

const row = (o: Partial<ContactRow> = {}) =>
  ({
    id: "c1",
    title: "Elisa Ferri",
    name: "Elisa Ferri",
    role: "risorse umane",
    company_name: "Gardini",
    email: null,
    phone: null,
    last_contact: null,
    next_reminder: null,
    expires_at: null,
    status: "normal",
    email_bounced: false,
    ...o,
  }) as ContactRow

describe("countdownLabel", () => {
  const now = new Date("2026-12-07T10:00:00Z")
  test("ore e minuti, solo minuti, passato e giorno intero", () => {
    expect(
      countdownLabel({ when: "2026-12-07T15:48:00Z", all_day: false }, now),
    ).toBe("tra 5 h 48 min")
    expect(
      countdownLabel({ when: "2026-12-07T10:20:00Z", all_day: false }, now),
    ).toBe("tra 20 min")
    expect(
      countdownLabel({ when: "2026-12-07T09:00:00Z", all_day: false }, now),
    ).toBeNull()
    expect(
      countdownLabel({ when: "2026-12-07T15:00:00Z", all_day: true }, now),
    ).toBeNull()
    expect(
      countdownLabel({ when: "2026-12-09T15:00:00Z", all_day: false }, now),
    ).toBeNull()
  })
})

describe("isSplit", () => {
  test("due colonne solo da 1360 px", () => {
    expect(isSplit(1366)).toBe(true)
    expect(isSplit(1280)).toBe(false)
  })
})

describe("ContactsTable a due colonne", () => {
  test("compatta: quattro colonne, riga scelta segnata", async () => {
    const m = await mountInRouter(
      <ContactsTable
        rows={[row(), row({ id: "c2", title: "Paolo Rossi" })]}
        onOpen={() => {}}
        compact
        selectedId="c2"
      />,
    )
    const heads = [...m.container.querySelectorAll("th")].map(
      (h) => h.textContent,
    )
    expect(heads).toEqual([
      "Nome",
      "Azienda",
      "Ultimo contatto",
      "Prossimo passo",
    ])
    const rows = m.container.querySelectorAll("tbody tr")
    expect(rows[1].getAttribute("aria-current")).toBe("true")
    expect(rows[0].getAttribute("aria-current")).toBeNull()
    m.unmount()
  })
})

describe("ChatHeader", () => {
  test("lascia posto alla X del pannello e «Nuova conversazione» c'è", async () => {
    let clicked = false
    const m = await mountInRouter(
      <ChatHeader
        canEditApp={false}
        dev={false}
        onDev={() => {}}
        onNew={() => {
          clicked = true
        }}
      />,
    )
    const root = m.container.firstElementChild as HTMLElement
    expect(root.className).toContain("pr-10")
    const b = [...m.container.querySelectorAll("button")].find((x) =>
      x.textContent?.includes("Nuova conversazione"),
    )
    b?.click()
    expect(clicked).toBe(true)
    m.unmount()
  })
})

describe("ChangeRowView", () => {
  const base = {
    id: "1",
    at: "2026-12-03T10:30:00Z",
    key: "spont_daily_cap",
    sub: null,
    section: "candidature",
    before: 3,
    after: 5,
    who: "Marco",
    status: "annullabile",
  }
  test("voce, sezione come link, prima e dopo, Annulla", async () => {
    const m = await mountInRouter(
      <table>
        <tbody>
          <ChangeRowView
            row={base as never}
            admin
            label="Spontanee al giorno"
            before="3"
            after="5"
            onUndo={() => {}}
          />
        </tbody>
      </table>,
    )
    expect(m.container.textContent).toContain("Spontanee al giorno")
    expect(m.container.querySelector("a")?.textContent).toBe("Candidature")
    expect(m.container.textContent).toContain("3")
    expect(m.container.textContent).toContain("5")
    expect(m.container.textContent).toContain("Annulla")
    m.unmount()
  })
  test("annullata: testo semplice, nessun pulsante", async () => {
    const m = await mountInRouter(
      <table>
        <tbody>
          <ChangeRowView
            row={{ ...base, status: "annullata" } as never}
            admin
            label="x"
            before="3"
            after="5"
            onUndo={() => {}}
          />
        </tbody>
      </table>,
    )
    expect(m.container.querySelector("button")).toBeNull()
    expect(m.container.textContent).toContain("Annullata")
    m.unmount()
  })
})

describe("matchesCompany (filtro della pagina Aziende)", () => {
  const c = (name: string, municipality: string | null) =>
    ({ company: { name, municipality, domain: null } }) as never
  test("per nome o comune, senza accenti né maiuscole; vuoto = tutte", async () => {
    const { matchesCompany } = await import(
      "../../src/components/Companies/companyText"
    )
    expect(matchesCompany(c("Gardini Spa", "Bologna"), "")).toBe(true)
    expect(matchesCompany(c("Gardini Spa", "Bologna"), "gard")).toBe(true)
    expect(matchesCompany(c("Gardini Spa", "Forlì"), "forli")).toBe(true)
    expect(matchesCompany(c("Gardini Spa", "Bologna"), "rossi")).toBe(false)
    expect(matchesCompany(c("", null), "x")).toBe(false)
  })
})
