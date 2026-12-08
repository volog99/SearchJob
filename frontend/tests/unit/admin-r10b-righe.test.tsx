// R10(b): la riga aperta resta la stessa quando una rilettura aggiunge un utente sopra.
import { afterAll, beforeAll, expect, test } from "bun:test"
import { useState } from "react"

import { mount, registerDom, unregisterDom } from "./dom"

let Table: typeof import("../../src/components/Common/DataTable").DataTable
beforeAll(async () => {
  registerDom()
  Table = (await import("../../src/components/Common/DataTable")).DataTable
})
afterAll(unregisterDom)

let born = 0
function Below() {
  const [n] = useState(() => ++born)
  return <p>riga aperta {n}</p>
}

test("una riga nuova in cima non ricrea il contenuto aperto sotto un'altra", () => {
  const table = (data: { id: string }[]) => (
    <Table<{ id: string }>
      columns={[{ id: "id", cell: ({ row }) => row.original.id }]}
      data={data}
      rowId={(r) => r.id}
      below={(r) => (r.id === "anna" ? <Below /> : null)}
    />
  )
  const m = mount(table([{ id: "anna" }]))
  m.rerender(table([{ id: "nuovo" }, { id: "anna" }]))
  expect(m.container.textContent).toContain("riga aperta 1")
  m.unmount()
})
