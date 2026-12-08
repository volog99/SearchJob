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
import { useHandoffWarning } from "../../src/components/Tasks/useHandoffWarning"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

const real = { warning: toast.warning, dismiss: toast.dismiss }
let view: Awaited<ReturnType<typeof mountInRouter>> | undefined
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

function Probe({ running }: { running: TaskOut[] }) {
  useHandoffWarning(running)
  return null
}

const show = async (running: TaskOut[]) => {
  if (view) await view.rerender(<Probe running={running} />)
  else view = await mountInRouter(<Probe running={running} />)
  await flush()
}

const WAITING = "Aspetto il tuo controllo su it.trustpilot.com"

describe("avviso del CAPTCHA in tutta l'app", () => {
  test("un solo avviso che resta, tolto quando il lavoro va avanti", async () => {
    await show([task(WAITING)])
    await show([task(WAITING)]) // la rilettura dopo non lo ripete
    expect(shown).toHaveLength(1)
    expect(shown[0].message).toContain("Trustpilot chiede un controllo")
    expect(shown[0].message).toContain("3 minuti")
    expect(shown[0].duration).toBe(Number.POSITIVE_INFINITY)
    expect(gone).toEqual([])
    await show([task("Continuo la lettura di it.trustpilot.com")])
    expect(gone).toEqual([shown[0].id])
  })

  test("sparisce anche quando il lavoro finisce", async () => {
    await show([task(WAITING)])
    await show([])
    expect(gone).toEqual([shown[0].id])
  })

  test("nessun avviso per altre fasi o altri lavori", async () => {
    await show([task(null)])
    await show([
      task("Aspetto il tuo controllo sui siti che bloccano la lettura"),
    ])
    await show([task(WAITING, "jobs.search")])
    expect(shown).toEqual([])
  })
})
