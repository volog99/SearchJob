// Guscio R2: data e ora, pagine recenti, indirizzi degli avvisi, centro «Avvisi», «Le mie azioni», barra di stato,
// focus al cambio di pagina. Ogni elenco si prova anche vuoto (profilo vuoto non rompe nulla).
import {
  afterAll,
  beforeAll,
  beforeEach,
  describe,
  expect,
  test,
} from "bun:test"
import { act } from "react"
import { renderToStaticMarkup } from "react-dom/server"

import type { UserActionOut } from "../../src/client"
import { StatusBarView } from "../../src/components/Common/StatusBar"
import { noticesLabel, splitLink } from "../../src/components/Notices/links"
import { activityText } from "../../src/components/Tasks/ActivityButton"
import { dateAndTime, isoMinute, msToNextMinute } from "../../src/lib/dateWords"
import {
  nextAnnouncement,
  pageChanged,
  pageTitleOf,
  shouldMoveFocus,
} from "../../src/lib/pageTransition"
import { labelOf, readRecent, rememberPage } from "../../src/lib/recentPages"
import { registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

let NoticesPanel: typeof import("../../src/components/Notices/NoticesPanel").NoticesPanel
let MyActionsList: typeof import("../../src/components/MyActions/MyActionsList").MyActionsList
let savedLabel: typeof import("../../src/components/MyActions/MyActionsButton").savedLabel

beforeAll(async () => {
  registerDom()
  NoticesPanel = (await import("../../src/components/Notices/NoticesPanel"))
    .NoticesPanel
  MyActionsList = (await import("../../src/components/MyActions/MyActionsList"))
    .MyActionsList
  savedLabel = (await import("../../src/components/MyActions/MyActionsButton"))
    .savedLabel
})
afterAll(unregisterDom)
beforeEach(() => localStorage.clear())

describe("data e ora", () => {
  test("giorno della settimana con la maiuscola, mese in lettere, ora di Roma", () => {
    expect(dateAndTime(new Date("2026-12-03T09:42:00Z"))).toBe(
      "Giovedì 3 dicembre 2026 · 10:42",
    )
    // d'estate Roma è a +2: 22:30 UTC è già il giorno dopo
    expect(dateAndTime(new Date("2026-07-14T22:30:00Z"))).toBe(
      "Mercoledì 15 luglio 2026 · 00:30",
    )
  })
  test("attributo datetime a minuti e attesa fino al minuto dopo", () => {
    expect(isoMinute(new Date("2026-12-03T09:42:30Z"))).toBe("2026-12-03T10:42")
    expect(isoMinute(new Date("2026-12-03T23:00:00Z"))).toBe("2026-12-04T00:00")
    const wait = msToNextMinute(new Date("2026-12-03T09:42:45.500Z"))
    expect(wait).toBeGreaterThan(14000)
    expect(wait).toBeLessThan(15000)
  })
})

describe("pagine recenti di Ctrl K", () => {
  test("vuote all'inizio e con archivio rovinato", () => {
    expect(readRecent()).toEqual([])
    localStorage.setItem("searchjob:pagine-recenti", "{non è json")
    expect(readRecent()).toEqual([])
    localStorage.setItem("searchjob:pagine-recenti", '{"a":1}')
    expect(readRecent()).toEqual([])
  })
  test("la più recente prima, senza doppioni, al massimo quattro", () => {
    for (const [path, label] of [
      ["/annunci", "Annunci"],
      ["/aziende", "Aziende"],
      ["/contatti", "Contatti"],
      ["/profilo", "Profilo"],
      ["/annunci", "Annunci"],
      ["/cv", "CV"],
    ])
      rememberPage({ path, label })
    expect(readRecent().map((p) => p.path)).toEqual([
      "/cv",
      "/annunci",
      "/profilo",
      "/contatti",
    ])
  })
  test("un indirizzo che non è una pagina dell'app non si ricorda", () => {
    rememberPage({ path: "https://esempio.test", label: "Fuori" })
    rememberPage({ path: "/annunci", label: "" })
    expect(readRecent()).toEqual([])
  })
  test("nomi: pagine e sezioni delle Impostazioni; il resto nessuno", () => {
    expect(labelOf("/annunci")).toBe("Annunci")
    expect(labelOf("/settings/ai")?.startsWith("Impostazioni › ")).toBe(true)
    expect(labelOf("/pagina-che-non-esiste")).toBeNull()
  })
})

describe("indirizzi degli avvisi", () => {
  test("percorso e parametri separati", () => {
    expect(splitLink("/candidature?app=abc&x=1")).toEqual({
      to: "/candidature",
      search: { app: "abc", x: "1" },
    })
    expect(splitLink("/profilo")).toEqual({ to: "/profilo", search: {} })
  })
  test("niente che porti fuori dall'app: vuoto, esterno o con doppia barra vanno al Pannello", () => {
    for (const bad of [
      null,
      undefined,
      "",
      "https://male.test",
      "//male.test",
      "javascript:x",
    ])
      expect(splitLink(bad)).toEqual({ to: "/", search: {} })
  })
  test("frase per il lettore di schermo", () => {
    expect(noticesLabel(0, 0)).toBe("Avvisi")
    expect(noticesLabel(2, 0)).toBe("Avvisi, 2 da fare tu")
    expect(noticesLabel(0, 1)).toBe("Avvisi, 1 notizia non letta")
    expect(noticesLabel(1, 3)).toBe("Avvisi, 1 da fare tu, 3 notizie non lette")
  })
})

describe("centro «Avvisi»", () => {
  const noop = () => {}
  test("tutto vuoto: dice che non c'è niente, «Segna tutte lette» spento", async () => {
    const m = await mountInRouter(
      <NoticesPanel
        data={{ da_fare: [], notizie: [], non_lette: 0 }}
        onOpen={noop}
        onReadAll={noop}
      />,
    )
    const text = m.container.textContent ?? ""
    expect(text).toContain("niente da fare")
    expect(text).toContain("Niente da sistemare.")
    expect(text).toContain("notizie tutte lette")
    expect(text).toContain("Nessuna notizia")
    const all = Array.from(m.container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Segna tutte lette"),
    )
    expect(all?.hasAttribute("disabled")).toBe(true)
    m.unmount()
  })
  test("da fare e notizie: gruppo, titoli, non lette marcate, «Segna tutte lette» chiama", async () => {
    let all = 0
    const opened: Array<{ id?: string; read?: boolean }> = []
    const m = await mountInRouter(
      <NoticesPanel
        data={{
          da_fare: [
            {
              kind: "fonte",
              group: "Fonti e chiavi",
              title: "Fonte «Lever» in errore",
              link: "/annunci",
            },
          ],
          notizie: [
            {
              id: "n1",
              kind: "risposta",
              title: "Risposta da Ditta Finta",
              body: "Colloquio giovedì",
              link: "/candidature?app=1",
              read: false,
              created_at: "2026-12-03T09:00:00Z",
            },
            {
              id: "n2",
              kind: "risposta",
              title: "Vecchia",
              link: null,
              read: true,
              created_at: "2026-12-01T09:00:00Z",
            },
          ],
          non_lette: 1,
        }}
        onOpen={(i) => opened.push(i)}
        onReadAll={() => all++}
      />,
    )
    const text = m.container.textContent ?? ""
    expect(text).toContain("1 da fare tu · 1 notizia non letta")
    expect(text).toContain("Fonte «Lever» in errore")
    expect(text).toContain("Risposta da Ditta Finta (non letta)")
    expect(text).not.toContain("Vecchia (non letta)")
    const links = Array.from(m.container.querySelectorAll("a"))
    act(() =>
      links.find((a) => a.textContent?.includes("Risposta da"))?.click(),
    )
    expect(opened).toEqual([{ id: "n1", read: false }])
    const button = Array.from(m.container.querySelectorAll("button")).find(
      (b) => b.textContent?.includes("Segna tutte lette"),
    )
    act(() => button?.click())
    expect(all).toBe(1)
    m.unmount()
  })
})

const action = (over: Partial<UserActionOut>): UserActionOut => ({
  id: "a1",
  kind: "annuncio_salvato",
  label: "Annuncio salvato",
  created_at: "2026-12-03T09:42:00Z",
  undone: false,
  ...over,
})

describe("«Le mie azioni»", () => {
  test("nessuna azione: spiega cosa comparirà", () => {
    const html = renderToStaticMarkup(
      <MyActionsList actions={[]} onUndo={() => {}} />,
    )
    expect(html).toContain("Nessuna azione da annullare")
    expect(html).toContain("Niente da annullare")
    expect(html).not.toContain("Annulla:")
  })
  test("azione con Annulla e ora di Roma; annullata senza pulsante; errore sulla sua riga", () => {
    const html = renderToStaticMarkup(
      <MyActionsList
        actions={[
          action({}),
          action({ id: "a2", label: "Altra cosa", undone: true }),
        ]}
        errors={{ a1: "L'annuncio non c'è più." }}
        onUndo={() => {}}
      />,
    )
    expect(html).toContain("10:42")
    expect(html).toContain('aria-label="Annulla: Annuncio salvato"')
    expect(html).not.toContain('aria-label="Annulla: Altra cosa"')
    expect(html).toContain("Annullata")
    expect(html).not.toContain('<li class="flex items-start') // Annulla e orario sulla stessa linea del testo
    expect(html).toContain("L&#x27;annuncio non c&#x27;è più.")
    expect(html).toContain("1 azione si può annullare")
  })
  test("durante un Annulla gli altri pulsanti sono fermi", () => {
    const html = renderToStaticMarkup(
      <MyActionsList
        actions={[action({}), action({ id: "a2", label: "Seconda" })]}
        pendingId="a1"
        onUndo={() => {}}
      />,
    )
    expect((html.match(/disabled=""/g) ?? []).length).toBeGreaterThanOrEqual(2)
  })
  test("scritta della barra: con e senza salvataggio, singolare e plurale", () => {
    const at = new Date("2026-12-03T09:42:00Z")
    expect(savedLabel(null, 0)).toBe("Le mie azioni")
    expect(savedLabel(at, 0)).toBe("Salvato alle 10:42")
    expect(savedLabel(at, 1)).toBe("Salvato alle 10:42 · 1 azione")
    expect(savedLabel(null, 3)).toBe("Le mie azioni · 3 azioni")
  })
})

describe("barra di stato", () => {
  test("testo dell'attività: pronto, in corso, più lavori, in coda, pagina lenta", () => {
    expect(activityText([], 0, false)).toBe("Pronto")
    expect(activityText([{ label: "Ricerca", progress: 40.4 }], 0, false)).toBe(
      "Ricerca · 40 %",
    )
    expect(activityText([{ label: "A" }, { label: "B" }], 0, false)).toBe(
      "2 attività in corso",
    )
    expect(activityText([], 2, false)).toBe("2 attività in coda")
    expect(activityText([], 0, true)).toBe("Caricamento della pagina…")
  })
  test("le scorciatoie sono sempre nella barra", () => {
    const html = renderToStaticMarkup(
      <StatusBarView running={[]} savedAt={null} online pageLoading={false} />,
    )
    expect(html).toContain("scorciatoie")
    expect(html).toContain("cerca o esegui")
  })
})

describe("cambio di pagina", () => {
  test("cambia la pagina solo se cambia il percorso, mai al primo caricamento", () => {
    expect(pageChanged(undefined, "/annunci")).toBe(false)
    expect(pageChanged("/annunci", "/annunci")).toBe(false)
    expect(pageChanged("/annunci", "/aziende")).toBe(true)
  })
  test("la stessa pagina annunciata due volte è un annuncio nuovo (chiave diversa)", () => {
    const first = nextAnnouncement({ text: "", n: 0 }, "Pagina: Annunci")
    const again = nextAnnouncement(first, "Pagina: Annunci")
    expect(again.text).toBe("Pagina: Annunci")
    expect(again.n).not.toBe(first.n)
    expect(nextAnnouncement(again, "").text).toBe("")
  })
  test("il fuoco si sposta dal menu o dal nulla, mai da un campo o da una finestra", () => {
    document.body.innerHTML = `<div data-sidebar="sidebar"><a id="l" href="/x">x</a></div>
      <main id="contenuto"><h1>Annunci</h1><input id="campo"></main><div role="dialog"><button id="d">ok</button></div>`
    expect(shouldMoveFocus(null)).toBe(true)
    expect(shouldMoveFocus(document.body)).toBe(true)
    expect(shouldMoveFocus(document.getElementById("l"))).toBe(true)
    expect(shouldMoveFocus(document.getElementById("campo"))).toBe(false)
    expect(shouldMoveFocus(document.getElementById("d"))).toBe(false)
  })
  test("titolo della pagina: il primo h1 del contenuto, altrimenti il contenitore", () => {
    document.body.innerHTML = `<main id="contenuto"><h1>Annunci</h1></main>`
    expect(pageTitleOf()?.textContent).toBe("Annunci")
    document.body.innerHTML = `<main id="contenuto"><p>senza titolo</p></main>`
    expect(pageTitleOf()?.id).toBe("contenuto")
    document.body.innerHTML = ""
    expect(pageTitleOf()).toBeNull()
  })
})

describe("quando è arrivata una notizia", () => {
  const now = new Date("2026-12-03T12:00:00Z") // 13:00 a Roma
  test("oggi l'ora, ieri «ieri», prima il giorno e il mese", async () => {
    const { newsTime } = await import("../../src/lib/dateWords")
    expect(newsTime("2026-12-03T09:00:00Z", now)).toBe("10:00")
    expect(newsTime("2026-12-02T20:00:00Z", now)).toBe("ieri")
    expect(newsTime("2026-11-20T09:00:00Z", now)).toBe("20 nov")
    expect(newsTime("non è una data", now)).toBe("")
  })
  test("mezzanotte di Roma: le 23:30 UTC sono già il giorno dopo", async () => {
    const { newsTime } = await import("../../src/lib/dateWords")
    expect(newsTime("2026-12-02T23:30:00Z", now)).toBe("00:30")
  })
})
