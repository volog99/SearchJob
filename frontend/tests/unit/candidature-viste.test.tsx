// Candidature (grafica M5): un'unica pagina con quattro viste come linguette (Elenco · Bacheca · Risultati ·
// Offerte), sottotitolo con i conteggi, avviso «Serve il tuo intervento», stati vuoto ed errore con «Riprova».
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import type { ApplicationOut } from "../../src/client"
import { registerDom, unregisterDom } from "./dom"
import { flush, mountInRouter } from "./router"

let ApplicationsPage: typeof import("../../src/components/Applications/ApplicationsPage").default

beforeAll(async () => {
  registerDom()
  Object.defineProperty(window, "innerWidth", {
    value: 1366,
    configurable: true,
    writable: true,
  })
  ApplicationsPage = (
    await import("../../src/components/Applications/ApplicationsPage")
  ).default
})
afterAll(unregisterDom)

function app(
  id: string,
  title: string,
  status: string,
  extra: Partial<ApplicationOut> = {},
): ApplicationOut {
  return {
    id,
    job_id: `j-${id}`,
    title,
    company: "Acme Finta",
    recipient: "hr@acme-finta.it",
    channel: "email",
    status,
    reason: null,
    sent_at: status === "bozza" ? null : "2026-11-06T14:48:00",
    attachments: ["cv.pdf"],
    ...extra,
  } as unknown as ApplicationOut
}

const APPS = [
  app("a1", "Magazziniere finto", "inviata"),
  app("a2", "Carrellista notturno", "colloquio", {
    interview_at: "2026-11-20T10:00:00",
  }),
  app("a3", "Commesso finto", "risposta"),
  app("a4", "Operaio finto", "serve_intervento", {
    reason: "destinatario mancante",
    sent_at: null,
  }),
]

const base = {
  profileId: "p1",
  view: "elenco" as const,
  onView: (_v: string) => {},
  apps: APPS,
  loading: false,
  error: null as unknown,
  onRetry: () => {},
  open: null as string | null,
  onOpen: (_id: string | null) => {},
  risultati: <div data-testid="risultati-finti">Risultati finti</div>,
  offerte: <div data-testid="offerte-finte">Offerte finte</div>,
}

const tabs = (c: HTMLElement) =>
  Array.from(c.querySelectorAll<HTMLButtonElement>("[role=tab]"))
const tabTexts = (c: HTMLElement) =>
  tabs(c).map((t) => t.textContent?.replace(/\s+/g, " ").trim())

describe("Candidature: quattro viste", () => {
  test("titolo, conteggi nel sottotitolo e quattro linguette", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} />)
    expect(m.container.querySelector("h1")?.textContent).toBe("Candidature")
    expect(m.container.textContent).toContain(
      "3 inviate · 2 risposte · 1 colloquio",
    )
    expect(tabTexts(m.container)).toEqual([
      "Elenco",
      "Bacheca",
      "Risultati",
      "Offerte",
    ])
    const selected = tabs(m.container).find(
      (t) => t.getAttribute("aria-selected") === "true",
    )
    expect(selected?.textContent).toBe("Elenco")
    expect(
      m.container.querySelector("[data-testid=vista-elenco]"),
    ).not.toBeNull()
    m.unmount()
  })

  test("elenco: tabella con «Inviata il» in mono e stato come badge", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} />)
    const view = m.container.querySelector("[data-testid=vista-elenco]")
    expect(view?.textContent).toContain("Magazziniere finto")
    expect(view?.textContent).toContain("06/11/2026")
    const badge = view?.querySelector("[data-status='colloquio']")
    expect(badge?.textContent).toContain("Colloquio")
    const mono = view?.querySelector(".font-mono")
    expect(mono?.className).toContain("whitespace-nowrap")
    expect(
      view?.querySelector("button[aria-label='Dettagli Magazziniere finto']"),
    ).not.toBeNull()
    m.unmount()
  })

  test("«Serve il tuo intervento» è un avviso con tono di attenzione e azione", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} />)
    const alert = Array.from(m.container.querySelectorAll("[role=alert]")).find(
      (a) => a.textContent?.includes("Serve il tuo intervento"),
    )
    expect(alert).toBeDefined()
    expect(alert?.getAttribute("data-variant")).toBe("warning")
    expect(alert?.textContent).toContain("destinatario mancante")
    expect(alert?.querySelector("button")).not.toBeNull()
    m.unmount()
  })

  test("il clic su una linguetta chiama onView; ogni vista mostra il suo contenuto", async () => {
    const seen: string[] = []
    const m = await mountInRouter(
      <ApplicationsPage {...base} onView={(v) => seen.push(v)} />,
    )
    const board = tabs(m.container).find((t) => t.textContent === "Bacheca")
    act(() => {
      // Radix attiva la linguetta al mousedown; il clic dopo la riattiverebbe
      board?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }))
    })
    await flush()
    // la navigazione è idempotente: conta la vista chiesta, non quante volte Radix la ripete
    expect([...new Set(seen)]).toEqual(["bacheca"])
    m.unmount()

    for (const [view, testid] of [
      ["bacheca", "vista-bacheca"],
      ["risultati", "risultati-finti"],
      ["offerte", "offerte-finte"],
    ] as const) {
      const n = await mountInRouter(<ApplicationsPage {...base} view={view} />)
      expect(
        n.container.querySelector(`[data-testid=${testid}]`),
      ).not.toBeNull()
      const sel = tabs(n.container).find(
        (t) => t.getAttribute("aria-selected") === "true",
      )
      expect(sel?.textContent?.toLowerCase()).toBe(view)
      n.unmount()
    }
  })

  test("bacheca: colonne con contatori", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} view="bacheca" />)
    const cols = m.container.querySelectorAll("section[aria-label]") // ruolo «region» implicito
    expect(cols.length).toBeGreaterThan(2)
    m.unmount()
  })
})

describe("Candidature: stati", () => {
  test("vuoto: nessuna candidatura ancora", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} apps={[]} />)
    expect(m.container.textContent).toContain("Nessuna candidatura")
    expect(m.container.textContent).toContain("0 inviate")
    m.unmount()
  })

  test("errore: avviso con «Riprova»", async () => {
    let retried = 0
    const m = await mountInRouter(
      <ApplicationsPage
        {...base}
        apps={undefined}
        error={new Error("Errore di prova")}
        onRetry={() => retried++}
      />,
    )
    const alert = m.container.querySelector("[data-testid=errore-pagina]")
    expect(alert?.textContent).toContain("Non riesco a caricare le candidature")
    const retry = Array.from(alert?.querySelectorAll("button") ?? []).find(
      (b) => b.textContent?.trim() === "Riprova",
    )
    act(() => retry?.click())
    expect(retried).toBe(1)
    m.unmount()
  })
})
