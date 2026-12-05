// J6 dati grezzi (spec js-formati §6): link nei dettagli tecnici della fonte e tetto delle pagine col browser.
import { describe, expect, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, type ReactNode } from "react"

import { SourcesService } from "../../src/client"
import { RenderedPagesField } from "../../src/components/Sources/LimitsSection"
import RawDataLinks, {
  rawSize,
} from "../../src/components/Sources/RawDataLinks"
import { K } from "../../src/lib/queryKeys"
import { mount } from "./dom"

const client = () =>
  new QueryClient({
    defaultOptions: {
      queries: { staleTime: Number.POSITIVE_INFINITY, retry: false },
      mutations: { retry: false },
    },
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

describe("dati grezzi della fonte", () => {
  test("senza dati grezzi non mostra nulla", () => {
    const qc = client()
    qc.setQueryData([K.sourcesRaw, "p"], [])
    const view = mount(wrap(qc, <RawDataLinks profileId="p" sourceId="s1" />))
    expect(view.container.textContent).toBe("")
    view.unmount()
  })

  test("dimensione leggibile", () => {
    expect(rawSize(512)).toBe("1 KB")
    expect(rawSize(2048)).toBe("2 KB")
    expect(rawSize(3 * 1024 * 1024)).toBe("3,0 MB")
  })

  test("scarica JSON e HAR, poi cancella", async () => {
    const original = {
      downloadRawData: SourcesService.downloadRawData,
      deleteRawData: SourcesService.deleteRawData,
    }
    const createUrl = URL.createObjectURL
    URL.createObjectURL = () => "blob:finto"
    const asked: string[] = []
    SourcesService.downloadRawData = ((o: {
      query?: { fmt?: string }
      path: { source_id: string }
    }) => {
      asked.push(`${o.path.source_id}:${o.query?.fmt}`)
      return Promise.resolve({ data: new Blob(["{}"]) })
    }) as unknown as typeof original.downloadRawData
    SourcesService.deleteRawData = ((o: { path: { source_id: string } }) => {
      asked.push(`${o.path.source_id}:cancella`)
      return Promise.resolve({ data: { message: "ok" } })
    }) as unknown as typeof original.deleteRawData
    const qc = client()
    qc.setQueryData(
      [K.sourcesRaw, "p"],
      [{ source_id: "s1", saved_at: "2026-12-04T10:00:00Z", size: 2048 }],
    )
    const view = mount(wrap(qc, <RawDataLinks profileId="p" sourceId="s1" />))
    const text = view.container.textContent ?? ""
    try {
      expect(text).toContain("Dati grezzi")
      expect(text).toContain("2 KB")
      await act(async () => button(view.container, "Scarica JSON").click())
      await flush()
      await act(async () => button(view.container, "Scarica HAR").click())
      await flush()
      await act(async () => button(view.container, "Cancella").click())
      await flush()
    } finally {
      Object.assign(SourcesService, original) // prima dei controlli: niente finto negli altri test
      URL.createObjectURL = createUrl
      view.unmount()
    }
    expect(asked).toEqual(["s1:json", "s1:har", "s1:cancella"])
  })
})

describe("tetto delle pagine lette col browser", () => {
  test("si salva all'uscita dal campo e un errore rimette il valore", () => {
    const saved: number[] = []
    const view = mount(
      <RenderedPagesField
        value={10}
        disabled={false}
        onSave={(n, revert) => {
          saved.push(n)
          revert()
        }}
      />,
    )
    const input = view.container.querySelector("input") as HTMLInputElement
    const setter = Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(input),
      "value",
    )?.set
    act(() => {
      input.focus()
      setter?.call(input, "0")
      input.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }))
    })
    act(() => input.blur())
    expect(saved).toEqual([0])
    expect(input.value).toBe("10")
    expect(view.container.textContent).toContain("col browser")
    view.unmount()
  })
})
