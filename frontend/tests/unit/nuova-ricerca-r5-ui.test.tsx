// R5: «Ricerca rimandata» con «Parti ora», comandi di ferma e rimando, chip dei filtri attivi, elenco delle fonti
// lette e righe con tragitto e fonte. Profilo e filtri vuoti non rompono nulla.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let SearchStatus: typeof import("../../src/components/Jobs/SearchStatus").default
let isPostponed: typeof import("../../src/components/Jobs/useSearchRun").isPostponed
let ActiveFilterChips: typeof import("../../src/components/Jobs/JobFilterBar").ActiveFilterChips
let EventList: typeof import("../../src/components/Jobs/NewSearch/SearchEvents").EventList

beforeAll(async () => {
  registerDom()
  SearchStatus = (await import("../../src/components/Jobs/SearchStatus"))
    .default
  isPostponed = (await import("../../src/components/Jobs/useSearchRun"))
    .isPostponed
  ActiveFilterChips = (await import("../../src/components/Jobs/JobFilterBar"))
    .ActiveFilterChips
  EventList = (await import("../../src/components/Jobs/NewSearch/SearchEvents"))
    .EventList
})
afterAll(unregisterDom)

const inAnHour = () => new Date(Date.now() + 3_600_000).toISOString()
const click = (el: Element | null | undefined) =>
  act(async () => {
    ;(el as HTMLElement).click()
  })
const button = (c: HTMLElement, name: string) =>
  Array.from(c.querySelectorAll("button")).find((b) =>
    b.textContent?.includes(name),
  )

describe("ricerca rimandata", () => {
  test("rimandata solo se in coda con partenza tra più di un minuto", () => {
    expect(isPostponed(undefined)).toBe(false)
    expect(isPostponed({ status: "queued", run_after: null })).toBe(false)
    expect(isPostponed({ status: "running", run_after: inAnHour() })).toBe(
      false,
    )
    expect(isPostponed({ status: "queued", run_after: inAnHour() })).toBe(true)
    expect(
      isPostponed({
        status: "queued",
        run_after: new Date(Date.now() + 10_000).toISOString(),
      }),
    ).toBe(false)
  })

  test("dice a che ora parte e offre «Parti ora» e «Annulla la ricerca»", async () => {
    const calls: string[] = []
    const m = await mountInRouter(
      <SearchStatus
        task={{ status: "queued", progress: 0, run_after: inAnHour() } as never}
        controls={{
          profileId: "p1",
          onStop: () => calls.push("stop"),
          onPostpone: () => calls.push("rimanda"),
          onRunNow: () => calls.push("ora"),
        }}
      />,
    )
    expect(m.container.textContent).toContain("Ricerca rimandata")
    expect(m.container.textContent).toMatch(/Parte alle \d\d:\d\d/)
    expect(button(m.container, "Rimanda di un'ora")).toBeUndefined()
    await click(button(m.container, "Parti ora"))
    await click(button(m.container, "Annulla la ricerca"))
    expect(calls).toEqual(["ora", "stop"])
    m.unmount()
  })
})

describe("filtri attivi e fonti lette", () => {
  test("senza filtri non c'è nessuna riga di chip", async () => {
    const m = await mountInRouter(
      <ActiveFilterChips filters={{}} onChange={() => {}} />,
    )
    expect(m.container.querySelector("[data-testid=filtri-attivi]")).toBeNull()
    m.unmount()
  })

  test("un chip per filtro; togliendolo il filtro sparisce dagli altri", async () => {
    let next: unknown = null
    const m = await mountInRouter(
      <ActiveFilterChips
        filters={{ contratto: "indeterminato", minuti: 30 }}
        onChange={(f) => {
          next = f
        }}
      />,
    )
    const chips = m.container.querySelectorAll(
      "[data-testid=filtri-attivi] li button[aria-label^='Togli il filtro']",
    )
    expect(chips.length).toBe(2)
    await click(
      m.container.querySelector("button[aria-label^='Togli il filtro']"),
    )
    expect(Object.keys(next as object).length).toBe(1)
    m.unmount()
  })

  test("l'elenco delle fonti dice cosa è successo a ciascuna, senza nomi di errori", async () => {
    const at = new Date().toISOString()
    const ev = (seq: number, source: string, state: string, count?: number) =>
      ({
        run_id: "r1",
        seq,
        source,
        state,
        count: count ?? null,
        message: state === "errore" ? `${source} non risponde` : null,
        at,
      }) as never
    const m = await mountInRouter(
      <EventList
        events={[
          ev(1, "Jooble", "risposta", 18),
          ev(2, "Adzuna", "errore"),
          ev(3, "InPA", "risposta", 0),
        ]}
      />,
    )
    const items = m.container.querySelectorAll("li")
    expect(items.length).toBe(3)
    expect(items[0].textContent).toContain("Jooble")
    expect(items[1].getAttribute("data-state")).toBe("errore")
    expect(m.container.textContent).not.toMatch(/Error|Exception|Traceback/)
    m.unmount()
  })

  test("nessun evento: nessuna lista", async () => {
    const m = await mountInRouter(<EventList events={[]} />)
    expect(m.container.querySelector("ul")).toBeNull()
    m.unmount()
  })
})
