// Pagine restanti (piano M7): stato vuoto, errore con «Riprova» e caricamento condivisi
// (QueryState), intestazione comune, menu Impostazioni, selettore file sobrio.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { act } from "react"

import QueryState from "../../src/components/Common/QueryState"
import { mount, registerDom, unregisterDom } from "./dom"
import { mountInRouter } from "./router"

const SRC = join(import.meta.dir, "../../src")
const source = (p: string) => readFileSync(join(SRC, p), "utf8")

describe("QueryState", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("errore: «Non riesco a caricare …» e «Riprova» richiama la lettura", async () => {
    let retried = 0
    // PageError legge lo stato della rete: serve il QueryClient del router di prova
    const view = await mountInRouter(
      <QueryState
        what="gli errori registrati"
        error={new Error("500")}
        onRetry={() => retried++}
      >
        <p>contenuto</p>
      </QueryState>,
    )
    expect(view.container.textContent).toContain(
      "Non riesco a caricare gli errori registrati",
    )
    expect(view.container.textContent).not.toContain("contenuto")
    const retry = [...view.container.querySelectorAll("button")].find(
      (b) => b.textContent === "Riprova",
    )
    act(() => retry?.click())
    expect(retried).toBe(1)
    view.unmount()
  })

  test("vuoto: titolo e descrizione, nessuna tabella", () => {
    const view = mount(
      <QueryState
        what="gli utenti"
        onRetry={() => undefined}
        empty
        emptyTitle="Nessun utente"
        emptyDescription="Aggiungi il primo utente con «Nuovo utente»."
      >
        <table />
      </QueryState>,
    )
    expect(view.container.querySelector('[data-testid="vuoto"]')).not.toBeNull()
    expect(view.container.textContent).toContain("Nessun utente")
    expect(view.container.querySelector("table")).toBeNull()
    view.unmount()
  })

  test("in caricamento: scheletro, poi il contenuto", () => {
    const view = mount(
      <QueryState what="i contatti" onRetry={() => undefined} loading>
        <p>contenuto</p>
      </QueryState>,
    )
    expect(
      view.container.querySelector('[data-testid="in-caricamento"]'),
    ).not.toBeNull()
    expect(view.container.textContent).not.toContain("contenuto")
    view.unmount()
    const ready = mount(
      <QueryState what="i contatti" onRetry={() => undefined}>
        <p>contenuto</p>
      </QueryState>,
    )
    expect(ready.container.textContent).toBe("contenuto")
    ready.unmount()
  })
})

describe("pagine M7: intestazione e stati condivisi", () => {
  const pages = {
    aziende: source("routes/_layout/aziende.tsx"),
    contatti: source("routes/_layout/contatti.tsx"),
    obblighi: source("routes/_layout/obblighi.tsx"),
    collegamenti: source("routes/_layout/collegamenti.tsx"),
    admin: source("routes/_layout/admin.tsx"),
    // R9b: «Impostazioni» sta nelle briciole; l'h1 è il titolo della sezione, nella testata comune
    settings: source("components/Settings/SettingsUi.tsx"),
  }
  // R10b: Utenti ed Errori sono linguette di /admin (`errori.tsx` rimanda soltanto)
  const errori = source("components/AgentErrors/ErrorsPanel.tsx")
  const utenti = source("components/Admin/UsersPanel.tsx")
  test("ogni pagina usa PageHeader (h1 + riga attenuata)", () => {
    for (const [name, page] of Object.entries(pages))
      expect(page, name).toContain("<PageHeader")
  })
  test("le pagine con dati usano QueryState con il «cosa» in italiano", () => {
    expect(errori).toContain('what="gli errori registrati"')
    expect(utenti).toContain('what="gli utenti"')
    expect(pages.contatti).toContain('what="i contatti"')
    expect(pages.obblighi).toContain('what="gli obblighi"')
  })
  test("Obblighi: riquadro «Prossima scadenza» con la data in mono", () => {
    // il riquadro è in un componente da S5 (pagina divisa per sezione)
    expect(source("components/Obligations/NextDue.tsx")).toMatch(
      /Prossima scadenza[\s\S]{0,600}font-mono/,
    )
  })
  test("Errori: filtro di stato a segmenti", () => {
    expect(errori).toContain('aria-label="Filtra per stato"')
  })
  test("Utenti: la tabella condivisa", () => {
    expect(utenti).toContain("<DataTable")
  })
  test("Impostazioni: voce attiva con aria-current e barra a sinistra", () => {
    const menu = source("components/Settings/SectionMenu.tsx")
    expect(menu).toContain('"aria-current": "page"')
    expect(menu).toMatch(/activeProps[\s\S]{0,200}border-l-2/)
  })
})

describe("selettore file sobrio", () => {
  test("input nativo nascosto, pulsante «Scegli file» e nome del file accanto", () => {
    const picker = source("components/Common/FilePicker.tsx")
    expect(picker).toContain("sr-only")
    expect(picker).toContain("Scegli file")
    expect(picker).toContain('variant="secondary"')
    for (const p of [
      "components/Settings/GeneralSection.tsx",
      "components/Settings/PluginsSection.tsx",
      "components/CvStudio/PreviewControls.tsx", // la foto è nei comandi dell'anteprima (R6)
    ])
      expect(source(p), p).toContain("<FilePicker")
  })
})
