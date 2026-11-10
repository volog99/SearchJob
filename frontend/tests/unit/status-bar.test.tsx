// Barra di stato in basso (piano M3 T3.1): «Pronto» o l'attività in corso, ultimo salvataggio, connessione.
import { describe, expect, test } from "bun:test"
import { renderToStaticMarkup } from "react-dom/server"

import { StatusBarView } from "../../src/components/Common/StatusBar"

const AT = new Date("2026-11-10T13:32:00Z")

describe("StatusBarView", () => {
  test("nessuna attività: «Pronto», collegato, ruolo status, nascosta sotto md", () => {
    const html = renderToStaticMarkup(
      <StatusBarView running={[]} savedAt={null} online pageLoading={false} />,
    )
    expect(html).toContain('role="status"')
    expect(html).toContain("Pronto")
    expect(html).toContain("Collegato")
    expect(html).toMatch(/class="[^"]*hidden md:flex/)
    expect(html).not.toContain("Salvato alle")
  })

  test("un'attività in corso: nome e percentuale in mono, ultimo salvataggio", () => {
    const html = renderToStaticMarkup(
      <StatusBarView
        running={[{ label: "Ricerca annunci", progress: 60 }]}
        savedAt={AT}
        online
        pageLoading={false}
      />,
    )
    expect(html).toContain("Ricerca annunci")
    expect(html).toMatch(/font-mono[^>]*>60 %/)
    expect(html).not.toContain("Pronto")
    expect(html).toContain("Salvato alle")
    expect(html).toContain("14:32")
  })

  test("più attività: «2 attività in corso»; senza connessione", () => {
    const html = renderToStaticMarkup(
      <StatusBarView
        running={[
          { label: "Ricerca annunci", progress: 60 },
          { label: "Analisi di CV.pdf", progress: 10 },
        ]}
        savedAt={null}
        online={false}
        pageLoading={false}
      />,
    )
    expect(html).toContain("2 attività in corso")
    expect(html).toContain("Senza connessione")
  })

  test("pagina lenta: «Caricamento della pagina…» al posto di «Pronto»", () => {
    const html = renderToStaticMarkup(
      <StatusBarView running={[]} savedAt={null} online pageLoading />,
    )
    expect(html).toContain("Caricamento della pagina…")
    expect(html).not.toContain("Pronto")
  })
})
