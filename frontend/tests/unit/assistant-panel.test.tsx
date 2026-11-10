// Pannello laterale dell'Assistente (piano M3 T3.4): si apre dall'icona, prende il focus, Esc lo chiude.
// Radix decide all'import se c'è un documento: il DOM va registrato prima di importare il componente.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act, type ComponentType, type ReactNode, useState } from "react"

import { mount, registerDom, unregisterDom } from "./dom"

type PanelProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  children: ReactNode
}
let AssistantPanel: ComponentType<PanelProps>

function Harness() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        Assistente
      </button>
      <AssistantPanel open={open} onOpenChange={setOpen}>
        <p>Ciao, come posso aiutarti?</p>
      </AssistantPanel>
    </>
  )
}

const dialog = () => document.querySelector('[role="dialog"]')

describe("AssistantPanel", () => {
  beforeAll(async () => {
    registerDom()
    AssistantPanel = (
      await import("../../src/components/Assistant/AssistantPanel")
    ).default
  })
  afterAll(unregisterDom)

  test("chiuso: niente pannello; aperto: titolo, contenuto e focus dentro; Esc chiude", () => {
    const view = mount(<Harness />)
    expect(dialog()).toBeNull()

    act(() => view.container.querySelector("button")?.click())
    const panel = dialog()
    expect(panel).not.toBeNull()
    expect(panel?.textContent).toContain("Assistente")
    expect(panel?.textContent).toContain("Ciao, come posso aiutarti?")
    expect(panel?.contains(document.activeElement)).toBe(true)

    act(() => {
      document.activeElement?.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
      )
    })
    expect(dialog()).toBeNull()
    view.unmount()
  })
})
