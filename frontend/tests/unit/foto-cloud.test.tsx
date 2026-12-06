// R8 (errore R8-7, Grave): la foto di un annuncio non va a un modello cloud senza un ok esplicito, chiesto ogni volta.
// Servizi finti: nessuna richiesta vera. Solo dati finti.
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  test,
} from "bun:test"
import { act } from "react"

import { JobsService } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let AddJobDialog: typeof import("../../src/components/Jobs/AddJobDialog").default

beforeAll(async () => {
  registerDom()
  AddJobDialog = (await import("../../src/components/Jobs/AddJobDialog"))
    .default
})
afterAll(unregisterDom)

const original = { addJobPhoto: JobsService.addJobPhoto }
afterEach(() => {
  Object.assign(JobsService, original)
  document.body.innerHTML = ""
})

const button = (name: string) =>
  [...document.body.querySelectorAll<HTMLButtonElement>("button")].find(
    (b) => b.textContent?.trim() === name,
  )

describe("Foto dell'annuncio", () => {
  test("senza ok la prima lettura non porta il cloud; il cloud parte solo dopo il clic di conferma", async () => {
    const queries: unknown[] = []
    JobsService.addJobPhoto = ((o: { query?: unknown }) => {
      queries.push(o.query)
      return Promise.reject({
        response: {
          status: o.query ? 422 : 409,
          data: {
            detail: o.query
              ? "Non riesco a leggere la foto: incolla il testo dell'annuncio"
              : "Sul PC la foto non si legge. Serve la tua conferma",
          },
        },
      })
    }) as never
    const view = await mountInRouter(<AddJobDialog profileId="p" />)
    await act(async () => button("Aggiungi")?.click())
    await flush()
    act(() =>
      [...document.body.querySelectorAll<HTMLElement>("[role=tab]")]
        .find((t) => t.textContent === "Foto")
        ?.dispatchEvent(
          new MouseEvent("mousedown", { bubbles: true, button: 0 }),
        ),
    )
    await flush()
    const input = document.body.querySelector<HTMLInputElement>(
      "input[type=file]",
    ) as HTMLInputElement
    const file = new File(["x"], "annuncio.png", { type: "image/png" })
    Object.defineProperty(input, "files", { value: [file], configurable: true })
    await act(async () => {
      input.dispatchEvent(new Event("change", { bubbles: true }))
    })
    await flush()
    expect(queries).toEqual([undefined]) // niente `cloud` alla prima lettura
    const confirm = button("Sì, mandala al cloud questa volta")
    expect(confirm).toBeDefined()
    await act(async () => confirm?.click())
    await flush()
    expect(queries).toEqual([undefined, { cloud: true }])
    // dopo l'esito la conferma sparisce: la volta dopo si chiede di nuovo
    expect(button("Sì, mandala al cloud questa volta")).toBeUndefined()
    view.unmount()
  })
})
