// Indicatore di salvataggio (piano M3 T3.1): «Salvataggio…», «Salvato alle HH:MM» (Europe/Rome), «Non salvato · Riprova».
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"
import { renderToStaticMarkup } from "react-dom/server"

import SaveIndicator from "../../src/components/Common/SaveIndicator"
import {
  formatTime,
  resetSaveStatus,
  useSaveStatus,
} from "../../src/hooks/useSaveStatus"
import { mount, registerDom, unregisterDom } from "./dom"

const AT = new Date("2026-11-10T13:32:00Z") // 14:32 a Roma (ora solare)

describe("formatTime", () => {
  test("ora di Roma, due cifre, solare e legale", () => {
    expect(formatTime(AT)).toBe("14:32")
    expect(formatTime(new Date("2026-07-10T07:05:00Z"))).toBe("09:05")
  })
})

let api: ReturnType<typeof useSaveStatus> | undefined
function Probe() {
  api = useSaveStatus()
  return <SaveIndicator status={api.status} savedAt={api.savedAt} />
}

describe("SaveIndicator", () => {
  test("in salvataggio: testo e aria-live", () => {
    const html = renderToStaticMarkup(<SaveIndicator status="saving" />)
    expect(html).toContain("Salvataggio…")
    expect(html).toContain('aria-live="polite"')
  })

  test("salvato: «Salvato alle 14:32» con l'ora in mono", () => {
    const html = renderToStaticMarkup(
      <SaveIndicator status="saved" savedAt={AT} />,
    )
    expect(html).toMatch(/Salvato alle\s*<[^>]*font-mono[^>]*>14:32</)
  })

  test("inattivo: nessun testo", () => {
    expect(renderToStaticMarkup(<SaveIndicator status="idle" />)).not.toMatch(
      /Salvat/,
    )
  })
})

describe("SaveIndicator con DOM", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("errore: «Non salvato · Riprova» e il pulsante chiama onRetry", () => {
    let retried = 0
    const view = mount(
      <SaveIndicator status="error" onRetry={() => retried++} />,
    )
    expect(view.container.textContent).toBe("Non salvato · Riprova")
    const button = view.container.querySelector("button")
    expect(button?.textContent).toBe("Riprova")
    act(() => button?.click())
    expect(retried).toBe(1)
    view.unmount()
  })

  test("useSaveStatus: mark(saved) registra l'ora per tutta l'app", () => {
    resetSaveStatus() // lo stato è globale: un altro file di test può averlo lasciato a «saving»
    const view = mount(<Probe />)
    expect(api?.status).toBe("idle")
    act(() => api?.mark("saving"))
    expect(view.container.textContent).toBe("Salvataggio…")
    act(() => api?.mark("saved"))
    expect(api?.savedAt).toBeInstanceOf(Date)
    expect(view.container.textContent).toMatch(/^Salvato alle \d\d:\d\d$/)
    view.unmount()
  })
})
