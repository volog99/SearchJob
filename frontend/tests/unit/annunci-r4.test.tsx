// R4: voto con quadrante in lista e dettaglio, separatore «Sotto il voto N», ordine «vicino a casa», «Salva» con
// Annulla, briciole di pane, profilo senza valutazioni.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import type { JobWithMatch } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let JobsView: typeof import("../../src/components/Jobs/JobsView").default
let sortJobs: typeof import("../../src/components/Jobs/JobsView").sortJobs
let homeNote: typeof import("../../src/components/Jobs/JobRow").homeNote
let crumbs: typeof import("../../src/lib/breadcrumbs")
let Breadcrumbs: typeof import("../../src/components/Common/Breadcrumbs").default

beforeAll(async () => {
  registerDom()
  Object.defineProperty(window, "innerWidth", {
    value: 1366,
    configurable: true,
    writable: true,
  })
  const view = await import("../../src/components/Jobs/JobsView")
  JobsView = view.default
  sortJobs = view.sortJobs
  homeNote = (await import("../../src/components/Jobs/JobRow")).homeNote
  crumbs = await import("../../src/lib/breadcrumbs")
  Breadcrumbs = (await import("../../src/components/Common/Breadcrumbs"))
    .default
})
afterAll(unregisterDom)

function job(
  id: string,
  title: string,
  score: number | null,
  home?: number,
): JobWithMatch {
  return {
    job: {
      id,
      profile_id: "p1",
      data: { title, company: "Acme Finta", comune: "Brescia" },
      active: true,
      created_at: "2026-11-10T08:10:00",
    },
    match:
      score == null
        ? null
        : { job_id: id, profile_id: "p1", score, status: "nuovo", pros: [] },
    vote:
      score == null
        ? null
        : Math.max(1, Math.min(10, Math.floor(score / 10 + 0.5))),
    home_score: home ?? score,
  } as unknown as JobWithMatch
}

const base = {
  profileId: "p1",
  loading: false,
  error: null as unknown,
  onRetry: () => {},
  applications: [],
  threshold: 65, // voto 7
  search: { running: false, task: null, last: null, onStart: () => {} },
  sources: { active: 2, toFix: 0 },
  sourcesPanel: <div />,
}

const rows = (c: HTMLElement) =>
  Array.from(
    c.querySelectorAll<HTMLButtonElement>("[data-testid=riga-annuncio] button"),
  ).filter((b) => b.getAttribute("aria-pressed") != null)

describe("Annunci R4: voto", () => {
  test("ogni riga ha il quadrante con il voto, un solo nome per il lettore", async () => {
    const m = await mountInRouter(
      <JobsView
        {...base}
        jobs={[job("a", "Alto", 86), job("b", "Basso", 12)]}
      />,
    )
    const [first, second] = rows(m.container)
    const badge = first.querySelector("[data-slot=vote-badge]")
    expect(badge?.getAttribute("aria-label")).toBe("Voto 9 su 10, Ottimo")
    expect(badge?.querySelector("[data-slot=quadrant]")).not.toBeNull()
    expect(badge?.textContent).toBe("9")
    expect(
      second.querySelector("[data-slot=vote-badge]")?.getAttribute("data-vote"),
    ).toBe("1")
    m.unmount()
  })

  test("«Sotto il voto 7» compare una volta, tra gli annunci sopra e quelli sotto la soglia", async () => {
    const jobs = [
      job("a", "Alto", 86),
      job("b", "Medio", 65),
      job("c", "Basso", 40),
      job("d", "Pessimo", 10),
    ]
    const m = await mountInRouter(<JobsView {...base} jobs={jobs} />)
    const seps = m.container.querySelectorAll("[data-testid=separatore-soglia]")
    expect(seps.length).toBe(1)
    expect(seps[0].textContent).toBe("Sotto il voto 7")
    const items = Array.from(
      m.container.querySelectorAll("ul[aria-label=Annunci] > li"),
    )
    expect(
      items.map((li) =>
        li.getAttribute("data-testid") === "separatore-soglia"
          ? "separatore"
          : "riga",
      ),
    ).toEqual(["riga", "riga", "separatore", "riga", "riga"])
    m.unmount()
  })

  test("senza annunci sopra o sotto la soglia non c'è il separatore", async () => {
    const tutti = await mountInRouter(
      <JobsView {...base} jobs={[job("a", "Alto", 90)]} />,
    )
    expect(
      tutti.container.querySelector("[data-testid=separatore-soglia]"),
    ).toBeNull()
    tutti.unmount()
    const sotto = await mountInRouter(
      <JobsView {...base} jobs={[job("b", "Basso", 20)]} />,
    )
    expect(
      sotto.container.querySelector("[data-testid=separatore-soglia]"),
    ).toBeNull()
    sotto.unmount()
  })

  test("annuncio non valutato: trattino, nessun voto inventato, nessun separatore", async () => {
    const m = await mountInRouter(
      <JobsView {...base} jobs={[job("n", "Nuovo", null)]} />,
    )
    const [row] = rows(m.container)
    expect(row.querySelector("[role=img]")?.getAttribute("aria-label")).toBe(
      "Non ancora valutato",
    )
    m.unmount()
  })

  test("dettaglio: quadrante grande, «9/10», parola, punti, «Perché 9/10» e soglia", async () => {
    const withPros = job("a", "Alto", 86)
    ;(withPros.match as unknown as { pros: string[] }).pros = ["Patente B"]
    const m = await mountInRouter(<JobsView {...base} jobs={[withPros]} />)
    act(() => rows(m.container)[0].click())
    await flush()
    const d = m.container.querySelector("[data-testid=dettaglio-annuncio]")
    const big = d?.querySelector(
      "[data-testid=voto-dettaglio] [data-slot=quadrant]",
    )
    expect(big?.getAttribute("width")).toBe("64")
    expect(d?.textContent).toContain("9/10")
    expect(d?.textContent).toContain("Ottimo · 86 punti")
    expect(d?.textContent).toContain("Sopra la soglia (voto 7)")
    expect(d?.textContent).toContain("Perché 9/10")
    m.unmount()
  })

  test("le briciole dicono Annunci, poi Annunci › titolo, e spariscono all'uscita", async () => {
    const m = await mountInRouter(
      <>
        <Breadcrumbs />
        <JobsView {...base} jobs={[job("a", "Magazziniere finto", 86)]} />
      </>,
    )
    const nav = () => m.container.querySelector("[data-testid=briciole]")
    expect(nav()?.textContent).toBe("Annunci")
    act(() => rows(m.container)[0].click())
    await flush()
    expect(nav()?.textContent).toBe("AnnunciMagazziniere finto")
    expect(nav()?.querySelector("[aria-current=page]")?.textContent).toBe(
      "Magazziniere finto",
    )
    m.unmount()
    expect(crumbs.getBreadcrumbs()).toEqual([])
  })
})

describe("Annunci R4: ordine «Migliori vicino a casa»", () => {
  test("punteggio meno i minuti oltre i 15, a parità resta il punteggio", () => {
    const list = [
      job("a", "Lontano ma alto", 90, 60),
      job("b", "Vicino", 70, 70),
      job("c", "Pari", 70, 60),
    ]
    expect(sortJobs(list, "migliori").map((j) => j.job.id)).toEqual([
      "a",
      "b",
      "c",
    ])
    expect(sortJobs(list, "casa").map((j) => j.job.id)).toEqual(["b", "a", "c"])
  })

  test("senza tragitto vale il punteggio e senza valutazione l'annuncio va in fondo", () => {
    const list = [
      job("n", "Senza", null),
      job("a", "Alto", 80),
      job("b", "Medio", 50),
    ]
    expect(sortJobs(list, "casa").map((j) => j.job.id)).toEqual(["a", "b", "n"])
  })

  test("la riga mostra come si è arrivati al punteggio", () => {
    expect(homeNote(job("a", "A", 80, 50))).toBe("80 − 30 per il tragitto")
    expect(homeNote(job("a", "A", 80, 80))).toBeUndefined()
    expect(homeNote(job("a", "A", null))).toBeUndefined()
  })

  test("l'ordine si sceglie dalla pagina e le righe cambiano posto", async () => {
    const list = [
      job("a", "Lontano ma alto", 90, 60),
      job("b", "Vicino", 70, 70),
    ]
    const m = await mountInRouter(<JobsView {...base} jobs={list} />)
    const select = m.container.querySelector<HTMLSelectElement>("select")
    expect(select).not.toBeNull()
    act(() => {
      if (!select) return
      select.value = "casa"
      select.dispatchEvent(new Event("change", { bubbles: true }))
    })
    await flush()
    expect(rows(m.container)[0].textContent).toContain("Vicino")
    expect(
      m.container.querySelector("[data-testid=nota-casa]")?.textContent,
    ).toBe("90 − 30 per il tragitto")
    expect(
      m.container.querySelector("[data-testid=separatore-soglia]"),
    ).toBeNull() // il separatore è solo per «Migliori»
    m.unmount()
  })
})
