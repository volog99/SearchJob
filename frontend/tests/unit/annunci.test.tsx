// Annunci (grafica M5): righe compatte, pannello di dettaglio (apri, chiudi, tastiera, Esc), ricerca in corso
// sempre visibile, filtri con conteggi, stati vuoto ed errore con «Riprova».
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import type { JobWithMatch } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

// Radix (Sheet, Tabs, Dialog) sceglie useLayoutEffect all'import: si importa dopo registerDom (regola 208)
let JobsView: typeof import("../../src/components/Jobs/JobsView").default

beforeAll(async () => {
  registerDom()
  Object.defineProperty(window, "innerWidth", {
    value: 1366,
    configurable: true,
    writable: true,
  })
  JobsView = (await import("../../src/components/Jobs/JobsView")).default
})
afterAll(unregisterDom)

function job(
  id: string,
  title: string,
  score: number,
  status = "nuovo",
): JobWithMatch {
  return {
    job: {
      id,
      profile_id: "p1",
      url: `https://esempio.it/${id}`,
      data: { title, company: "Acme Finta", comune: "Brescia" },
      active: true,
      created_at: "2026-11-10T08:10:00",
    },
    match: {
      job_id: id,
      profile_id: "p1",
      score,
      status,
      pros: ["Patentino muletto"],
      gaps: ["Inglese"],
      labels: [{ kind: "netto", text: "≈ 1.802 € netti al mese (stima)" }],
      discard_reason: status === "scartato" ? "ruolo" : null,
      discarded_at: status === "scartato" ? "2026-11-10T09:00:00" : null,
    },
    commute_minutes: 25,
  } as unknown as JobWithMatch
}

const JOBS = [
  job("j1", "Magazziniere finto", 87),
  job("j2", "Carrellista notturno", 55),
  job("j3", "Commesso scartato", 40, "scartato"),
]

const base = {
  profileId: "p1",
  jobs: JOBS,
  loading: false,
  error: null as unknown,
  onRetry: () => {},
  applications: [],
  threshold: 70,
  search: { running: false, task: null, last: null, onStart: () => {} },
  sources: { active: 2, toFix: 0 },
  sourcesPanel: <div data-testid="scheda-fonti-finta" />,
}

const rows = (c: HTMLElement) =>
  Array.from(
    c.querySelectorAll<HTMLButtonElement>("[data-testid=riga-annuncio] button"),
  ).filter((b) => b.getAttribute("aria-pressed") != null)
const detail = (c: HTMLElement) =>
  c.querySelector("[data-testid=dettaglio-annuncio]")

describe("Annunci: righe e dettaglio", () => {
  test("riga compatta con punteggio, titolo e azienda; il clic apre il dettaglio", async () => {
    const m = await mountInRouter(<JobsView {...base} />)
    const list = rows(m.container)
    expect(list.length).toBe(2) // gli scartati non stanno in «Tutti»
    expect(list[0].textContent).toContain("Magazziniere finto")
    expect(list[0].textContent).toContain("Acme Finta")
    expect(
      list[0].querySelector("[role=img]")?.getAttribute("aria-label"),
    ).toBe("Voto 9 su 10, Ottimo")
    expect(detail(m.container)?.textContent).toContain("Scegli un annuncio")
    act(() => list[0].click())
    await flush()
    expect(list[0].getAttribute("aria-pressed")).toBe("true")
    const d = detail(m.container)
    expect(d?.textContent).toContain("Magazziniere finto")
    expect(d?.textContent).toContain("Patentino muletto")
    expect(d?.textContent).toContain("Candidatura veloce")
    expect(d?.textContent).toContain("Apri l'annuncio")
    m.unmount()
  })

  test("«Chiudi» ed Esc chiudono il dettaglio e il fuoco torna alla riga", async () => {
    const m = await mountInRouter(<JobsView {...base} />)
    const [first] = rows(m.container)
    act(() => first.click())
    await flush()
    const close = detail(m.container)?.querySelector<HTMLButtonElement>(
      "button[aria-label='Chiudi dettaglio']",
    )
    expect(close).toBeDefined()
    act(() => close?.click())
    await flush()
    expect(detail(m.container)?.textContent).not.toContain("Candidatura veloce")
    expect(document.activeElement).toBe(first)
    act(() => first.click())
    await flush()
    expect(detail(m.container)?.textContent).toContain("Candidatura veloce")
    act(() => {
      document.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
      )
    })
    await flush()
    expect(detail(m.container)?.textContent).not.toContain("Candidatura veloce")
    m.unmount()
  })

  test("tastiera: le frecce spostano il fuoco tra le righe", async () => {
    const m = await mountInRouter(<JobsView {...base} />)
    const [first, second] = rows(m.container)
    act(() => first.focus())
    act(() => {
      first.dispatchEvent(
        new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }),
      )
    })
    expect(document.activeElement).toBe(second)
    act(() => {
      second.dispatchEvent(
        new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true }),
      )
    })
    expect(document.activeElement).toBe(first)
    m.unmount()
  })

  test("filtri come linguette con conteggi; «Scartati 1» mostra lo scartato con «Ripristina»", async () => {
    const m = await mountInRouter(<JobsView {...base} />)
    const tabs = Array.from(
      m.container.querySelectorAll<HTMLButtonElement>("[role=tab]"),
    ).map((t) => t.textContent?.replace(/\s+/g, " ").trim())
    expect(tabs).toContain("Tutti 2")
    expect(tabs).toContain("Sopra la soglia 1")
    expect(tabs).toContain("Scartati 1")
    const discarded = Array.from(
      m.container.querySelectorAll<HTMLButtonElement>("[role=tab]"),
    ).find((t) => t.textContent?.includes("Scartati"))
    act(() => {
      discarded?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }))
      discarded?.click()
    })
    await flush()
    const list = rows(m.container)
    expect(list.length).toBe(1)
    expect(list[0].textContent).toContain("Commesso scartato")
    act(() => list[0].click())
    await flush()
    expect(detail(m.container)?.textContent).toContain("Ripristina")
    expect(detail(m.container)?.textContent).not.toContain("Candidatura veloce")
    m.unmount()
  })
})

describe("Annunci: ricerca in corso e stati", () => {
  test("ricerca in corso: una riga in cima con percentuale, e le fasi nei dettagli", async () => {
    const m = await mountInRouter(
      <JobsView
        {...base}
        search={{
          running: true,
          onStart: () => {},
          task: {
            status: "running",
            progress: 40,
            detail: "fonti 1 di 3",
            steps: [
              { detail: "Raccolgo gli annunci" },
              { detail: "fonti 1 di 3" },
            ],
          },
          last: {
            profile_id: "p1",
            status: "in_corso",
            collected: 5,
            new: 2,
            scored: 1,
          } as never,
        }}
      />,
    )
    const box = m.container.querySelector("[data-testid=ricerca-in-corso]")
    expect(box?.textContent).toContain("Ricerca in corso")
    expect(
      box?.querySelector("[role=progressbar]")?.getAttribute("aria-valuenow"),
    ).toBe("40")
    expect(box?.querySelector("[data-slot=phases]")).toBeNull() // le fasi stanno nei dettagli
    expect(box?.textContent).toContain("fonti 1 di 3")
    expect(box?.textContent).toContain("raccolti")
    const details = Array.from(m.container.querySelectorAll("button")).find(
      (b) => b.textContent?.includes("Dettagli della ricerca"),
    )
    expect(details).toBeDefined()
    act(() => details?.click())
    await flush()
    const dialog = document.querySelector("[role=dialog]")
    expect(dialog?.textContent).toContain("Dettagli della ricerca")
    expect(dialog?.querySelector("[data-slot=phases]")?.children.length).toBe(2)
    m.unmount()
  })

  test("vuoto: invita ad avviare la prima ricerca", async () => {
    const m = await mountInRouter(<JobsView {...base} jobs={[]} />)
    expect(m.container.textContent).toContain("Nessun annuncio ancora")
    expect(rows(m.container).length).toBe(0)
    m.unmount()
  })

  test("errore: avviso con «Riprova» che richiama il caricamento", async () => {
    let retried = 0
    const m = await mountInRouter(
      <JobsView
        {...base}
        jobs={undefined}
        error={new Error("Errore di prova")}
        onRetry={() => retried++}
      />,
    )
    const alert = m.container.querySelector("[data-testid=errore-pagina]")
    expect(alert?.textContent).toContain("Non riesco a caricare gli annunci")
    const retry = Array.from(alert?.querySelectorAll("button") ?? []).find(
      (b) => b.textContent?.trim() === "Riprova",
    )
    act(() => retry?.click())
    expect(retried).toBe(1)
    m.unmount()
  })
})
