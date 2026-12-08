// Candidature (R8b): due colonne, linguette con contatore, riga scelta con la tastiera, dettaglio a destra, stati
// vuoto, caricamento ed errore con «Riprova». Servizi finti: nessuna richiesta vera.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import { type ApplicationOut, ApplicationsService } from "../../src/client"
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
  ApplicationsService.listEvents = (() =>
    Promise.resolve({ data: [] })) as never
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
    location: "Bologna",
    recipient: "hr@acme-finta.it",
    channel: "email",
    status,
    reason: null,
    sent_at: status === "anteprima" ? null : "2026-11-06T14:48:00",
    attachments: ["cv.pdf"],
    ...extra,
  } as unknown as ApplicationOut
}

const APPS = [
  app("a1", "Magazziniere finto", "inviata"),
  app("a2", "Carrellista notturno", "colloquio", {
    interview_at: "2099-11-20T10:00:00",
  }),
  app("a3", "Commesso finto", "risposta"),
  app("a4", "Operaio finto", "serve_intervento", {
    reason: "destinatario mancante",
    sent_at: null,
  }),
  app("a5", "Cuoco chiuso", "rifiutata"),
]

const base = {
  profileId: "p1",
  view: "elenco" as const,
  onView: (_v: string) => {},
  filter: "tutte" as const,
  onFilter: (_f: string) => {},
  apps: APPS,
  loading: false,
  error: null as unknown,
  onRetry: () => {},
  open: null as string | null,
  onOpen: (_id: string | null) => {},
}

const tabs = (c: HTMLElement, label: string) =>
  Array.from(
    c.querySelectorAll<HTMLButtonElement>(`[aria-label='${label}'] [role=tab]`),
  )
const texts = (els: Element[]) =>
  els.map((t) => t.textContent?.replace(/\s+/g, " ").trim())

describe("Candidature: due colonne", () => {
  test("titolo, sottotitolo con ciò che c'è e le quattro linguette con i contatori", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} />)
    expect(m.container.querySelector("h1")?.textContent).toBe("Candidature")
    expect(m.container.textContent).toContain(
      "4 inviate · 3 risposte: un colloquio",
    )
    expect(texts(tabs(m.container, "Quali candidature"))).toEqual([
      "Tutte 5",
      "Da fare entro domani 2",
      "In attesa di risposta 2",
      "Chiuse 1",
      "Inviate da solo 0",
    ])
    expect(texts(tabs(m.container, "Vista delle candidature"))).toEqual([
      "Elenco",
      "Bacheca",
    ])
    m.unmount()
  })

  test("a destra c'è sempre una candidatura: la prima, o quella dell'indirizzo", async () => {
    const first = await mountInRouter(<ApplicationsPage {...base} />)
    const pane = first.container.querySelector(
      "aside[aria-label='Candidatura selezionata']",
    )
    expect(pane?.querySelector("h2")?.textContent).toBe("Magazziniere finto")
    first.unmount()
    const second = await mountInRouter(<ApplicationsPage {...base} open="a3" />)
    expect(
      second.container.querySelector(
        "aside[aria-label='Candidatura selezionata'] h2",
      )?.textContent,
    ).toBe("Commesso finto")
    expect(
      second.container
        .querySelector("tr[aria-current=true]")
        ?.textContent?.includes("Commesso finto"),
    ).toBe(true)
    second.unmount()
  })

  test("elenco: Annuncio, Stato, Prossimo passo, Inviata, Canale e «N in questa vista»", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} />)
    const view = m.container.querySelector("[data-testid=vista-elenco]")
    expect(
      Array.from(view?.querySelectorAll("th") ?? []).map((h) => h.textContent),
    ).toEqual(["Annuncio", "Stato", "Prossimo passo", "Inviata", "Canale"])
    expect(view?.textContent).toContain("Acme Finta")
    expect(view?.textContent).toContain("06/11/2026")
    expect(view?.querySelector("[data-status='colloquio']")).not.toBeNull()
    expect(view?.textContent).toContain("5 in questa vista")
    m.unmount()
  })

  test("la linguetta filtra l'elenco e la scelta resta", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} filter="fare" />)
    const rows = m.container.querySelectorAll("tbody tr")
    expect(rows.length).toBe(2) // risposta da leggere e candidatura ferma
    expect(m.container.textContent).toContain("2 in questa vista")
    m.unmount()
    const none = await mountInRouter(
      <ApplicationsPage {...base} apps={[APPS[0]]} filter="chiuse" />,
    )
    expect(none.container.textContent).toContain(
      "Nessuna candidatura in questa vista",
    )
    none.unmount()
  })

  test("un clic sulla riga la sceglie; le frecce passano alla successiva", async () => {
    const seen: (string | null)[] = []
    const m = await mountInRouter(
      <ApplicationsPage {...base} onOpen={(id) => seen.push(id)} />,
    )
    const rows = m.container.querySelectorAll<HTMLElement>("tbody tr")
    act(() => rows[2]?.click())
    expect(seen).toEqual(["a3"])
    const first = rows[0]?.querySelector("button") as HTMLElement
    act(() => {
      first.dispatchEvent(
        new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }),
      )
    })
    expect(seen).toEqual(["a3", "a2"])
    // in cima la freccia su non esce dall'elenco
    act(() => {
      first.dispatchEvent(
        new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true }),
      )
    })
    expect(seen[seen.length - 1]).toBe("a1")
    m.unmount()
  })

  test("«Serve il tuo intervento» sta nel dettaglio della candidatura ferma", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} open="a4" />)
    const alert = Array.from(m.container.querySelectorAll("[role=alert]")).find(
      (a) => a.textContent?.includes("Serve il tuo intervento"),
    )
    expect(alert).toBeDefined()
    expect(alert?.getAttribute("data-variant")).toBe("warning")
    expect(alert?.textContent).toContain("destinatario mancante")
    m.unmount()
  })

  test("le azioni del dettaglio dipendono dallo stato", async () => {
    const draft = app("d1", "Bozza finta", "anteprima")
    const m = await mountInRouter(<ApplicationsPage {...base} apps={[draft]} />)
    const names = Array.from(
      m.container.querySelectorAll("aside button, aside a"),
    ).map((b) => b.textContent?.trim())
    expect(names).toContain("Controlla e invia")
    expect(names).toContain("Apri il CV")
    expect(names).toContain("Elimina bozza")
    m.unmount()
    const interview = await mountInRouter(
      <ApplicationsPage {...base} open="a2" />,
    )
    expect(
      Array.from(interview.container.querySelectorAll("aside a")).map((a) =>
        a.textContent?.trim(),
      ),
    ).toContain("Prepara il colloquio")
    interview.unmount()
  })

  test("«Candidati da un annuncio» e «Aggiungi» sono in testata", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} />)
    const header = m.container.querySelector("[data-slot=page-header]")
    const names = Array.from(header?.querySelectorAll("a, button") ?? []).map(
      (b) => b.textContent?.trim(),
    )
    expect(names).toContain("Candidati da un annuncio")
    expect(names).toContain("Aggiungi")
    m.unmount()
  })

  test("il clic su una linguetta di vista chiama onView", async () => {
    const seen: string[] = []
    const m = await mountInRouter(
      <ApplicationsPage {...base} onView={(v) => seen.push(v)} />,
    )
    const board = tabs(m.container, "Vista delle candidature")[1]
    act(() => {
      // Radix attiva la linguetta al mousedown; il clic dopo la riattiverebbe
      board?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }))
    })
    await flush()
    expect([...new Set(seen)]).toEqual(["bacheca"])
    m.unmount()
  })

  test("bacheca: colonne con contatori", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} view="bacheca" />)
    expect(
      m.container.querySelector("[data-testid=vista-bacheca]"),
    ).not.toBeNull()
    expect(
      m.container.querySelectorAll("section[aria-label]").length,
    ).toBeGreaterThan(2)
    m.unmount()
  })
})

describe("Candidature: stati", () => {
  test("vuoto: «Nessuna candidatura» con «Aggiungi una candidatura» e «Vai agli annunci»", async () => {
    const m = await mountInRouter(<ApplicationsPage {...base} apps={[]} />)
    expect(m.container.textContent).toContain("Nessuna candidatura")
    expect(m.container.textContent).toContain("0 inviate")
    const empty = m.container.querySelector("[data-testid=vuoto]")
    expect(empty?.textContent).toContain("Aggiungi una candidatura")
    expect(empty?.textContent).toContain("Vai agli annunci")
    m.unmount()
  })

  test("caricamento: nessuna riga finta e il sottotitolo non dice «0 inviate»", async () => {
    const m = await mountInRouter(
      <ApplicationsPage {...base} apps={undefined} loading />,
    )
    expect(m.container.textContent).toContain("Carico le candidature…")
    expect(m.container.textContent).not.toContain("0 inviate")
    expect(m.container.querySelector("[aria-busy=true]")).not.toBeNull()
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
