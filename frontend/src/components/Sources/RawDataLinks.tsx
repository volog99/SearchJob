// Dati grezzi dell'ultimo giro col browser (spec js-formati §6): download in JSON o HAR e cancellazione, nei dettagli
// tecnici della fonte. Solo il proprietario del profilo li riceve dal server.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { SourcesService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { runDownload, saveBlob } from "@/lib/download"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

const MB = 1024 * 1024

/** Dimensione del file per l'utente: KB arrotondati per eccesso, MB con un decimale. */
export function rawSize(bytes: number): string {
  if (bytes >= MB) return `${(bytes / MB).toFixed(1).replace(".", ",")} MB`
  return `${Math.max(1, Math.ceil(bytes / 1024))} KB`
}

export function useRawData(profileId: string) {
  return useQuery({
    queryKey: [K.sourcesRaw, profileId],
    queryFn: () =>
      SourcesService.listRawData({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(profileId),
  })
}

export default function RawDataLinks({
  profileId,
  sourceId,
}: {
  profileId: string
  sourceId: string
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const raw = useRawData(profileId)
  const remove = useMutation({
    mutationFn: () =>
      SourcesService.deleteRawData({ path: { source_id: sourceId } }),
    onSuccess: () => showSuccessToast("Dati grezzi cancellati"),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.sourcesRaw, profileId] }),
  })
  const found = raw.data?.find((r) => r.source_id === sourceId)
  if (!found) return null
  const download = (fmt: "json" | "har") =>
    runDownload(`grezzi:${sourceId}:${fmt}`, async () => {
      const res = await SourcesService.downloadRawData({
        path: { source_id: sourceId },
        query: { fmt },
        responseType: "blob",
      })
      saveBlob(res.data, `dati-grezzi-${sourceId.slice(0, 8)}.${fmt}`)
    })
  return (
    <span
      className="flex flex-wrap items-center gap-2 text-[13px] text-muted-foreground"
      data-testid={`dati-grezzi-${sourceId}`}
    >
      Dati grezzi dell'ultimo giro col browser ({formatDate(found.saved_at)},{" "}
      {rawSize(found.size)}, si cancellano dopo 7 giorni):
      <Button size="sm" variant="link" onClick={() => download("json")}>
        Scarica JSON
      </Button>
      <Button size="sm" variant="link" onClick={() => download("har")}>
        Scarica HAR
      </Button>
      <Button
        size="sm"
        variant="link"
        className="text-destructive"
        disabled={remove.isPending}
        onClick={() => remove.mutate()}
      >
        Cancella
      </Button>
    </span>
  )
}
