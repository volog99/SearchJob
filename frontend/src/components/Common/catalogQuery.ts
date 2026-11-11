import { CatalogService } from "@/client"
import { K } from "@/lib/queryKeys"

// Una sola chiave di cache per elenco, condivisa da CatalogPicker e dalle pagine che leggono le voci.
export const catalogQuery = (
  type: string,
  q = "",
  provider = "",
  limit = 50,
) => ({
  queryKey: [K.catalog, type, q, provider, limit],
  queryFn: () =>
    CatalogService.readCatalog({
      path: { tipo: type },
      query: { q, limit, provider: provider || null },
    }).then((r) => r.data),
  staleTime: 5 * 60_000,
})
