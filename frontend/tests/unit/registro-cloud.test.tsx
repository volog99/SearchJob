// Registro degli invii al cloud (F55): colonne, riga per invio, nessun testo.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let CloudLogView: typeof import("../../src/components/Settings/CloudLog").CloudLogView

beforeAll(async () => {
  registerDom()
  CloudLogView = (await import("../../src/components/Settings/CloudLog"))
    .CloudLogView
})
afterAll(unregisterDom)

describe("CloudLogView", () => {
  test("una riga per invio con le cinque colonne e «testo e immagine»", async () => {
    const m = await mountInRouter(
      <CloudLogView
        rows={[
          {
            at: "2026-12-03T10:30:00Z",
            destination: "Anthropic (Claude)",
            what: "Redattore CV",
            subject: "testo e immagine",
            pii_count: 4,
            ok: true,
          },
          {
            at: "2026-12-03T10:00:00Z",
            destination: "Anthropic (Claude)",
            what: "Revisore",
            subject: "testo",
            pii_count: 0,
            ok: false,
          },
        ]}
      />,
    )
    const heads = [...m.container.querySelectorAll("th")].map(
      (h) => h.textContent,
    )
    expect(heads).toEqual([
      "Quando",
      "A chi",
      "Cosa",
      "Contenuto",
      "Dati sostituiti",
    ])
    const rows = m.container.querySelectorAll("tbody tr")
    expect(rows.length).toBe(2)
    expect(rows[0].textContent).toContain("testo e immagine")
    expect(rows[0].textContent).toContain("4")
    expect(rows[1].textContent).toContain("non riuscito")
    m.unmount()
  })
})
