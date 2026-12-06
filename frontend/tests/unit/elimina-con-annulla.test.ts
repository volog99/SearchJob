// F35: elimina con Annulla. La cancellazione vera parte solo a fine attesa; Annulla la ferma; un 404 non è un errore.
import { describe, expect, test } from "bun:test"

import {
  flushOnPageHide,
  isPendingDelete,
  scheduleDelete,
} from "../../src/lib/pendingDelete"

type Action = { label: string; onClick: () => void }
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))

function setup(id: string, run: () => Promise<unknown>, delay = 30) {
  const seen: { title: string; action: Action }[] = []
  const settled: string[] = []
  const errors: unknown[] = []
  scheduleDelete({
    id,
    title: "Documento eliminato",
    run,
    delay,
    notify: (title, opts) => seen.push({ title, action: opts.action }),
    onSettled: () => settled.push("riletto"),
    onError: (e) => errors.push(e),
  })
  return { seen, settled, errors }
}

describe("elimina con Annulla", () => {
  test("a fine attesa cancella; prima l'elemento è solo nascosto", async () => {
    let calls = 0
    const t = setup("a", async () => {
      calls++
    })
    expect(isPendingDelete("a")).toBe(true)
    expect(calls).toBe(0)
    expect(t.seen[0].action.label).toBe("Annulla")
    await wait(80)
    expect(calls).toBe(1)
    expect(isPendingDelete("a")).toBe(false)
    expect(t.settled).toEqual(["riletto"])
  })

  test("Annulla prima della scadenza: niente cancellazione, l'elemento torna", async () => {
    let calls = 0
    const t = setup("b", async () => {
      calls++
    })
    t.seen[0].action.onClick()
    expect(isPendingDelete("b")).toBe(false)
    await wait(80)
    expect(calls).toBe(0)
    expect(t.settled).toEqual(["riletto"])
  })

  test("un secondo clic non fa partire due cancellazioni", async () => {
    let calls = 0
    const run = async () => {
      calls++
    }
    setup("c", run)
    const again = setup("c", run)
    expect(again.seen).toHaveLength(0)
    await wait(80)
    expect(calls).toBe(1)
  })

  test("errore vero: l'elemento torna e l'errore si mostra; 404: silenzio", async () => {
    const bad = setup("d", async () => {
      throw new Error("rete")
    })
    const gone = setup("e", async () => {
      throw { response: { status: 404 } }
    })
    await wait(80)
    expect(bad.errors).toHaveLength(1)
    expect(isPendingDelete("d")).toBe(false)
    expect(gone.errors).toHaveLength(0)
    expect(gone.settled).toEqual(["riletto"])
  })
})

describe("elimina con Annulla: dopo la partenza e alla chiusura della pagina", () => {
  test("Annulla dopo che la cancellazione è partita non fa tornare l'elemento", async () => {
    let finish: () => void = () => {}
    const dismissed: string[] = []
    const settled: string[] = []
    let action: Action | undefined
    scheduleDelete({
      id: "f",
      title: "Documento eliminato",
      run: () => new Promise<void>((r) => (finish = r)),
      delay: 20,
      notify: (_t, opts) => {
        action = opts.action
      },
      dismissNotice: (id) => dismissed.push(id),
      onSettled: () => settled.push("riletto"),
    })
    await wait(60)
    expect(dismissed).toEqual(["elimina-f"]) // il messaggio sparisce quando la cancellazione parte
    action?.onClick() // Annulla troppo tardi: ignorato
    expect(isPendingDelete("f")).toBe(true)
    expect(settled).toEqual([])
    finish()
    await wait(20)
    expect(isPendingDelete("f")).toBe(false)
    expect(settled).toEqual(["riletto"])
  })

  test("pagina chiusa: la richiesta parte con keepalive e Annulla non la ferma", async () => {
    const calls: { url: string; init: RequestInit }[] = []
    let action: Action | undefined
    scheduleDelete({
      id: "g",
      title: "Documento eliminato",
      run: async () => {},
      delay: 5000,
      notify: (_t, opts) => {
        action = opts.action
      },
      dismissNotice: () => {},
      keepalive: { url: "/api/v1/documents/g?keep_data=true" },
      fetcher: (async (url: string, init: RequestInit) => {
        calls.push({ url, init })
        return new Response(null, { status: 204 })
      }) as unknown as typeof fetch,
    })
    flushOnPageHide()
    expect(calls).toHaveLength(1)
    expect(calls[0].url).toContain("/api/v1/documents/g?keep_data=true")
    expect(calls[0].init.keepalive).toBe(true)
    expect(calls[0].init.method).toBe("DELETE")
    action?.onClick()
    expect(isPendingDelete("g")).toBe(true) // già partita: Annulla non la ferma
    flushOnPageHide()
    expect(calls).toHaveLength(1) // una sola richiesta
    await wait(10)
    expect(isPendingDelete("g")).toBe(false)
  })
})
