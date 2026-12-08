// R10(b): il salvataggio partito dalla riga di modifica non perde l'errore se la riga si chiude prima.
import { afterAll, beforeAll, expect, spyOn, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act } from "react"
import { toast } from "sonner"

import { UsersService } from "../../src/client"
import { mount, registerDom, unregisterDom } from "./dom"

let Row: typeof import("../../src/components/Admin/EditUserRow").default
beforeAll(async () => {
  registerDom()
  Row = (await import("../../src/components/Admin/EditUserRow")).default
})
afterAll(unregisterDom)

test("riga chiusa mentre salva: l'errore arriva in un avviso", async () => {
  let fail: (e: Error) => void = () => {}
  const save = spyOn(UsersService, "updateUser").mockImplementation(
    () =>
      new Promise((_, reject) => {
        fail = reject
      }) as never,
  )
  const shown = spyOn(toast, "error").mockImplementation(() => 0)
  const user = {
    id: "u1",
    email: "anna@finta.example",
    full_name: null,
    is_superuser: false,
    is_active: true,
  }
  const m = mount(
    <QueryClientProvider client={new QueryClient()}>
      <Row user={user} self={false} onClose={() => {}} />
    </QueryClientProvider>,
  )
  await act(async () => {
    m.container.querySelector<HTMLButtonElement>("[role=checkbox]")?.click()
  })
  expect(save.mock.calls.length).toBe(1)
  m.unmount()
  await act(async () => {
    fail(new Error("no"))
    await new Promise((r) => setTimeout(r, 0))
  })
  expect(shown.mock.calls.length).toBe(1)
  save.mockRestore()
  shown.mockRestore()
})
