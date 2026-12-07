// Notifiche del browser e canali per evento (T5, spec funzioni prima del collaudo §2.5).
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import {
  browserOn,
  freshNotices,
  showBrowserNotice,
} from "../../src/components/Notices/browserNotices"

const news = (id: string, kind = "colloquio", read = false) => ({
  id,
  kind,
  title: `Titolo ${id}`,
  read,
})

describe("notifiche del browser", () => {
  test("all'apertura niente arretrati, poi solo le notizie nuove non lette", () => {
    const seen = new Set<string>()
    expect(freshNotices([news("a"), news("b")], seen, false, {})).toEqual([])
    const out = freshNotices(
      [news("a"), news("b"), news("c"), news("d", "colloquio", true)],
      seen,
      true,
      {},
    )
    expect(out.map((n) => n.id)).toEqual(["c"])
    expect(freshNotices([news("c")], seen, true, {})).toEqual([]) // mai due volte
  })

  test("canale spento per tipo, o «in app» spento: niente notifica", () => {
    const events = {
      scadenza: { browser: false },
      risposta: { app: false },
      colloquio: { sistema: false },
    }
    expect(browserOn(events, "scadenza")).toBe(false)
    expect(browserOn(events, "risposta")).toBe(false)
    expect(browserOn(events, "colloquio")).toBe(true) // il sistema spento non spegne il browser
    expect(browserOn(null, "colloquio")).toBe(true) // impostazioni vuote: tutto acceso
    const seen = new Set<string>(["x"])
    const out = freshNotices(
      [news("s", "scadenza"), news("c", "colloquio")],
      seen,
      true,
      events,
    )
    expect(out.map((n) => n.id)).toEqual(["c"])
  })
})

describe("mai due avvisi e clic che apre la notizia", () => {
  test("quella già mostrata dal sistema non si ripete nel browser", () => {
    const seen = new Set<string>()
    freshNotices([], seen, false, {})
    const out = freshNotices(
      [{ ...news("s"), system: true }, news("b")],
      seen,
      true,
      {},
    )
    expect(out.map((n) => n.id)).toEqual(["b"])
  })

  test("titolo deciso dal server e clic verso il link della notizia", () => {
    const made: { title: string; onclick?: () => void; closed?: boolean }[] = []
    class FakeNotification {
      static permission = "granted"
      title: string
      onclick?: () => void
      closed = false
      constructor(title: string) {
        this.title = title
        made.push(this)
      }
      close() {
        this.closed = true
      }
    }
    const w = globalThis as unknown as Record<string, unknown>
    const before = { window: w.window }
    w.window = { Notification: FakeNotification, focus: () => {} }
    try {
      const opened: (string | null | undefined)[] = []
      showBrowserNotice(
        {
          ...news("d", "documento"),
          title: "Documento analizzato: cv_mario.pdf",
          outside_title: "Un documento analizzato",
          link: "/profilo?scheda=documenti",
        },
        (link) => opened.push(link),
      )
      expect(made[0].title).toBe("Un documento analizzato")
      made[0].onclick?.()
      expect(opened).toEqual(["/profilo?scheda=documenti"])
    } finally {
      w.window = before.window
    }
  })
})

describe("Impostazioni › Notifiche", () => {
  const src = readFileSync(
    "src/components/Settings/NotificationsSection.tsx",
    "utf8",
  )
  test("tre canali per evento, con i tipi nuovi", () => {
    for (const head of ['"In app"', '"Sistema"', '"Browser"'])
      expect(src.includes(head)).toBe(true)
    for (const kind of ['"colloquio"', '"scadenza"'])
      expect(src.includes(kind)).toBe(true)
  })
  test("il permesso del browser si chiede solo con un clic", () => {
    const btn = readFileSync(
      "src/components/Settings/BrowserNoticesSwitch.tsx",
      "utf8",
    )
    expect(btn.includes("onClick={ask}")).toBe(true)
    expect(
      btn.includes("Per le notifiche del browser serve il tuo permesso"),
    ).toBe(true)
    expect(btn.includes("l'icona a sinistra dell'indirizzo")).toBe(true)
    // colonna Browser senza permesso e canali che seguono «In app»: spenti con il motivo collegato
    expect(src.includes("<DisabledHint")).toBe(true)
    expect(/aria-describedby=\{hint\}/.test(src)).toBe(true)
    const button = readFileSync(
      "src/components/Notices/NoticesButton.tsx",
      "utf8",
    )
    expect(/requestPermission/.test(button)).toBe(false)
    // nulla si segna come visto prima di permesso e impostazioni: i canali spenti si leggono prima
    expect(
      /!items \|\| !granted \|\| !settings\.data\) return/.test(button),
    ).toBe(true)
  })
})
