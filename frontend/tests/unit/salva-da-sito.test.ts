// «Salva da qualunque sito» (spec otto funzioni §2.2): il pulsante dei preferiti manda i dati solo a SearchJob.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import {
  bookmarkletCode,
  IMPORT_MESSAGE,
  READY_MESSAGE,
  readPayload,
} from "../../src/lib/bookmarklet"
import { registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

describe("pulsante dei preferiti", () => {
  test("apre /importa e manda i dati solo all'origine di SearchJob", () => {
    document.title = "Magazziniere - Portale"
    document.body.innerHTML =
      '<p>Cercasi magazziniere</p><script type="application/ld+json">{"@type":"JobPosting"}</script>'
    const sent: unknown[][] = []
    const popup = { postMessage: (...a: unknown[]) => sent.push(a) }
    let opened = ""
    window.open = ((u: string) => {
      opened = u
      return popup
    }) as unknown as typeof window.open
    const code = bookmarkletCode("http://localhost:8000")
    expect(code.startsWith("javascript:")).toBe(true)
    new Function(decodeURIComponent(code.slice("javascript:".length)))()
    expect(opened).toBe("http://localhost:8000/importa")
    window.dispatchEvent(
      new MessageEvent("message", { data: "altro", source: popup as never }),
    )
    expect(sent).toHaveLength(0) // solo il segnale «pronto» della finestra aperta
    window.dispatchEvent(
      new MessageEvent("message", {
        data: READY_MESSAGE,
        source: popup as never,
      }),
    )
    expect(sent).toHaveLength(1)
    const [data, origin] = sent[0] as [Record<string, unknown>, string]
    expect(origin).toBe("http://localhost:8000")
    expect(data.type).toBe(IMPORT_MESSAGE)
    expect(data.title).toBe("Magazziniere - Portale")
    expect(data.jsonld).toEqual(['{"@type":"JobPosting"}'])
  })

  test("messaggi estranei o malformati si ignorano, i campi vuoti no", () => {
    expect(readPayload(null)).toBeNull()
    expect(readPayload({ type: "altro", url: "x" })).toBeNull()
    expect(readPayload({ type: IMPORT_MESSAGE })).toBeNull()
    expect(
      readPayload({
        type: IMPORT_MESSAGE,
        url: "https://a.it",
        jsonld: [1, "{}"],
      }),
    ).toEqual({
      type: IMPORT_MESSAGE,
      url: "https://a.it",
      title: "",
      text: "",
      jsonld: ["{}"],
    })
  })
})
