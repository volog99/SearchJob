// Notifiche del browser e canali per evento (T5, spec funzioni prima del collaudo §2.5).
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import {
  browserOn,
  freshNotices,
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
    const button = readFileSync(
      "src/components/Notices/NoticesButton.tsx",
      "utf8",
    )
    expect(/requestPermission/.test(button)).toBe(false)
  })
})
