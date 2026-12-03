// Avviso «interfaccia non aggiornata» dopo una build fallita all'avvio (stabilizzazione S2, errore 290).
import { describe, expect, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { renderToStaticMarkup } from "react-dom/server"

import type { StartupStatus } from "../../src/client"
import StaleInterfaceBanner from "../../src/components/Common/StaleInterfaceBanner"
import { K } from "../../src/lib/queryKeys"

function render(status: StartupStatus | undefined) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  })
  if (status) qc.setQueryData([K.startupStatus], status)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <StaleInterfaceBanner />
    </QueryClientProvider>,
  )
}

describe("StaleInterfaceBanner", () => {
  test("build fallita → avviso con data e registro da guardare", () => {
    const html = render({
      interface_stale: true,
      since: "2026-12-03T09:00:00Z",
    })
    expect(html).toContain('role="status"')
    expect(html).toContain("Interfaccia non aggiornata")
    expect(html).toContain("03/12/2026, 10:00")
    expect(html).toContain("data\\logs\\avvio.log")
  })

  test("senza data leggibile l'avviso resta", () => {
    const html = render({ interface_stale: true, since: null })
    expect(html).toContain("Interfaccia non aggiornata")
  })

  test("ripristino da completare → chiede di riavviare (errori 451 e 455)", () => {
    const html = render({
      interface_stale: false,
      since: null,
      restore_incomplete: true,
    })
    // un testo che vale sia per lo schema vecchio sia per il database rimasto in attesa
    expect(html).toContain(
      "Riavvia SearchJob per completare il ripristino del database.",
    )
    expect(html).not.toContain("va aggiornato alla versione")
    expect(html).not.toContain("Interfaccia non aggiornata")
  })

  test("interfaccia aggiornata o stato non ancora arrivato → niente", () => {
    expect(render({ interface_stale: false, since: null })).toBe("")
    expect(render(undefined)).toBe("")
  })
})
