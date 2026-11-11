import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { NotesService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const KIND: Record<string, string> = {
  job: "Annuncio",
  application: "Candidatura",
  contact: "Contatto",
}

/** «Collega a…»: il pezzo selezionato va su un annuncio, una candidatura o un contatto. */
export default function LinkDialog({
  profileId,
  snippet,
  anchor,
  open,
  onOpenChange,
}: {
  profileId: string
  snippet: string
  anchor: number
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const [q, setQ] = useState("")
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const found = useQuery({
    queryKey: [K.noteTargets, profileId, q],
    queryFn: () =>
      NotesService.searchTargets({
        path: { profile_id: profileId },
        query: { q },
      }).then((r) => r.data),
    enabled: open && q.trim().length > 1,
  })
  const save = useMutation({
    mutationFn: (t: { kind: "job" | "application" | "contact"; id: string }) =>
      NotesService.createLink({
        path: { profile_id: profileId },
        body: { target_kind: t.kind, target_id: t.id, snippet, anchor },
      }),
    onSuccess: () => {
      showSuccessToast("Collegato")
      queryClient.invalidateQueries({ queryKey: [K.noteLinks] })
      setQ("")
      onOpenChange(false)
    },
    onError: handleError.bind(showErrorToast),
  })
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent aria-describedby={undefined}>
        <DialogHeader>
          <DialogTitle>Collega a…</DialogTitle>
        </DialogHeader>
        <blockquote className="border-l-2 pl-2 text-sm text-muted-foreground">
          {snippet}
        </blockquote>
        <Input
          autoFocus
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Cerca annuncio, candidatura o contatto"
        />
        <div className="flex flex-col gap-1">
          {(found.data ?? []).map((t) => (
            <Button
              key={`${t.kind}-${t.id}`}
              variant="ghost"
              className="justify-start"
              aria-label={t.label}
              onClick={() =>
                save.mutate({
                  kind: t.kind as "job" | "application" | "contact",
                  id: t.id,
                })
              }
            >
              <span className="text-xs text-muted-foreground">
                {KIND[t.kind]}
              </span>
              {t.label}
            </Button>
          ))}
          {found.data?.length === 0 && (
            <p className="text-sm text-muted-foreground">Nessun risultato.</p>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}
