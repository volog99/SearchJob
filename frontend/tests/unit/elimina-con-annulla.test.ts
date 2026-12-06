// F35: elimina con Annulla. La cancellazione vera parte solo a fine attesa; Annulla la ferma; un 404 non è un errore.
import { describe, expect, test } from "bun:test"

import { isPendingDelete, scheduleDelete } from "../../src/lib/pendingDelete"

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
