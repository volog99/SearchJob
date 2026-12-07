// Media Eurostat (funzioni T2): il menu dei gruppi c'è anche quando il gruppo è dedotto dal titolo, così si corregge.
import { describe, expect, test } from "bun:test"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { renderToStaticMarkup } from "react-dom/server"

import ReferencePayRow from "../../src/components/Offers/ReferencePayRow"
import { K } from "../../src/lib/queryKeys"

const groups = [
  { code: "OC2", label: "professioni intellettuali" },
  { code: "OC3", label: "professioni tecniche" },
]

function render(data: object): string {
  const client = new QueryClient()
  client.setQueryData([K.offers, "reference", "a1", ""], data)
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <ReferencePayRow appId="a1" offerRal={null} />
    </QueryClientProvider>,
  )
}

describe("menu dei gruppi", () => {
  test("con il gruppo dedotto c'è ed è preselezionato", () => {
    const html = render({
      source: "titolo",
      groups,
      reference: {
        group: "OC3",
        label: "professioni tecniche",
        gross_year: 42419,
        net_month: 2000,
        source_url: "https://example.org",
      },
    })
    expect(html).toContain("Gruppo professionale")
    expect(html).toMatch(/<option value="OC3" selected="">/)
  })

  test("c'è anche se per il gruppo dedotto la cifra manca", () => {
    const html = render({
      source: "titolo",
      groups,
      reference: null,
      message: "Eurostat non pubblica il dato.",
    })
    expect(html).toContain("Gruppo professionale")
  })
})
