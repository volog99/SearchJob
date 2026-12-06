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
    ? `Letto sul tuo PC, senza AI: ${found.join(", ")}. Li controlli al passo «I dati letti».`
    : "Documento letto sul tuo PC, ma non ci ho trovato nome o contatti: li scrivi tu al passo «I dati letti»."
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
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm">
        Carica il tuo CV: lo leggo qui sul tuo PC, senza AI. Se non ce l'hai
        adesso, puoi farlo dopo dal Profilo.
      </p>
      {profileId ? (
        <DropZone profileId={profileId} summary={false} />
      ) : (
        <p className="text-sm text-muted-foreground" role="status">
          {failed
            ? "Non riesco a preparare il profilo: continua, lo fai dopo dal Profilo."
            : "Preparo il profilo…"}
        </p>
      )}
      <p
        className="min-h-5 text-sm text-foreground-secondary"
        role="status"
        data-testid="cv-letto"
      >
        {summary}
      </p>
      <div className="flex gap-2">
        <Button onClick={onNext} disabled={read.data?.reading ? true : false}>
          Continua
        </Button>
        <Button variant="ghost" onClick={onNext}>
          Lo faccio dopo
        </Button>
      </div>
    </div>
  )
}
