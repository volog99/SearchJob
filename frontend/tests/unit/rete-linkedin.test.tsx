// Rete LinkedIn (spec funzioni §2.1, scelta 2b): anteprima delle connessioni, scelta, esito dal server, segno
// nella rubrica e link del profilo solo http(s). Solo dati finti.
import { describe, expect, test } from "bun:test"
import { act } from "react"

import {
  type ConnectionsPreview,
  type ContactRow,
  ContactsService,
  ProfilesService,
} from "../../src/client"
import { Marks } from "../../src/components/Contacts/ContactsTable"
import {
  isNetwork,
  profileLink,
} from "../../src/components/Contacts/contactRows"
import LinkedInNetwork from "../../src/components/Contacts/LinkedInNetwork"
import ConnectionsImport, {
  connectionsText,
  leftBehind,
  missingText,
  personText,
  scopeLabels,
  summaryText,
} from "../../src/components/Profile/ConnectionsImport"
import { mount } from "./dom"
import { mountInRouter } from "./router"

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
    expect(missingText(["Email Address"])).toBe("Il file non ha: email.")
    expect(personText({})).toBe("Senza nome") // riga vuota: niente «undefined»
    expect(personText(PREVIEW.sample[1])).toBe("Paolo Neri · Autista")
    expect(summaryText({ created: 2, merged: 1, skipped: 0 })).toBe(
      "Rete LinkedIn: 2 nuovi, 1 già in rubrica, 0 scartati",
    )
    expect(summaryText({})).toBe(
      "Rete LinkedIn: 0 nuovi, 0 già in rubrica, 0 scartati",
    )
    // fuori ambito: contate a parte, mai tra le «scartate»
    expect(
      summaryText({ created: 1, merged: 0, skipped: 0, out_of_scope: 4 }),
    ).toBe(
      "Rete LinkedIn: 1 nuovi, 0 già in rubrica, 0 scartati, 4 fuori dalla scelta",
    )
    expect(scopeLabels({ ...PREVIEW, in_known_companies: 1 })).toEqual([
      "Tutte (2)",
      "Solo chi lavora in aziende dei tuoi annunci (1)",
    ])
  })

  test("si aggiunge con la scelta fatta, una volta sola, e l'esito viene dal server", async () => {
    const original = { applyConnections: ProfilesService.applyConnections }
    const sent: string[] = []
    let finish = (_v: unknown) => {}
    ProfilesService.applyConnections = ((o: { body: { scope?: string } }) => {
      sent.push(o.body.scope ?? "")
      return new Promise((resolve) => {
        finish = resolve
      })
    }) as unknown as typeof original.applyConnections
    const added: number[] = []
    const file = new File(["x"], "Connections.csv")
    const view = await mountInRouter(
      <ConnectionsImport
        profileId="p"
        file={file}
        connections={PREVIEW}
        onAdded={() => added.push(1)}
      />,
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
      // in attesa: «Aggiungo…» e pulsante occupato
      const busy = view.container.querySelector("[aria-busy=true]")
      expect(busy?.textContent).toContain("Aggiungo…")
      await act(async () =>
        finish({
          data: {
            summary: { created: 1, merged: 0, skipped: 0, out_of_scope: 2 },
          },
        }),
      )
      await flush()
    } finally {
      Object.assign(ProfilesService, original)
    }
    expect(sent).toEqual(["known_companies"])
    expect(added).toEqual([1])
    expect(
      view.container.querySelector("[role=status]")?.textContent,
    ).toContain(
      "Rete LinkedIn: 1 nuovi, 0 già in rubrica, 0 scartati, 2 fuori dalla scelta",
    )
    const link = [...view.container.querySelectorAll("a")].find(
      (a) => a.textContent === "Vedi la rete in Contatti",
    )
    expect(link?.getAttribute("href")).toBe("/contatti?rete=true")
    view.unmount()
  })

  test("niente da aggiungere: il pulsante è spento", async () => {
    const view = await mountInRouter(
      <ConnectionsImport
        profileId="p"
        file={new File([""], "Connections.csv")}
        connections={{ ...PREVIEW, importable: 0, sample: [] }}
      />,
    )
    expect(button(view.container, "Aggiungi alla rubrica").disabled).toBe(true)
    view.unmount()
  })

  test("chiudere senza aggiungere le connessioni lo dice", () => {
    expect(leftBehind(PREVIEW, false)).toBe(
      "Connessioni di LinkedIn non aggiunte alla rubrica: puoi farlo quando vuoi da «Importa da LinkedIn o Europass».",
    )
    expect(leftBehind(PREVIEW, true)).toBeNull() // aggiunte
    expect(leftBehind({ ...PREVIEW, importable: 0 }, false)).toBeNull() // niente da aggiungere
    expect(leftBehind(undefined, false)).toBeNull() // file senza connessioni
  })
})

describe("interruttore della rete nei Contatti", () => {
  const withSize = async (count: number, props: Record<string, unknown>) => {
    const original = {
      linkedinNetworkSize: ContactsService.linkedinNetworkSize,
    }
    ContactsService.linkedinNetworkSize = (() =>
      Promise.resolve({
        data: { count },
      })) as unknown as typeof original.linkedinNetworkSize
    const shown: boolean[] = []
    const view = await mountInRouter(
      <LinkedInNetwork
        profileId="p"
        shown={false}
        empty={false}
        onShow={(on) => shown.push(on)}
        {...props}
      />,
    )
    await flush()
    Object.assign(ContactsService, original)
    return { view, shown }
  }

  test("senza rete: niente interruttore, solo il rimando all'importazione", async () => {
    const { view } = await withSize(0, {})
    expect(view.container.querySelector("#mostra-rete-linkedin")).toBeNull()
    const link = view.container.querySelector("a")
    expect(view.container.textContent).toContain("Importa le connessioni")
    expect(link?.getAttribute("href")).toBe("/profilo")
    view.unmount()
  })

  test("con la rete: interruttore; a elenco vuoto il numero dei nascosti e «mostrala»", async () => {
    const { view, shown } = await withSize(3, { empty: true })
    expect(view.container.querySelector("#mostra-rete-linkedin")).not.toBeNull()
    expect(view.container.textContent).toContain(
      "3 contatti nella rete LinkedIn nascosta",
    )
    await act(async () => button(view.container, "mostrala").click())
    expect(shown).toEqual([true])
    view.unmount()
    const open = await withSize(3, { shown: true })
    expect(
      button(open.view.container, "Rimuovi la rete LinkedIn"),
    ).toBeDefined()
    expect(open.view.container.textContent).not.toContain("nascosta")
    open.view.unmount()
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
