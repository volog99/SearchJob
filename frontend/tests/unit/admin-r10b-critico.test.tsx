// R10(b), voci del critico: password lasciata a metà, caselle mentre salva, utente in cancellazione, nome del ruolo.
import { afterAll, beforeAll, expect, spyOn, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, type ReactNode } from "react"

import { UsersService } from "../../src/client"
import { visibleUsers } from "../../src/components/Admin/adminText"
import { mount, registerDom, unregisterDom } from "./dom"

let Row: typeof import("../../src/components/Admin/EditUserRow").default
let Card: typeof import("../../src/components/AgentErrors/AgentErrorCard").default
beforeAll(async () => {
  registerDom()
  Row = (await import("../../src/components/Admin/EditUserRow")).default
  Card = (await import("../../src/components/AgentErrors/AgentErrorCard"))
    .default
})
afterAll(unregisterDom)

const user = {
  id: "u1",
  email: "anna@finta.example",
  full_name: null,
  is_superuser: false,
  is_active: true,
}
const withClient = (node: ReactNode) =>
  mount(
    <QueryClientProvider client={new QueryClient()}>
      {node}
    </QueryClientProvider>,
  )
const button = (root: HTMLElement, text: string) =>
  [...root.querySelectorAll("button")].find((b) => b.textContent === text)
// happy-dom non fa partire `onChange` di React: si chiama quello del campo
function type(input: HTMLInputElement, value: string) {
  const key = Object.keys(input).find((k) => k.startsWith("__reactProps"))
  const props = (input as never as Record<string, unknown>)[key as string] as {
    onChange: (e: unknown) => void
  }
  act(() => props.onChange({ target: { value } }))
}

test("password senza conferma: «Fine» lo dice e non chiude", () => {
  let closed = 0
  const m = withClient(
    <Row user={user} self={false} onClose={() => closed++} />,
  )
  const password = m.container.querySelector<HTMLInputElement>(
    "#utente-u1-password",
  )
  type(password as HTMLInputElement, "segretissima")
  act(() => button(m.container, "Fine")?.click())
  expect(closed).toBe(0)
  expect(m.container.textContent).toContain("Ripeti la password per cambiarla")
  type(password as HTMLInputElement, "")
  act(() => button(m.container, "Fine")?.click())
  expect(closed).toBe(1)
  m.unmount()
})

test("le caselle restano cliccabili mentre salva e le modifiche si accodano", async () => {
  const done: (() => void)[] = []
  const save = spyOn(UsersService, "updateUser").mockImplementation(
    () =>
      new Promise((resolve) => {
        done.push(() => resolve({} as never))
      }) as never,
  )
  const m = withClient(<Row user={user} self={false} onClose={() => {}} />)
  const boxes = () => [
    ...m.container.querySelectorAll<HTMLButtonElement>("[role=checkbox]"),
  ]
  const tick = () => act(() => new Promise((r) => setTimeout(r, 0)))
  act(() => boxes()[0].click())
  await tick()
  expect(boxes()[1].disabled).toBe(false)
  act(() => boxes()[1].click())
  await tick()
  expect(save.mock.calls.length).toBe(1) // la seconda aspetta la prima
  done[0]()
  await tick()
  await tick()
  expect(save.mock.calls.length).toBe(2)
  m.unmount()
  save.mockRestore()
})

test("un utente in attesa di cancellazione non si conta", () => {
  expect(visibleUsers([user], new Set(["u1"]))).toEqual([])
  expect(visibleUsers([user], new Set())).toEqual([user])
})

test("l'errore mostra il nome del ruolo, mai la chiave", () => {
  const error = {
    id: "e1",
    role: "valutatore_lotto",
    kind_label: "Risposta non valida",
    severity: "media",
    status: "aperto",
    samples: [],
    count: 1,
    last_at: "2026-12-07T10:00:00",
    solution: "Rispondi in JSON.",
    propose_tokens: 100,
  }
  const m = withClient(
    <Card
      error={error as never}
      admin={false}
      profileId="p"
      roles={[{ role: "valutatore_lotto", label: "Valutatore a lotti" }]}
    />,
  )
  expect(m.container.textContent).toContain("Valutatore a lotti ·")
  expect(m.container.textContent).toContain("Regola per «Valutatore a lotti»")
  expect(m.container.textContent).not.toContain("valutatore_lotto")
  m.unmount()
})
