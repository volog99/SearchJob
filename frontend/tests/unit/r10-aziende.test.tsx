// R10(a) Aziende, Contatti, Registro, Assistente e agenda: funzioni pure e viste senza rete.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import type { ContactRow } from "../../src/client"
import { countdownLabel } from "../../src/lib/agenda"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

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

describe("rangeLabel e todayLine (agenda)", () => {
  const now = new Date("2026-12-07T08:00:00Z")
  const it = (o: Record<string, unknown>) =>
    ({
      kind: "colloquio",
      when: "2026-12-07T09:00:00Z",
      all_day: false,
      title: "x",
      link: "/candidature?app=1",
      ...o,
    }) as never
  test("l'ora di fine solo se la durata è nota", async () => {
    const { rangeLabel } = await import("../../src/lib/agenda")
    expect(rangeLabel(it({ end: "2026-12-07T09:45:00Z" }))).toMatch(
      /^\d{2}:\d{2}–\d{2}:\d{2}$/,
    )
    expect(rangeLabel(it({}))).toMatch(/^\d{2}:\d{2}$/)
    expect(rangeLabel(it({ all_day: true }))).toBe("scade")
  })
  test("la linea del giorno ha solo gli impegni di oggi, in ordine d'ora", async () => {
    const { todayLine } = await import("../../src/lib/agenda")
    const line = todayLine(
      {
        next: it({ title: "primo", when: "2026-12-07T09:00:00Z" }),
        later: [
          it({ title: "domani", when: "2026-12-08T09:00:00Z" }),
          it({ title: "prima", when: "2026-12-07T08:30:00Z" }),
          it({ title: "scade", all_day: true, kind: "scadenza" }),
        ],
      },
      now,
    )
    expect(line.map((i) => i.title)).toEqual(["prima", "primo"])
  })
})

describe("filtro di Aziende su tutte le linguette", () => {
  test("matchesOutreach segue l'azienda; countText dice «N di M» solo con un filtro", async () => {
    const { matchesOutreach, countText } = await import(
      "../../src/components/Companies/companyText"
    )
    const byId = new Map([
      ["a", { company: { name: "Gardini", municipality: "Forlì" } }],
    ])
    expect(matchesOutreach({ company_id: "a" }, byId as never, "gard")).toBe(
      true,
    )
    expect(matchesOutreach({ company_id: "a" }, byId as never, "rossi")).toBe(
      false,
    )
    expect(matchesOutreach({ company_id: "zz" }, byId as never, "")).toBe(true)
    expect(matchesOutreach({ company_id: "zz" }, byId as never, "x")).toBe(
      false,
    )
    expect(countText(2, 9, "")).toBe("9")
    expect(countText(2, 9, " gard ")).toBe("2 di 9")
  })
})

describe("dopo l'eliminazione", () => {
  test("si passa al contatto successivo, o al precedente se era l'ultimo", async () => {
    const { nextAfterRemoval } = await import(
      "../../src/components/Contacts/contactRows"
    )
    const rows = [{ id: "a" }, { id: "b" }, { id: "c" }]
    expect(nextAfterRemoval(rows, "a")?.id).toBe("b")
    expect(nextAfterRemoval(rows, "b")?.id).toBe("c")
    expect(nextAfterRemoval(rows, "c")?.id).toBe("b")
    expect(nextAfterRemoval([{ id: "a" }], "a")).toBeUndefined()
  })
})

describe("scheda contatto a due colonne", () => {
  test("segnala le modifiche non salvate e mostra il riepilogo chiave-valore", async () => {
    const { ContactsService } = await import("../../src/client")
    const { ConfirmProvider } = await import(
      "../../src/components/Common/ConfirmProvider"
    )
    const ContactSheet = (
      await import("../../src/components/Contacts/ContactSheet")
    ).default
    const original = ContactsService.readContact
    ContactsService.readContact = (() =>
      Promise.resolve({
        data: {
          contact: {
            id: "c1",
            profile_id: "p",
            name: "Elisa Ferri",
            role: "risorse umane",
            company_name: "Gardini",
            company_id: "co1",
            email: "elisa@gardini.test",
            phone: null,
            status: "normal",
          },
          title: "Elisa Ferri",
          links: [
            {
              origin: "annuncio",
              found_at: "2026-12-01T10:00:00Z",
              application_id: "app1",
              job_title: "Magazziniere",
            },
          ],
          events: [],
          reminders: [],
          blocked_reason: null,
        },
      })) as unknown as typeof original
    const seen: boolean[] = []
    const m = await mountInRouter(
      <ConfirmProvider>
        <ContactSheet
          inline
          contactId="c1"
          onClose={() => {}}
          onDirtyChange={(d) => seen.push(d)}
        />
      </ConfirmProvider>,
    )
    await flush()
    const kv = m.container.querySelector("[data-testid='contatto-riepilogo']")
    expect(kv?.textContent).toContain("elisa@gardini.test")
    expect(kv?.textContent).toContain("Magazziniere")
    expect(m.container.textContent).not.toContain("Copia elisa@")
    expect(seen).not.toContain(true) // appena caricata non ha «modifiche»
    // i 7 campi non sono sempre aperti: si aprono con «Modifica» (R10a)
    expect(m.container.querySelector("#contatto-role")).toBeNull()
    const edit = [...m.container.querySelectorAll("button")].find(
      (b) => b.textContent === "Modifica",
    ) as HTMLButtonElement
    await act(async () => {
      edit.click()
    })
    const input = m.container.querySelector(
      "#contatto-role",
    ) as HTMLInputElement
    const set = Object.getOwnPropertyDescriptor(
      HTMLInputElement.prototype,
      "value",
    )?.set
    await act(async () => {
      input.focus() // happy-dom: React legge il cambio dal campo attivo (keyup)
      set?.call(input, "responsabile")
      input.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
    })
    expect(seen.at(-1)).toBe(true)
    // «Non contattare» sta in fondo, dopo il modulo
    const buttons = [...m.container.querySelectorAll("button")].map(
      (b) => b.textContent,
    )
    expect(buttons.indexOf("Non contattare")).toBeGreaterThan(
      buttons.indexOf("Salva modifiche"),
    )
    ContactsService.readContact = original
    m.unmount()
  })
})
