// Scelta iniziale del provider (spec Provider AI liberi §6): consigliato il modello sul PC, la scelta salva il
// ruolo con PUT /roles/{role}; elenco vuoto (utente normale o nessun modello) = nessuna scheda. Servizio finto.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import { AiService, type FirstChoiceOut } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Card: typeof import("../../src/components/Settings/FirstChoiceCard").default

beforeAll(async () => {
  registerDom()
  Card = (await import("../../src/components/Settings/FirstChoiceCard")).default
})
afterAll(unregisterDom)

const LOCAL = {
  connection_id: "c-pc",
  connection_label: "PC",
  provider: "ollama",
  model: "qwen3-vl:8b",
  local: true,
}
const CLOUD = {
  connection_id: "c-cloud",
  connection_label: "Personale",
  provider: "anthropic",
  model: "claude-sonnet-5-5",
  local: false,
}
const LIST: FirstChoiceOut[] = [
  {
    role: "lettore_foto",
    label: "Lettore di foto",
    functions: "Lettura di foto e scansioni",
    chosen: false,
    recommended: LOCAL,
    options: [LOCAL, CLOUD],
  },
  {
    role: "estrattore",
    label: "Lettore di pagine web",
    functions: "Lettura dei siti",
    chosen: true,
    recommended: CLOUD,
    options: [CLOUD],
  },
]
const original = {
  getFirstChoice: AiService.getFirstChoice,
  setRole: AiService.setRole,
}
const asData = <T,>(data: T) => Promise.resolve({ data }) as never

describe("Scelta iniziale dell'AI", () => {
  test("elenco vuoto: nessuna scheda", async () => {
    AiService.getFirstChoice = (() => asData([])) as never
    const view = await mountInRouter(<Card />)
    expect(view.container.textContent).not.toContain("Con quale AI")
    view.unmount()
    Object.assign(AiService, original)
  })

  test("mostra solo i ruoli da scegliere, con il PC consigliato; il cloud scelto si salva", async () => {
    const sent: { role: string; body: Record<string, unknown> }[] = []
    let done = 0
    AiService.getFirstChoice = (() => asData(LIST)) as never
    AiService.setRole = ((opts: {
      path: { role: string }
      body: Record<string, unknown>
    }) => {
      sent.push({ role: opts.path.role, body: opts.body })
      return asData({})
    }) as never
    const view = await mountInRouter(<Card onDone={() => (done += 1)} />)
    const text = view.container.textContent ?? ""
    expect(text).toContain("Lettore di foto")
    expect(text).not.toContain("Lettore di pagine web") // già scelto
    expect(text).toContain("PC · qwen3-vl:8b — sul PC")
    expect(text).toContain("cloud, pseudonimizzato")
    const radios = [
      ...view.container.querySelectorAll<HTMLInputElement>(
        'input[type="radio"]',
      ),
    ]
    expect(radios[0].checked).toBe(true) // consigliato: il modello sul PC
    await act(async () => radios[1].click())
    const button = [...view.container.querySelectorAll("button")].find((b) =>
      b.textContent?.includes("Salva la scelta"),
    )
    await act(async () => button?.click())
    await flush()
    expect(sent).toEqual([
      {
        role: "lettore_foto",
        body: {
          mode: "fisso",
          connection_id: "c-cloud",
          model: "claude-sonnet-5-5",
        },
      },
    ])
    expect(done).toBe(1)
    view.unmount()
    Object.assign(AiService, original)
  })
})
