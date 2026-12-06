// Eliminazione di un documento: chiede ogni volta se tenere o togliere i dati venuti da lì (spec Fase 9 §1).
import { useQuery, useQueryClient } from "@tanstack/react-query"

import { DocumentsService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { scheduleDelete } from "@/lib/pendingDelete"
import { K, refreshProfile } from "@/lib/queryKeys"

export default function DeleteDocumentDialog({
  doc,
  profileId,
  onClose,
  onDeleted,
}: {
  doc: { id: string; name: string } | null
  profileId: string
  onClose: () => void
  onDeleted?: () => void
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const items = useQuery({
    queryKey: [K.documentData, doc?.id],
    queryFn: () =>
      DocumentsService.linkedData({
        path: { document_id: doc?.id ?? "" },
      }).then((r) => r.data),
    enabled: Boolean(doc),
  })
  // F35: il documento sparisce subito, la cancellazione vera parte dopo 8 secondi e «Annulla» la ferma
  const remove = {
    isPending: false,
    mutate: (keep: boolean) => {
      if (!doc) return
      const id = doc.id
      scheduleDelete({
        id,
        title: `«${doc.name}» eliminato`,
        run: async () => {
          const res = await DocumentsService.delete({
            path: { document_id: id },
            query: { keep_data: keep },
            throwOnError: false,
          })
          // già sparito (404): niente da dire; ogni altro errore torna a chi ha chiamato
          if (res.error && res.response?.status !== 404) throw res.error
        },
        keepalive: { url: `/api/v1/documents/${id}?keep_data=${keep}` },
        onError: (e) => showErrorToast(errorText(e)),
        onSettled: () => refreshProfile(queryClient, profileId),
      })
      onDeleted?.()
      onClose()
    },
  }
  const list = items.data ?? []
  return (
    <Dialog open={Boolean(doc)} onOpenChange={(o) => !o && onClose()}>
      <DialogContent data-testid="elimina-documento">
        <DialogHeader>
          <DialogTitle>Eliminare «{doc?.name}»?</DialogTitle>
          <DialogDescription>
            Sparisce subito: hai 8 secondi per annullare dall'avviso. Dopo, il
            file è cancellato per sempre.
          </DialogDescription>
        </DialogHeader>
        {list.length > 0 ? (
          <div className="flex flex-col gap-1 text-sm">
            <span className="font-medium">
              Dati del profilo venuti da questo documento:
            </span>
            <ul className="list-disc pl-5 text-muted-foreground">
              {list.map((i) => (
                <li key={`${i.section}-${i.index}`}>{i.label}</li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            Nessun dato del profilo viene da questo documento.
          </p>
        )}
        <DialogFooter className="flex-wrap gap-2">
          <Button variant="outline" onClick={onClose}>
            Annulla
          </Button>
          {list.length > 0 && (
            <Button
              variant="destructive"
              disabled={remove.isPending}
              onClick={() => remove.mutate(false)}
            >
              Togli anche questi dati
            </Button>
          )}
          <Button
            variant={list.length ? "default" : "destructive"}
            disabled={remove.isPending || items.isLoading}
            onClick={() => remove.mutate(true)}
          >
            {list.length ? "Tieni i dati nel profilo" : "Elimina"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
