// Il controllo «non sono un robot» dell'indagine si annuncia in tutta l'app, anche senza il dettaglio aperto:
// lo dice l'attività in corso (`inquiry.run`), non la pagina dell'annuncio.
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  test,
} from "bun:test"
import { toast } from "sonner"

import type { TaskOut } from "../../src/client"
import {
  useHandoffWarning,
  useShownInPage,
} from "../../src/components/Tasks/useHandoffWarning"
import { mount, registerDom, unregisterDom } from "./dom"

const real = { warning: toast.warning, dismiss: toast.dismiss }
// radice propria, non `mountInRouter`: il suo nodo corrente è condiviso con gli alberi lasciati montati da altri file
let view: ReturnType<typeof mount> | undefined
let shown: { message: string; id?: unknown; duration?: number }[] = []
let gone: unknown[] = []

beforeAll(() => {
  registerDom()
  toast.warning = ((message: string, o: { id?: unknown; duration?: number }) =>
    shown.push({ message, ...o })) as never
  toast.dismiss = ((id: unknown) => gone.push(id)) as never
})
afterAll(() => {
  Object.assign(toast, real)
  unregisterDom()
})
afterEach(() => {
  view?.unmount()
  view = undefined
  shown = []
  gone = []
})

const task = (detail: string | null, kind = "inquiry.run"): TaskOut =>
  ({ id: "t1", kind, status: "running", detail }) as TaskOut

function Probe({ running, inPage }: { running: TaskOut[]; inPage?: string }) {
  useShownInPage(inPage)
  useHandoffWarning(running)
  return null
}

const show = (running: TaskOut[], inPage?: string) => {
  const node = <Probe running={running} inPage={inPage} />
  if (view) view.rerender(node)
  else view = mount(node)
}

const WAITING = "Aspetto il tuo controllo su it.trustpilot.com"

describe("avviso del CAPTCHA in tutta l'app", () => {
  test("un solo avviso che resta, tolto quando il lavoro va avanti", () => {
    show([task(WAITING)])
    show([task(WAITING)]) // la rilettura dopo non lo ripete
    expect(shown).toHaveLength(1)
    expect(shown[0].message).toContain("Trustpilot chiede un controllo")
    expect(shown[0].message).toContain("3 minuti")
    expect(shown[0].duration).toBe(Number.POSITIVE_INFINITY)
    expect(gone).toEqual([])
    show([task("Continuo la lettura di it.trustpilot.com")])
    expect(gone).toEqual([shown[0].id])
  })

  test("sparisce anche quando il lavoro finisce", () => {
    show([task(WAITING)])
    show([])
    expect(gone).toEqual([shown[0].id])
  })

  test("con l'avviso già nella finestra dell'indagine non se ne aggiunge un altro", () => {
    show([task(WAITING)])
    show([task(WAITING)], "it.trustpilot.com") // si apre il dettaglio
    expect(gone).toEqual([shown[0].id])
    show([task(WAITING)]) // chiuso: l'avviso torna
    expect(shown).toHaveLength(2)
  })

  test("nessun avviso per altre fasi o altri lavori", () => {
    show([task(null)])
    show([task("Aspetto il tuo controllo sui siti che bloccano la lettura")])
    show([task(WAITING, "jobs.search")])
    expect(shown).toEqual([])
  })
})
