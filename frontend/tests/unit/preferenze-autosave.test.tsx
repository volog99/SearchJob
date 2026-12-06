// Preferenze con salvataggio automatico (piano M6): «Salvataggio…», «Salvato alle …»,
// errore con «Riprova», «Annulla modifiche» e il caso con valori vuoti.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { act } from "react"

import PrefsActions from "../../src/components/Preferences/PrefsActions"
import usePrefsDraft from "../../src/components/Preferences/usePrefsDraft"
import { resetSaveStatus } from "../../src/hooks/useSaveStatus"
import { fakeClock, mount, registerDom, unregisterDom } from "./dom"

type Prefs = { roles_wanted?: string[]; salary_min?: number | null }

const SRC = join(import.meta.dir, "../../src")
const source = (p: string) => readFileSync(join(SRC, p), "utf8")

let api: ReturnType<typeof usePrefsDraft<Prefs>> | undefined
function Probe({
  initial,
  save,
}: {
  initial: Prefs
  save: (p: Prefs) => Promise<unknown>
}) {
  api = usePrefsDraft({ initial, save, delay: 800 })
  return (
    <PrefsActions
      state={api.state}
      dirty={api.dirty}
      blocked={api.blocked}
      onRetry={api.retry}
      onDiscard={api.discard}
      onReset={() => undefined}
    />
  )
}

describe("Preferenze: bozza con salvataggio automatico", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("salva 800 ms dopo la modifica e mostra «Salvato alle …»", async () => {
    resetSaveStatus()
    const clock = fakeClock()
    try {
      const saved: Prefs[] = []
      const view = mount(
        <Probe
          initial={{ roles_wanted: [] }}
          save={async (p) => {
            saved.push(p)
          }}
        />,
      )
      act(() => api?.set({ roles_wanted: ["Magazziniere"] }))
      expect(view.container.textContent).toContain("Salvataggio…")
      expect(saved).toHaveLength(0)
      await act(async () => {
        clock.advance(800)
      })
      expect(saved).toEqual([{ roles_wanted: ["Magazziniere"] }])
      expect(view.container.textContent).toMatch(/Salvato alle \d\d:\d\d/)
      view.unmount()
    } finally {
      clock.restore()
    }
  })

  test("errore: «Non salvato · Riprova» e il pulsante rimanda la stessa bozza", async () => {
    resetSaveStatus()
    const clock = fakeClock()
    try {
      let calls = 0
      const view = mount(
        <Probe
          initial={{}}
          save={async () => {
            calls++
            if (calls === 1) throw new Error("rete")
          }}
        />,
      )
      act(() => api?.set({ salary_min: 1200 }))
      await act(async () => {
        clock.advance(800)
      })
      expect(view.container.textContent).toContain("Non salvato")
      const retry = [...view.container.querySelectorAll("button")].find(
        (b) => b.textContent === "Riprova",
      )
      expect(retry).toBeDefined()
      await act(async () => {
        retry?.click()
        clock.advance(800)
      })
      expect(calls).toBe(2)
      expect(view.container.textContent).toMatch(/Salvato alle/)
      view.unmount()
    } finally {
      clock.restore()
    }
  })

  test("«Annulla modifiche» torna ai valori salvati senza chiamare il server", async () => {
    resetSaveStatus()
    const clock = fakeClock()
    try {
      let calls = 0
      const view = mount(
        <Probe
          initial={{ salary_min: 1000 }}
          save={async () => {
            calls++
          }}
        />,
      )
      const discard = () =>
        [...view.container.querySelectorAll("button")].find(
          (b) => b.textContent === "Annulla modifiche",
        ) as HTMLButtonElement
      expect(discard().disabled).toBe(true) // niente da annullare
      act(() => api?.set({ salary_min: 1500 }))
      expect(api?.dirty).toBe(true)
      expect(discard().disabled).toBe(false)
      act(() => discard().click())
      expect(api?.prefs).toEqual({ salary_min: 1000 })
      expect(api?.dirty).toBe(false)
      await act(async () => {
        clock.advance(2000)
      })
      expect(calls).toBe(0)
      expect(view.container.textContent).not.toContain("Salvataggio…")
      view.unmount()
    } finally {
      clock.restore()
    }
  })

  test("valori vuoti: si salvano come tali e non rompono nulla", async () => {
    resetSaveStatus()
    const clock = fakeClock()
    try {
      const saved: Prefs[] = []
      const view = mount(
        <Probe
          initial={{ roles_wanted: ["A"], salary_min: 900 }}
          save={async (p) => {
            saved.push(p)
          }}
        />,
      )
      act(() => api?.set({ roles_wanted: [], salary_min: null }))
      await act(async () => {
        clock.advance(800)
      })
      expect(saved).toEqual([{ roles_wanted: [], salary_min: null }])
      act(() => api?.set({}))
      expect(api?.dirty).toBe(false) // stessa bozza di prima: niente da annullare
      view.unmount()
    } finally {
      clock.restore()
    }
  })

  test("se il campo è bloccato (minimo oltre il massimo) non salva", () => {
    resetSaveStatus()
    const clock = fakeClock()
    try {
      let calls = 0
      const view = mount(
        <Probe
          initial={{}}
          save={async () => {
            calls++
          }}
        />,
      )
      act(() => api?.set({ salary_min: 3000 }, { blocked: true }))
      clock.advance(800)
      expect(calls).toBe(0)
      expect(view.container.textContent).toContain("Non salvato: correggi")
      view.unmount()
    } finally {
      clock.restore()
    }
  })
})

describe("Preferenze: pagina", () => {
  const page = source("routes/_layout/preferenze.tsx")
  test("due colonne dal prototipo (R7), azioni condivise, nessun «Salva»", () => {
    expect(page).toContain("xl:grid-cols-2")
    expect(page).not.toContain("max-w-[760px]")
    expect(page).not.toContain("max-w-4xl")
    expect(page).toContain("<PrefsActions")
    expect(page).toContain("usePrefsDraft")
    expect(page).not.toMatch(/>\s*Salva\s*</)
  })
  test("i campi numerici hanno larghezza fissa, non elastica", () => {
    // retribuzione e luogo sono in una sezione a parte da S5 (pagina divisa)
    const salary = source("components/Preferences/SalaryPlaceSection.tsx")
    expect(page).not.toContain("min-w-24 flex-1")
    expect(salary).not.toContain("min-w-24 flex-1")
    expect(salary).toMatch(/id="smin"[\s\S]{0,400}className="[^"]*w-(28|32|36)/)
  })
  test("«Azzera tutto» è un'azione discreta (ghost) e «Annulla modifiche» secondaria", () => {
    const actions = source("components/Preferences/PrefsActions.tsx")
    expect(actions).toMatch(/variant="ghost"[\s\S]{0,300}Azzera tutto/)
    expect(actions).toMatch(/variant="secondary"[\s\S]{0,300}Annulla modifiche/)
  })
})
