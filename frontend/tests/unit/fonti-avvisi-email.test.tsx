// Guida in 3 passi per gli avvisi email (C34, R9c): elenco dei portali dal codice, indirizzo vero, posta non collegata.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"

import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let Guide: typeof import("../../src/components/Sources/EmailAlertGuide").default

beforeAll(async () => {
  registerDom()
  Guide = (await import("../../src/components/Sources/EmailAlertGuide")).default
})
afterAll(unregisterDom)

const button = (root: Element) =>
  root.querySelector("button[aria-expanded]") as HTMLButtonElement

describe("guida avvisi email", () => {
  test("nomina i portali riconosciuti e la fonte vera", async () => {
    const m = await mountInRouter(<Guide address={null} />)
    const text = m.container.textContent ?? ""
    for (const n of ["LinkedIn", "Indeed", "Subito", "Jobrapido", "Randstad"])
      expect(text).toContain(n)
    expect(text).toContain("LinkedIn via email")
    expect(m.container.querySelector("ol")).toBeNull()
    m.unmount()
  })

  test("«Come si attiva» apre i tre passi con l'indirizzo della posta collegata", async () => {
    const m = await mountInRouter(<Guide address="marco@posta.esempio" />)
    const b = button(m.container)
    expect(b.getAttribute("aria-expanded")).toBe("false")
    b.click()
    await flush()
    expect(b.getAttribute("aria-expanded")).toBe("true")
    expect(b.textContent).toBe("Nascondi")
    expect(m.container.querySelectorAll("ol > li").length).toBe(3)
    expect(m.container.textContent).toContain("marco@posta.esempio")
    expect(m.container.textContent).not.toContain("Prima collega la posta")
    m.unmount()
  })

  test("senza posta collegata il passo 2 lo dice e rinvia a Collegamenti", async () => {
    const m = await mountInRouter(<Guide address={null} />)
    button(m.container).click()
    await flush()
    const step = m.container.querySelectorAll("ol > li")[1]
    expect(step.textContent).toContain("Prima collega la posta")
    expect(step.querySelector("a")?.getAttribute("href")).toContain(
      "/collegamenti",
    )
    m.unmount()
  })
})
