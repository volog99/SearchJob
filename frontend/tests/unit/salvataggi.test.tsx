// F2, F3, F13: i salvataggi non perdono testo scritto durante un salvataggio o una rilettura.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { act } from "react"

import usePrefsDraft from "../../src/components/Preferences/usePrefsDraft"
import { createRevision, keepDraft } from "../../src/lib/drafts"
import { mount, registerDom, unregisterDom } from "./dom"

const SRC = join(import.meta.dir, "../../src")
const source = (p: string) => readFileSync(join(SRC, p), "utf8")

type Prefs = { roles_wanted?: string[] }
let api: ReturnType<typeof usePrefsDraft<Prefs>> | undefined
function Probe({ initial }: { initial: Prefs }) {
  api = usePrefsDraft({ initial, save: async () => undefined, delay: 60_000 })
  return null
}

describe("revisione del CV (F2)", () => {
  test("una modifica fatta durante il salvataggio resta da salvare", () => {
    const rev = createRevision()
    rev.touch()
    const saving = rev.begin()
    rev.touch() // si scrive mentre il server salva
    rev.done(saving)
    expect(rev.dirty()).toBe(true)
    rev.done(rev.begin())
    expect(rev.dirty()).toBe(false)
  })

  test("senza modifiche non c'è nulla da salvare; una conferma vecchia non torna indietro", () => {
    const rev = createRevision()
    expect(rev.dirty()).toBe(false)
    rev.touch()
    rev.touch()
    rev.done(2)
    rev.done(1)
    expect(rev.dirty()).toBe(false)
  })

  test("la pagina del CV usa la revisione, non un semplice «dirty»", () => {
    const cv = source("routes/_layout/cv.tsx")
    expect(cv.includes("createRevision")).toBe(true)
    expect(cv.includes("setDirty(false)")).toBe(false)
  })
})

describe("bozza contro rilettura (F3, F13)", () => {
  test("keepDraft: bozza pulita segue il server, bozza modificata resta", () => {
    expect(keepDraft("vecchio", "vecchio", "nuovo")).toBe("nuovo")
    expect(keepDraft("mio testo", "vecchio", "nuovo")).toBe("mio testo")
    expect(keepDraft("", "", "")).toBe("")
  })

  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("Preferenze: una rilettura non cancella il testo non salvato", () => {
    const view = mount(<Probe initial={{ roles_wanted: [] }} />)
    act(() => api?.set({ roles_wanted: ["Magazziniere"] }))
    view.rerender(<Probe initial={{ roles_wanted: ["Cuoco"] }} />)
    expect(api?.prefs.roles_wanted).toEqual(["Magazziniere"])
    view.unmount()
  })

  test("Preferenze: con la bozza pulita la rilettura aggiorna i valori", () => {
    const view = mount(<Probe initial={{}} />)
    view.rerender(<Probe initial={{ roles_wanted: ["Cuoco"] }} />)
    expect(api?.prefs.roles_wanted).toEqual(["Cuoco"])
    expect(api?.dirty).toBe(false)
    view.unmount()
  })

  test("lettera: il testo si sincronizza solo se non modificato", () => {
    expect(
      source("components/Profile/ProfileLetter.tsx").includes("keepDraft("),
    ).toBe(true)
  })

  test("appunti: un errore di lettura mostra un messaggio con «Riprova»", () => {
    expect(source("components/Notes/useNoteSync.ts").includes(".catch(")).toBe(
      true,
    )
    const panel = source("components/Notes/NotesPanel.tsx")
    expect(panel.includes("sync.loadError")).toBe(true)
    expect(
      /\[profileId, save, attempt\]/.test(
        source("components/Notes/useNoteSync.ts"),
      ),
    ).toBe(true)
    expect(panel.includes("Non riesco a leggere gli appunti")).toBe(true)
  })
})
