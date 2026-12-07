// Rete LinkedIn (spec funzioni §2.1, scelta 2b): anteprima delle connessioni, scelta, esito dal server, segno
// nella rubrica e link del profilo solo http(s). Solo dati finti.
import { describe, expect, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, type ReactNode } from "react"

import {
  type ConnectionsPreview,
  type ContactRow,
  ProfilesService,
} from "../../src/client"
import { Marks } from "../../src/components/Contacts/ContactsTable"
import {
  isNetwork,
  profileLink,
} from "../../src/components/Contacts/contactRows"
import ConnectionsImport, {
  connectionsText,
  missingText,
  personText,
  summaryText,
} from "../../src/components/Profile/ConnectionsImport"
import { mount } from "./dom"

const client = () =>
  new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
const wrap = (qc: QueryClient, node: ReactNode) => (
  <QueryClientProvider client={qc}>{node}</QueryClientProvider>
)
const flush = () =>
  act(async () => {
    await new Promise((r) => setTimeout(r, 0))
  })
const button = (root: HTMLElement, text: string) =>
  [...root.querySelectorAll("button")].find(
    (b) => b.textContent === text,
  ) as HTMLButtonElement

const PREVIEW: ConnectionsPreview = {
  total: 3,
  importable: 2,
  with_email: 1,
  sample: [
    { first_name: "Giulia", last_name: "Verdi", company: "Ditta Finta Srl" },
    { first_name: "Paolo", last_name: "Neri", position: "Autista" },
  ],
  missing: [],
}

describe("anteprima delle connessioni", () => {
  test("riepilogo, colonne mancanti e righe", () => {
    expect(connectionsText(PREVIEW)).toBe(
      "3 connessioni · 2 da aggiungere · 1 con l'email",
    )
    expect(connectionsText({ ...PREVIEW, total: 1 })).toContain("1 connessione")
    expect(missingText([])).toBeNull()
    expect(missingText(["Company", "Position"])).toBe(
      "Il file non ha: azienda, ruolo. Si tengono nome e profilo.",
    )
    expect(personText({})).toBe("Senza nome") // riga vuota: niente «undefined»
    expect(personText(PREVIEW.sample[1])).toBe("Paolo Neri · Autista")
    expect(summaryText({ created: 2, merged: 1, skipped: 0 })).toBe(
      "Rete LinkedIn: 2 nuovi, 1 già in rubrica, 0 scartati",
    )
    expect(summaryText({})).toBe(
      "Rete LinkedIn: 0 nuovi, 0 già in rubrica, 0 scartati",
    )
  })

  test("si aggiunge con la scelta fatta, una volta sola, e l'esito viene dal server", async () => {
    const original = { applyConnections: ProfilesService.applyConnections }
    const sent: string[] = []
    ProfilesService.applyConnections = ((o: { body: { scope?: string } }) => {
      sent.push(o.body.scope ?? "")
      return Promise.resolve({
        data: { summary: { created: 1, merged: 0, skipped: 2 } },
      })
    }) as unknown as typeof original.applyConnections
    const file = new File(["x"], "Connections.csv")
    const view = mount(
      wrap(
        client(),
        <ConnectionsImport profileId="p" file={file} connections={PREVIEW} />,
      ),
    )
    try {
      const text = view.container.textContent ?? ""
      expect(text).toContain("Giulia Verdi · Ditta Finta Srl")
      expect(text).toContain("Nome e cognome non vanno mai all'AI")
      const known = view.container.querySelector<HTMLInputElement>(
        "#ambito-known_companies",
      )
      await act(async () => known?.click())
      const add = button(view.container, "Aggiungi alla rubrica")
      await act(async () => {
        add.click()
        add.click() // doppio clic
      })
      await flush()
    } finally {
      Object.assign(ProfilesService, original)
    }
    expect(sent).toEqual(["known_companies"])
    expect(view.container.querySelector("[role=status]")?.textContent).toBe(
      "Rete LinkedIn: 1 nuovi, 0 già in rubrica, 2 scartati",
    )
    view.unmount()
  })

  test("niente da aggiungere: il pulsante è spento", () => {
    const view = mount(
      wrap(
        client(),
        <ConnectionsImport
          profileId="p"
          file={new File([""], "Connections.csv")}
          connections={{ ...PREVIEW, importable: 0, sample: [] }}
        />,
      ),
    )
    expect(button(view.container, "Aggiungi alla rubrica").disabled).toBe(true)
    view.unmount()
  })
})

describe("rete nella rubrica", () => {
  const row = (origin: string, status = "normal") =>
    ({ id: "c", title: "Giulia Verdi", origin, status }) as ContactRow

  test("il segno «Rete LinkedIn» solo per i contatti importati", () => {
    expect(isNetwork(row("linkedin"))).toBe(true)
    expect(isNetwork(row("manuale"))).toBe(false)
    expect(isNetwork({})).toBe(false)
    const net = mount(<Marks row={row("linkedin", "do_not_contact")} />)
    expect(net.container.textContent).toBe("Non contattareRete LinkedIn")
    net.unmount()
    const plain = mount(<Marks row={row("manuale")} />)
    expect(plain.container.textContent).toBe("")
    plain.unmount()
  })

  test("il link del profilo si apre solo se è http(s)", () => {
    expect(profileLink("https://www.linkedin.com/in/x")).toBe(
      "https://www.linkedin.com/in/x",
    )
    expect(profileLink("javascript:alert(1)")).toBeUndefined()
    expect(profileLink("linkedin.com/in/x")).toBeUndefined()
    expect(profileLink(null)).toBeUndefined()
  })
})
