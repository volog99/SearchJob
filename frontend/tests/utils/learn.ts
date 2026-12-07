// Backend finto di «Impara un sito» (F56) per le prove nel browser: una fonte, uno stato che le risposte cambiano.
// Rispetta `after` come il vero: le righe del diario arrivano solo se nuove.
import type { Page } from "@playwright/test"

export type Learn = Record<string, unknown>
export type Reply = { error: number; detail: string }
export type Call = { method: string; sub: string; body: unknown }

const EVENT = (n: number, text: string) => ({
  n,
  at: "2026-12-07T10:00:0" + n + "Z",
  text,
})

export const RECIPE = {
  version: 1,
  start_url: "https://ditta-finta.it/lavora",
  render: "http",
  list_item: "li.job",
  fields: {
    title: { css: "h2 a", attr: "text" },
    url: { css: "h2 a", attr: "href" },
  },
}

export function learnState(over: Learn = {}): Learn {
  return {
    source_id: "s-learn",
    status: "lettura",
    step: "lettura",
    question: null,
    needs_attention: false,
    window_open: true,
    can_resume: false,
    captchas: 0,
    session_saved: false,
    session_expires: null,
    captchas_30d: 0,
    events: [EVENT(1, "Avvio: imparo come leggere questo sito")],
    last_n: 1,
    preview: [],
    reason: "",
    recipe: null,
    ...over,
  }
}

export const withEvents = (texts: string[], over: Learn = {}): Learn =>
  learnState({
    events: texts.map((t, i) => EVENT(i + 1, t)),
    last_n: texts.length,
    ...over,
  })

type Handler = (
  sub: string,
  body: unknown,
  state: Learn | null,
) => Learn | Reply

/** Instrada le rotte di una fonte. `state: null` = nessun apprendimento (404). */
export async function fakeLearning(
  page: Page,
  box: { state: Learn | null },
  on: Handler = (_s, _b, st) => st ?? learnState(),
  sourceId = "s-learn",
) {
  const calls: Call[] = []
  const re = new RegExp(`/api/v1/sources/${sourceId}/learn(/[a-z-]+)?(\\?.*)?$`)
  await page.route(re, async (route) => {
    const req = route.request()
    const sub = (re.exec(req.url())?.[1] ?? "").slice(1)
    const body = req.postData() ? req.postDataJSON() : undefined
    calls.push({ method: req.method(), sub, body })
    if (req.method() === "GET") {
      if (!box.state)
        return route.fulfill({
          status: 404,
          json: { detail: "Nessun apprendimento in corso per questo sito" },
        })
      const after = Number(new URL(req.url()).searchParams.get("after") ?? 0)
      const events = (box.state.events as { n: number }[]).filter(
        (e) => e.n > after,
      )
      return route.fulfill({ json: { ...box.state, events } })
    }
    const out = on(sub, body, box.state)
    const failed = out as Reply
    if (typeof failed.error === "number")
      return route.fulfill({
        status: failed.error,
        json: { detail: failed.detail },
      })
    box.state = out as Learn
    return route.fulfill({ json: out })
  })
  await page.route("**/api/v1/profiles/*/learning", (r) =>
    r.fulfill({ json: box.state ? [box.state] : [] }),
  )
  return calls
}
