import { afterAll, beforeEach, expect, spyOn, test } from "bun:test"
import { AxiosError, type AxiosResponse } from "axios"

import { onQueryError } from "@/lib/apiErrors"
import { autoLoginAllowed, noteRejected } from "@/lib/sessionRejected"

const home = window.location.href
const setUrl = (url: string) =>
  (
    window as unknown as { happyDOM: { setURL: (u: string) => void } }
  ).happyDOM.setURL(url)

beforeEach(() => sessionStorage.clear())
afterAll(() => {
  sessionStorage.clear()
  setUrl(home)
})

test("sessione scaduta una volta: l'accesso automatico la rinnova", () => {
  noteRejected(1_000_000)
  expect(autoLoginAllowed(1_000_100)).toBe(true)
})

test("rifiutata di nuovo subito dopo: niente accesso automatico, fino a un minuto", () => {
  noteRejected(1_000_000)
  noteRejected(1_003_000)
  expect(autoLoginAllowed(1_003_100)).toBe(false)
  expect(autoLoginAllowed(1_063_001)).toBe(true)
})

test("due scadenze lontane non sono un ciclo", () => {
  noteRejected(1_000_000)
  noteRejected(2_000_000)
  expect(autoLoginAllowed(2_000_100)).toBe(true)
})

test("più 401 nella stessa pagina contano una volta; se l'uscita è annullata, il 401 dopo riporta al login", () => {
  const timer = spyOn(globalThis, "setTimeout")
  const reject = () => {
    setUrl("http://localhost/annunci") // la navigazione non è ancora avvenuta
    const response = { status: 401 } as AxiosResponse
    const error = new AxiosError("401", "401", undefined, null, response)
    onQueryError(error, {} as Parameters<typeof onQueryError>[1])
    return window.location.pathname
  }
  expect(reject()).toBe("/login")
  expect(reject()).toBe("/annunci") // l'uscita è già partita
  expect(autoLoginAllowed()).toBe(true)
  // l'utente ha annullato: la pagina è ancora lì quando scade l'attesa
  ;(timer.mock.calls[0][0] as () => void)()
  expect(reject()).toBe("/login")
  expect(autoLoginAllowed()).toBe(true) // è sempre lo stesso rifiuto
  timer.mockRestore()
})
