// Primo avvio, passo «Il tuo CV» (C8): il documento si legge sul PC, senza AI, prima di scegliere l'AI.
import { useQuery } from "@tanstack/react-query"

import { DocumentsService } from "@/client"
import DropZone from "@/components/Profile/DropZone"
import { Button } from "@/components/ui/button"
import { profileKey } from "@/lib/queryKeys"

export function useQuickRead(profileId: string | null) {
  return useQuery({
    queryKey: profileKey(profileId, "quick-read"),
    queryFn: () =>
      DocumentsService.quickReadDocuments({
        path: { profile_id: profileId ?? "" },
      }).then((r) => r.data),
    enabled: Boolean(profileId),
    // finché c'è un documento in lettura si ricontrolla
    refetchInterval: (q) => ((q.state.data?.reading ?? 0) > 0 ? 1500 : false),
  })
}

export function readSummary(read?: {
  name?: string | null
  email?: string | null
  phone?: string | null
  patenti?: string[]
  documents: number
  reading: number
}): string | null {
  if (!read) return null
  if (read.reading > 0) return "Leggo il documento sul tuo PC…"
  if (read.documents === 0) return null
  const found = [
    read.name && "nome",
    read.email && "email",
    read.phone && "telefono",
    read.patenti?.length && `patente ${read.patenti.join(", ")}`,
  ].filter(Boolean)
  return found.length
    ? `Letto sul tuo PC, senza AI: ${found.length} ${found.length === 1 ? "dato" : "dati"}. Li controlli al passo «I tuoi dati».`
    : "Documento letto sul tuo PC, ma non ci ho trovato nome o contatti: li scrivi tu al passo «I tuoi dati»."
}

/** I dati letti, uno per riga: l'elenco che si annuncia a chi usa un lettore di schermo. */
export function foundList(read?: {
  name?: string | null
  email?: string | null
  phone?: string | null
  patenti?: string[]
  documents: number
  reading: number
}): string[] {
  if (!read || read.reading > 0 || read.documents === 0) return []
  return [
    read.name && `Nome: ${read.name}`,
    read.email && `Email: ${read.email}`,
    read.phone && `Telefono: ${read.phone}`,
    read.patenti?.length && `Patente ${read.patenti.join(", ")}`,
  ].filter((x): x is string => Boolean(x))
}

export default function CvStep({
  profileId,
  failed,
  onNext,
}: {
  profileId: string | null
  failed: boolean
  onNext: () => void
}) {
  const read = useQuickRead(profileId)
  const summary = readSummary(read.data)
  const reading = Boolean(read.data?.reading)
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-foreground-secondary">
        Parto dal tuo CV, così non lo riscrivi. Sul tuo PC, senza AI, leggo
        nome, contatti e patenti; il resto lo legge l'AI che scegli al passo
        dopo.
      </p>
      {profileId ? (
        <DropZone profileId={profileId} summary={false} firstRun />
      ) : (
        <p className="text-sm text-muted-foreground" role="status">
          {failed
            ? "Non riesco a preparare il profilo: continua, lo fai dopo dal Profilo."
            : "Preparo il profilo…"}
        </p>
      )}
      <div
        className="min-h-5 text-sm text-foreground-secondary"
        role="status"
        aria-live="polite"
        data-testid="cv-letto"
      >
        {summary}
        {foundList(read.data).length > 0 && (
          <ul className="mt-1 list-disc pl-5" aria-label="Dati letti dal CV">
            {foundList(read.data).map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="ghost" onClick={onNext} disabled={reading}>
          Non ho un CV: lo costruiamo insieme
        </Button>
        <span className="flex-1" />
        <Button onClick={onNext} disabled={reading}>
          Continua
        </Button>
      </div>
      <aside
        aria-label="Esempio di annuncio valutato"
        className="rounded-lg border p-3 text-sm"
      >
        <p className="text-muted-foreground">
          Ecco cosa ottieni: ogni annuncio con il suo punteggio e il perché
          (esempio inventato)
        </p>
        <div className="mt-2 flex items-center gap-3">
          <span className="text-3xl font-semibold tabular-nums">
            86<small className="text-base text-muted-foreground">/100</small>
          </span>
          <div className="min-w-0">
            <div className="font-semibold">Magazziniere carrellista</div>
            <div className="text-foreground-secondary">
              Rossi Logistica · 26 min in auto · 1.650 € netti
            </div>
          </div>
        </div>
        <p className="mt-2 text-foreground-secondary">
          ✓ patentino del carrello · ✓ 6 anni in magazzino · ✗ SAP non nel
          profilo
        </p>
      </aside>
    </div>
  )
}
