// Gruppi del collaudo: memoria dei gruppi aperti (anche rotta o vecchia), celle-pulsante, contatore dei difetti,
// salto al prossimo gruppo e sintesi con icona e parola.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import type {
  CollaudoAttempt,
  CollaudoGroup,
  CollaudoItem,
} from "../../src/client"
import GroupList from "../../src/components/Collaudo/GroupList"
import { applyAttempt, type States } from "../../src/components/Collaudo/model"
import { mount, registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

const item = (id: string, g: string): CollaudoItem => ({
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
let n = 500
const attempt = (
  voce: string,
  colonna: "carlo" | "capo",
  esito: CollaudoAttempt["esito"],
): CollaudoAttempt => ({
  voce,
  colonna,
  esito,
  prova: ++n,
  inizio: "2026-12-05T13:30:00Z",
  fine: "2026-12-05T13:32:00Z",
  inizio_stimato: false,
  monitor_parziale: false,
})
const states = (...list: CollaudoAttempt[]): States =>
  list.reduce<States>((s, a) => applyAttempt(s, a), {})
const click = (el: Element) =>
  act(() => {
    el.dispatchEvent(new MouseEvent("click", { bubbles: true }))
  })
const buttonNamed = (root: Element, re: RegExp) =>
  Array.from(root.querySelectorAll("button")).find((b) =>
    re.test(b.textContent ?? ""),
  ) as HTMLButtonElement

const groups = [
  { id: "G01", nome: "Uno", ordine: 1, irreversibile: false },
  { id: "G02", nome: "Due", ordine: 2, irreversibile: false },
] as CollaudoGroup[]
const items = [item("A", "G01"), item("B", "G02"), item("C", "G02")]
const withDefects = states(
  attempt("B", "capo", "difetto"),
  attempt("C", "carlo", "difetto"),
)
const heads = (root: Element) =>
  Array.from(root.querySelectorAll(".gh")).map((b) =>
    b.getAttribute("aria-expanded"),
  )
const list = (
  onOpen: (id: string) => void = () => {},
  currentId: string | null = null,
  list: CollaudoItem[] = items,
  s: States = withDefects,
) => (
  <GroupList
    groups={groups}
    items={list}
    shown={list}
    states={s}
    changed={new Set()}
    filtering={false}
    currentId={currentId}
    own="capo"
    onOpen={onOpen}
  />
)

describe("memoria dei gruppi aperti", () => {
  for (const saved of ["{}", "x", '["G77","vecchio"]', "[]"]) {
    test(`memoria ${saved}: come la prima volta (solo il primo gruppo aperto)`, () => {
      localStorage.setItem("collaudo-gruppi", saved)
      const view = mount(list())
      expect(heads(view.container)).toEqual(["true", "false"])
      view.unmount()
    })
  }

  test("id vecchi mescolati ai nuovi: restano solo i nuovi", () => {
    localStorage.setItem("collaudo-gruppi", '["G77","G02"]')
    const view = mount(list())
    expect(heads(view.container)).toEqual(["false", "true"])
    view.unmount()
  })
})

describe("celle, difetti e salto", () => {
  test("le celle sono pulsanti con nome completo e aprono la voce", () => {
    localStorage.clear()
    const opened: string[] = []
    const view = mount(list((id) => opened.push(id)))
    const cell = view.container.querySelector(
      'button.cell[aria-label^="B "]',
    ) as HTMLButtonElement
    expect(cell.getAttribute("aria-label")).toBe(
      "B Voce B: Carlo: Da fare · Capo: Difetto",
    )
    expect(cell.tabIndex).toBe(-1)
    click(cell)
    expect(opened).toEqual(["B"])
    view.unmount()
  })

  test("contatore dei difetti nell'intestazione, anche a gruppo chiuso; zero non si mostra", () => {
    localStorage.clear()
    const view = mount(list())
    const [g1, g2] = Array.from(view.container.querySelectorAll(".gh"))
    expect(g1.querySelector(".dn")).toBeNull()
    expect(g2.getAttribute("aria-expanded")).toBe("false")
    expect(g2.querySelector(".dn")?.textContent).toBe("2")
    view.unmount()
  })

  test("il salto riparte dalla voce aperta dopo, non dal vecchio cursore", () => {
    localStorage.clear()
    const todo = [item("A", "G01"), item("B", "G02")]
    const view = mount(list(() => {}, null, todo, {}))
    click(buttonNamed(view.container, /^Chiudi tutti/))
    click(buttonNamed(view.container, /^Prossimo gruppo/))
    expect(heads(view.container)).toEqual(["true", "false"])
    // si apre la voce B (G02): il prossimo salto parte da G02 e arriva a G01
    view.rerender(list(() => {}, "B", todo, {}))
    click(buttonNamed(view.container, /^Chiudi tutti/))
    click(buttonNamed(view.container, /^Prossimo gruppo/))
    expect(heads(view.container)).toEqual(["true", "false"])
    view.unmount()
  })
})
