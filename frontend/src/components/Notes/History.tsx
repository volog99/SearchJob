import { useMutation, useQuery } from "@tanstack/react-query"

import { NotesService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

const label = (day: string) =>
  new Date(`${day}T12:00:00`).toLocaleDateString("it-IT")

/** «Cronologia»: versioni giornaliere degli ultimi 30 giorni, con anteprima e «Ripristina». */
export default function History({
  profileId,
  open,
  onOpenChange,
  onRestored,
}: {
  profileId: string
  open: boolean
  onOpenChange: (open: boolean) => void
  onRestored: (content: string, version: number) => void
}) {
  const { showErrorToast } = useCustomToast()
  const days = useQuery({
    queryKey: ["note-versions", profileId],
    queryFn: () =>
      NotesService.listVersions({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: open,
  })
  const restore = useMutation({
    mutationFn: (day: string) =>
      NotesService.restoreVersion({
        path: { profile_id: profileId, day },
      }).then((r) => r.data),
    onSuccess: (note) => {
      if (note) onRestored(note.content, note.version)
      onOpenChange(false)
    },
    onError: handleError.bind(showErrorToast),
  })
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent aria-describedby={undefined}>
        <DialogHeader>
          <DialogTitle>Cronologia</DialogTitle>
        </DialogHeader>
        {!days.data?.length && (
          <p className="text-sm text-muted-foreground">
            Ancora nessuna versione: se ne salva una al giorno, per 30 giorni.
          </p>
        )}
        {(days.data ?? []).map((v) => (
          <div
            key={v.day}
            className="flex flex-col gap-1 border-b pb-2 text-sm"
          >
            <div className="flex items-center justify-between">
              <span className="font-medium">{label(v.day)}</span>
              <Button
                size="sm"
                variant="outline"
                aria-label={`Ripristina ${label(v.day)}`}
                onClick={() => {
                  if (
                    window.confirm(
                      "Ripristinare questa versione? Il testo attuale resta nella cronologia di oggi.",
                    )
                  )
                    restore.mutate(v.day)
                }}
              >
                Ripristina
              </Button>
            </div>
            <p className="line-clamp-3 whitespace-pre-wrap text-muted-foreground">
              {v.content.slice(0, 200)}
            </p>
          </div>
        ))}
      </DialogContent>
    </Dialog>
  )
}
