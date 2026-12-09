// Secondo giro del critico (06/12/2026): tasti 1-5 e Ctrl+Invio nel modulo, difetto nella riga, chip rapidi,
// controlli dei gruppi con memoria, frase dei filtri attivi.
import { afterAll, beforeAll, describe, expect, spyOn, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { act } from "react"

import {
  type CollaudoAttempt,
  type CollaudoGroup,
  type CollaudoItem,
  CollaudoService,
} from "../../src/client"
import AttemptForm from "../../src/components/Collaudo/AttemptForm"
import Filters from "../../src/components/Collaudo/Filters"
import GroupList from "../../src/components/Collaudo/GroupList"
import ItemRow from "../../src/components/Collaudo/ItemRow"
import {
  type Mission,
  nextText,
} from "../../src/components/Collaudo/missionModel"
import {
  applyAttempt,
  defectCount,
  defectOf,
  describeFilters,
  NO_FILTERS,
  type States,
  todoCount,
} from "../../src/components/Collaudo/model"
import { mount, registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

const item = (id: string, g = "G01"): CollaudoItem => ({
  id,
  g,
  pagina: "P",
  elemento: `Voce ${id}`,
  tipo: "pulsante",
  passi: [],
  atteso: "",
  esterno: "no",
  api: "",
  noti: "",
  tolta: false,
})
let n = 0
const attempt = (
  voce: string,
  colonna: "carlo" | "capo",
  esito: CollaudoAttempt["esito"],
  patch: Partial<CollaudoAttempt> = {},
): CollaudoAttempt => ({
  voce,
  colonna,
  esito,
  prova: ++n,
  inizio: "2026-12-05T13:30:00Z",
  fine: "2026-12-05T13:32:00Z",
  inizio_stimato: false,
  monitor_parziale: false,
  ...patch,
})
const states = (...list: CollaudoAttempt[]): States =>
  list.reduce<States>((s, a) => applyAttempt(s, a), {})

const press = (el: Element, init: KeyboardEventInit) =>
  act(() => {
    el.dispatchEvent(
      new KeyboardEvent("keydown", {
        bubbles: true,
        cancelable: true,
        ...init,
      }),
    )
  })
const click = (el: Element) =>
  act(() => {
    el.dispatchEvent(new MouseEvent("click", { bubbles: true }))
  })
const buttonNamed = (root: Element, re: RegExp) =>
  Array.from(root.querySelectorAll("button")).find((b) =>
    re.test(b.textContent ?? ""),
  ) as HTMLButtonElement

function form(hasNext = true) {
  return mount(
    <AttemptForm
      voce="A-01"
      colonna="capo"
      motivo="prova"
      dopoPr={null}
      inizio={null}
      others={[]}
      hasNext={hasNext}
      onSaved={() => {}}
      onCancel={() => {}}
    />,
  )
}

describe("scorciatoie del modulo", () => {
  test("i tasti 1-5 scelgono l'esito fuori dai campi di testo", () => {
    const view = form()
    const modulo = view.container.querySelector("form") as HTMLFormElement
    const ok = buttonNamed(modulo, /^Ok$/)
    press(ok, { key: "2" })
    expect(buttonNamed(modulo, /^Difetto$/).getAttribute("aria-pressed")).toBe(
      "true",
    )
    press(ok, { key: "5" })
    expect(buttonNamed(modulo, /^Saltata$/).getAttribute("aria-pressed")).toBe(
      "true",
    )
    view.unmount()
  })

  // «nel campo di testo il numero si scrive» e Ctrl+Invio dentro un campo: nell'E2E (collaudo.spec.ts);
  // happy-dom + React non reggono un keydown su input/textarea

  test("i titoli dei pulsanti mostrano le scorciatoie", () => {
    const view = form()
    const modulo = view.container.querySelector("form") as HTMLFormElement
    expect(buttonNamed(modulo, /^Ok$/).title).toContain("1")
    expect(buttonNamed(modulo, /^Salva e vai/).title).toBe("Ctrl+Invio")
    view.unmount()
  })

  test("Ctrl+Invio salva e passa alla prossima, con un esito scelto", async () => {
    const calls: unknown[] = []
    const shot = spyOn(CollaudoService, "collaudoRecord").mockImplementation(((
      o: unknown,
    ) => {
      calls.push(o)
      return Promise.resolve({ data: attempt("A-01", "capo", "ok") })
    }) as never)
    let got: boolean | null = null
    const view = mount(
      <AttemptForm
        voce="A-01"
        colonna="capo"
        motivo="prova"
        dopoPr={null}
        inizio={null}
        others={[]}
        hasNext
        onSaved={(_a, next) => {
          got = next
        }}
        onCancel={() => {}}
      />,
    )
    const modulo = view.container.querySelector("form") as HTMLFormElement
    press(buttonNamed(modulo, /^Ok$/), { key: "1" })
    await press(buttonNamed(modulo, /^Ok$/), {
      key: "Enter",
      ctrlKey: true,
    })
    await act(() => new Promise<void>((r) => setTimeout(r, 20)))
    expect(calls.length).toBe(1)
    expect(got === true).toBe(true)
    shot.mockRestore()
    view.unmount()
  })

  test("senza esito scelto Ctrl+Invio non salva", async () => {
    const calls: unknown[] = []
    const shot = spyOn(CollaudoService, "collaudoRecord").mockImplementation(((
      o: unknown,
    ) => {
      calls.push(o)
      return Promise.resolve({ data: attempt("A-01", "capo", "ok") })
    }) as never)
    const view = form()
    const modulo = view.container.querySelector("form") as HTMLFormElement
    press(buttonNamed(modulo, /^Ok$/), {
      key: "Enter",
      ctrlKey: true,
    })
    expect(calls.length).toBe(0)
    shot.mockRestore()
    view.unmount()
  })
})

describe("riga con il difetto", () => {
  const row = (s: States) =>
    mount(
      <ItemRow
        item={item("A-01")}
        states={s}
        current={false}
        changed={false}
        onOpen={() => {}}
      />,
    )
  test("gravità a parole e titolo, con tooltip completo", () => {
    const view = row(
      states(
        attempt("A-01", "carlo", "difetto", {
          difetto: {
            gravita: "grave",
            titolo: "Il processo resta vivo",
            pr: 1,
          },
        }),
      ),
    )
    const dif = view.container.querySelector(".dif") as HTMLElement
    expect(dif.textContent).toBe("Il processo resta vivo")
    expect(dif.title).toBe("Il processo resta vivo")
    // le stesse pastiglie di missioni e scheda
    expect(view.container.querySelector(".deftag")?.textContent).toBe(
      "Difetto grave",
    )
    expect(view.container.querySelector(".prtag")?.textContent).toBe("PR #1")
    view.unmount()
  })
  test("difetto senza gravità né titolo: la riga non si rompe", () => {
    const view = row(states(attempt("A-01", "carlo", "difetto")))
    expect(view.container.querySelector(".deftag")?.textContent).toBe("Difetto")
    view.unmount()
  })
  test("senza difetto non c'è nulla", () => {
    const view = row(states(attempt("A-01", "carlo", "ok")))
    expect(view.container.querySelector(".defline")).toBeNull()
    view.unmount()
  })
})

describe("chip rapidi", () => {
  const items = [item("A"), item("B"), item("C")]
  const s = states(attempt("A", "capo", "ok"), attempt("B", "carlo", "difetto"))
  test("contatori e filtri a un tocco, il secondo tocco li toglie", () => {
    expect(todoCount(items, s, "capo")).toBe(2)
    expect(defectCount(items, s)).toBe(1)
    let value = { ...NO_FILTERS, q: "x" }
    const ref = { current: null }
    const render = () => (
      <Filters
        value={value}
        onChange={(f) => {
          value = f
        }}
        searchRef={ref}
        items={items}
        states={s}
        own="capo"
      />
    )
    const view = mount(render())
    const quick = view.container.querySelector(".quick") as HTMLElement
    expect(quick.textContent).toContain("Da fare mie 2")
    expect(quick.textContent).toContain("Difetti 1")
    click(buttonNamed(quick, /^Da fare mie/))
    expect(value).toEqual({
      ...NO_FILTERS,
      q: "x",
      esito: "da_fare",
      colonna: "capo",
    })
    view.rerender(render())
    click(buttonNamed(quick, /^Da fare mie/))
    expect(value).toEqual({ ...NO_FILTERS, q: "x" })
    click(buttonNamed(quick, /^Difetti/))
    expect(value.esito).toBe("difetto")
    view.unmount()
  })
  test("senza la colonna propria i chip non compaiono", () => {
    const view = mount(
      <Filters
        value={NO_FILTERS}
        onChange={() => {}}
        searchRef={{ current: null }}
      />,
    )
    expect(view.container.querySelector(".quick")).toBeNull()
    view.unmount()
  })
  test("la frase dei filtri attivi elenca solo ciò che è acceso", () => {
    expect(describeFilters(NO_FILTERS)).toBe("")
    expect(
      describeFilters({
        ...NO_FILTERS,
        q: " zz ",
        esito: "difetto",
        esce: true,
      }),
    ).toBe("ricerca «zz», esito «Difetti», «Esce dal PC»")
  })
})

describe("gruppi", () => {
  const groups: CollaudoGroup[] = [
    { id: "G01", nome: "Uno", ordine: 1, irreversibile: false },
    { id: "G02", nome: "Due", ordine: 2, irreversibile: false },
    { id: "G03", nome: "Tre", ordine: 3, irreversibile: false },
  ] as CollaudoGroup[]
  const items = [item("A", "G01"), item("B", "G02"), item("C", "G03")]
  const s = states(attempt("A", "capo", "ok"), attempt("C", "capo", "ok"))
  const list = () => (
    <GroupList
      groups={groups}
      items={items}
      shown={items}
      states={s}
      changed={new Set()}
      filtering={false}
      currentId={null}
      own="capo"
      onOpen={() => {}}
    />
  )
  const heads = (root: Element) =>
    Array.from(root.querySelectorAll(".gh")).map((b) =>
      b.getAttribute("aria-expanded"),
    )

  test("apri tutti, chiudi tutti, e si ricordano alla visita dopo", () => {
    localStorage.clear()
    const view = mount(list())
    expect(heads(view.container)).toEqual(["true", "false", "false"])
    click(buttonNamed(view.container, /^Apri tutti/))
    expect(heads(view.container)).toEqual(["true", "true", "true"])
    view.unmount()
    const again = mount(list())
    expect(heads(again.container)).toEqual(["true", "true", "true"])
    click(buttonNamed(again.container, /^Chiudi tutti/))
    expect(heads(again.container)).toEqual(["false", "false", "false"])
    again.unmount()
    const third = mount(list())
    // «Chiudi tutti» non si ricorda: senza gruppi aperti da ricordare si riparte dal primo
    expect(heads(third.container)).toEqual(["true", "false", "false"])
    third.unmount()
  })

  test("«prossimo gruppo con voci da fare» salta i gruppi finiti e gira in tondo", () => {
    localStorage.clear()
    const view = mount(list())
    click(buttonNamed(view.container, /^Chiudi tutti/))
    const next = buttonNamed(view.container, /^Prossimo gruppo/)
    click(next)
    expect(heads(view.container)).toEqual(["false", "true", "false"])
    // G03 è finito: il giro riparte dal primo con voci da fare (G02 resta l'unico)
    click(next)
    expect(heads(view.container)).toEqual(["false", "true", "false"])
    view.unmount()
  })

  test("memoria rotta nel browser: l'elenco si apre lo stesso", () => {
    localStorage.setItem("collaudo-gruppi", "{non json")
    const view = mount(list())
    expect(heads(view.container)).toEqual(["true", "false", "false"])
    view.unmount()
  })
})

test("tema del collaudo: raggi per ruolo, testo da 12 px, badge R3, colori solo del progetto", () => {
  const css = readFileSync(
    join(import.meta.dir, "../../src/components/Collaudo/tema.css"),
    "utf-8",
  )
  expect(css).not.toMatch(/border-radius: (7|14)px/)
  expect(css).not.toMatch(/font-size: (\d|1[01])px/)
  expect(css).not.toContain("--foreground:")
  expect(css).toMatch(
    /\.collaudo \.out \{[^}]*height: 22px;[^}]*border-radius: 4px;/,
  )
})

describe("difetto nella riga con difetti in tutte e due le colonne", () => {
  test("gravità, titolo e PR vengono dallo stesso tentativo, il più recente", () => {
    const states: States = {
      "A-1": {
        voce: "A-1",
        carlo: attempt("A-1", "carlo", "difetto", {
          fine: "2026-12-05T13:32:00Z",
          difetto: { gravita: "banale", titolo: "Vecchio", pr: 11 },
        }),
        capo: attempt("A-1", "capo", "difetto", {
          fine: "2026-12-06T09:00:00Z",
          difetto: { gravita: "critico", titolo: "Nuovo" },
        }),
      },
    }
    expect(defectOf(states, "A-1")).toEqual({
      gravita: "critico",
      titolo: "Nuovo",
      pr: null,
    })
  })
})

describe("elenco: cosa tocca all'altro", () => {
  const step = (patch: object) => ({
    voce: "A-1",
    colonna: "capo",
    stato: "ok",
    di_turno: false,
    ...patch,
  })
  const mission = (stato: string, passi: object[], colonne: object[] = []) =>
    ({ stato, passi, colonne }) as unknown as Mission
  const stale = () => mission("da_riprovare", [step({ stato: "da_riprovare" })])

  test("aggiornare, verdetto o passo: si legge cosa tocca a Carlo", () => {
    expect(nextText(stale(), "capo")).toBe("Carlo · aggiorna e riavvia")
    expect(nextText(stale(), "carlo")).toBe("Aggiorna e riavvia")
    // PR già nella cartella: basta riavviare, per chiunque guardi
    const pulled = mission("da_riprovare", [
      step({ stato: "da_riprovare", pr: 303 }),
    ])
    expect(nextText(pulled, "capo", [303])).toBe("Già aggiornato: riavvia")
    expect(nextText(pulled, "carlo", [303])).toBe("Già aggiornato: riavvia")
    expect(nextText(pulled, "capo", [7])).toBe("Carlo · aggiorna e riavvia")
    const verdict = mission(
      "manca_verdetto",
      [step({})],
      [{ colonna: "carlo", giudica: true, valido: false }],
    )
    expect(nextText(verdict, "capo")).toBe("Carlo · verdetto da dare")
    const turn = mission("in_corso", [
      step({ colonna: "carlo", stato: "vuoto", di_turno: true }),
    ])
    expect(nextText(turn, "capo")).toBe("Carlo · passo 1 di 1")
  })
})
