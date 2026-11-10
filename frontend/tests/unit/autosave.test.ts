// Salvataggio automatico della bozza (regole 62–63): uno alla volta, «Salvato» solo dopo il server.
import { describe, expect, test } from "bun:test"

import { createAutosaver, type SaveState } from "../../src/hooks/autosave"

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))

function setup(save: (v: string) => Promise<unknown>) {
  const states: SaveState[] = []
  const saver = createAutosaver(save, (s) => states.push(s), 20)
  return { saver, states }
}

describe("createAutosaver", () => {
  test("attende la pausa e salva solo l'ultimo testo", async () => {
    const sent: string[] = []
    const { saver, states } = setup(async (v) => {
      sent.push(v)
    })
    saver.change("Bu")
    saver.change("Buongiorno")
    expect(states.at(-1)).toBe("saving") // subito «Salvataggio…»
    expect(sent).toEqual([])
    await wait(50)
    expect(sent).toEqual(["Buongiorno"])
    expect(states.at(-1)).toBe("saved")
  })

  test("«Salvato» solo dopo la risposta del server", async () => {
    let done: () => void = () => undefined
    const { saver, states } = setup(
      () =>
        new Promise<void>((r) => {
          done = r
        }),
    )
    saver.change("testo")
    saver.flush()
    await wait(5)
    expect(states.at(-1)).toBe("saving")
    done()
    await wait(5)
    expect(states.at(-1)).toBe("saved")
  })

  test("uno alla volta: ciò che si scrive durante il salvataggio parte dopo", async () => {
    const sent: string[] = []
    let release: () => void = () => undefined
    const { saver, states } = setup(async (v) => {
      sent.push(v)
      if (sent.length === 1)
        await new Promise<void>((r) => {
          release = r
        })
    })
    saver.change("uno")
    saver.flush()
    saver.change("uno due")
    saver.flush() // in corso: non parte un secondo salvataggio insieme
    await wait(5)
    expect(sent).toEqual(["uno"])
    release()
    await wait(5)
    expect(sent).toEqual(["uno", "uno due"])
    expect(states.at(-1)).toBe("saved")
  })

  test("flush invia subito ciò che è in attesa, e niente se non c'è nulla", async () => {
    const sent: string[] = []
    const { saver } = setup(async (v) => {
      sent.push(v)
    })
    saver.flush()
    saver.change("alla chiusura")
    saver.flush()
    await wait(5)
    expect(sent).toEqual(["alla chiusura"])
    await wait(40) // il timer non lo rimanda una seconda volta
    expect(sent).toEqual(["alla chiusura"])
  })

  test("errore: stato «error», il testo resta in attesa e si riprova", async () => {
    const sent: string[] = []
    let fail = true
    const { saver, states } = setup(async (v) => {
      sent.push(v)
      if (fail) throw new Error("rete giù")
    })
    saver.change("da salvare")
    saver.flush()
    await wait(5)
    expect(states.at(-1)).toBe("error")
    fail = false
    saver.flush()
    await wait(5)
    expect(sent).toEqual(["da salvare", "da salvare"])
    expect(states.at(-1)).toBe("saved")
  })

  test("testo vuoto: si salva anche quello", async () => {
    const sent: string[] = []
    const { saver } = setup(async (v) => {
      sent.push(v)
    })
    saver.change("")
    saver.flush()
    await wait(5)
    expect(sent).toEqual([""])
  })
})
