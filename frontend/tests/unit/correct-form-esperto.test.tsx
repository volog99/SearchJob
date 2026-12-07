// R10(a) Impara un sito: «Correggi a mano» avvisa che è per esperti e non nasconde nulla ai non esperti.
import { afterAll, beforeAll, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let CorrectForm: typeof import("../../src/components/Sources/Learn/CorrectForm").default

beforeAll(async () => {
  registerDom()
  CorrectForm = (await import("../../src/components/Sources/Learn/CorrectForm"))
    .default
})
afterAll(unregisterDom)

test("l'avviso «Da esperto» sta sopra i campi e il modulo funziona come prima", async () => {
  const learning = {
    error: null,
    busy: false,
    correct: async () => true,
    clearError: () => {},
  } as never
  const m = await mountInRouter(
    <CorrectForm
      recipe={{ list_item: "li.job", fields: {} } as never}
      learning={learning}
      onClose={() => {}}
    />,
  )
  const note = m.container.querySelector("[data-testid='avviso-esperto']")
  expect(note?.textContent).toContain("Da esperto")
  expect(note?.textContent).toContain("selettori CSS")
  const form = m.container.querySelector("form[aria-label='Correggi a mano']")
  expect(form?.firstElementChild).toBe(note as Element) // è la prima cosa che si legge
  // senza modifiche «Applica la correzione» resta spento: nessun invio a vuoto
  const apply = [...m.container.querySelectorAll("button")].find(
    (b) => b.textContent === "Applica la correzione",
  )
  expect(apply?.hasAttribute("disabled")).toBe(true)
  m.unmount()
})
