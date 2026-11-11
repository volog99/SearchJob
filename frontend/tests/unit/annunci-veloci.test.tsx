// Elenco annunci veloce (T4, P6): righe memoizzate con un gestore stabile, rendering fuori schermo rimandato.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import type { JobWithMatch } from "../../src/client"
import JobRow from "../../src/components/Jobs/JobRow"
import { mount, registerDom, unregisterDom } from "./dom"

const item = {
  job: { id: "j1", data: { title: "Magazziniere" } },
  match: { score: 80 },
} as unknown as JobWithMatch

describe("JobRow", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("è memoizzata", () => {
    expect((JobRow as unknown as { $$typeof: symbol }).$$typeof).toBe(
      Symbol.for("react.memo"),
    )
  })

  test("il clic passa l'id dell'annuncio", () => {
    let got = ""
    const view = mount(
      <ul>
        <JobRow
          item={item}
          threshold={60}
          selected={false}
          onSelect={(id) => (got = id)}
        />
      </ul>,
    )
    view.container.querySelector("button")?.click()
    expect(got).toBe("j1")
    view.unmount()
  })

  test("la riga rimanda il disegno quando è fuori schermo", () => {
    const view = mount(
      <ul>
        <JobRow
          item={item}
          threshold={60}
          selected={false}
          onSelect={() => {}}
        />
      </ul>,
    )
    const li = view.container.querySelector("li")
    expect(li?.className.includes("[content-visibility:auto]")).toBe(true)
    view.unmount()
  })
})
