// Link alle fonti di Transitous dove compaiono i minuti del tragitto con il modo «mezzi» (elenco, confronto, mappa):
// le regole d'uso di Transitous chiedono un link visibile a transitous.org/sources e l'attribuzione OSM.
import { useQuery } from "@tanstack/react-query"

import { ProfileDataService } from "@/client"
import { profileKey } from "@/lib/queryKeys"

const SOURCES_URL = "https://transitous.org/sources/"

/** Link solo con il modo «mezzi»; con gli altri modi o senza preferenze nulla. */
export function TransitSourcesNote({ mode }: { mode?: string | null }) {
  if (mode !== "mezzi") return null
  return (
    <a
      className="text-xs text-muted-foreground underline underline-offset-2"
      href={SOURCES_URL}
      target="_blank"
      rel="noopener noreferrer"
    >
      Tempi con i mezzi: © OpenStreetMap contributors · orari Transitous
    </a>
  )
}

/** Legge il modo dalle Preferenze (stessa query della pagina Annunci, nessuna richiesta in più). */
export function TransitSources({ profileId }: { profileId: string }) {
  const prefs = useQuery({
    queryKey: profileKey(profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({
        path: { profile_id: profileId },
      }).then((r) => r.data),
    enabled: Boolean(profileId),
  })
  return <TransitSourcesNote mode={prefs.data?.commute_mode} />
}
