// Pagina di accesso (grafica M4): errore in italiano in linea e pulsante in attesa.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let LoginForm: typeof import("../../src/components/Auth/LoginForm").default

beforeAll(async () => {
  registerDom()
  LoginForm = (await import("../../src/components/Auth/LoginForm")).default
})
afterAll(unregisterDom)

describe("modulo di accesso", () => {
  test("errore del server: messaggio in italiano in un avviso", async () => {
    const m = await mountInRouter(
      <LoginForm
        pending={false}
        error="Email o password errati"
        onSubmit={() => {}}
      />,
    )
    const alert = m.container.querySelector("[role=alert]")
    expect(alert?.textContent).toContain("Email o password errati")
    m.unmount()
  })

  test("senza errore: nessun avviso; in attesa: «Accedo…» e aria-busy", async () => {
    const m = await mountInRouter(
      <LoginForm pending={false} onSubmit={() => {}} />,
    )
    expect(m.container.querySelector("[role=alert]")).toBeNull()
    await m.rerender(<LoginForm pending onSubmit={() => {}} />)
    const button = m.container.querySelector<HTMLButtonElement>(
      "button[type=submit]",
    )
    expect(button?.getAttribute("aria-busy")).toBe("true")
    expect(button?.disabled).toBe(true)
    expect(button?.textContent).toContain("Accedo…")
    m.unmount()
  })
})
