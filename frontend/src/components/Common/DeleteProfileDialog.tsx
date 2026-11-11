// Seconda finestra di «Gestisci profili»: cosa si perde e conferma scrivendo il nome (spec 2026-11-10 §2).
// Forma ispirata al «Text Confirm Dialog» del design system di Supabase (solo idea, nessun codice copiato).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { toast } from "sonner"

import { ProfilesService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import {
  confirmMatches,
  nextActive,
  profileLabel,
  summaryText,
} from "@/components/Common/profileManage"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import { setActiveProfile } from "@/hooks/useActiveProfile"
import { errorText } from "@/lib/errorText"
import { K, PROFILES_KEY } from "@/lib/queryKeys"

type Named = { id?: string | null; name?: string | null }

export default function DeleteProfileDialog({
  profile,
  profiles,
  activeId,
  onClose,
}: {
  profile: Named & { id: string }
  profiles: Named[]
  activeId: string | null | undefined
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const [typed, setTyped] = useState("")
  const label = profileLabel(profile)
  const summary = useQuery({
    queryKey: [K.profileDeleteSummary, profile.id],
    queryFn: () =>
      ProfilesService.deleteSummary({ path: { profile_id: profile.id } }).then(
        (r) => r.data,
      ),
  })
  const done = () => {
    const next = nextActive(profiles, profile.id, activeId)
    if (next) setActiveProfile(next)
    queryClient.cancelQueries({
      predicate: (q) => q.queryKey.includes(profile.id),
    })
    queryClient.removeQueries({
      predicate: (q) => q.queryKey.includes(profile.id),
    })
    queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
    toast.success(`Profilo «${label}» eliminato`)
    onClose()
  }
  const remove = useMutation({
    mutationFn: () =>
      ProfilesService.deleteProfile({
        path: { profile_id: profile.id },
        query: { confirm: typed.trim() },
      }),
    onSuccess: done,
    onError: (err) => {
      // doppio clic: il secondo DELETE trova il profilo già eliminato
      if ((err as { response?: { status?: number } }).response?.status === 404)
        done()
    },
  })
  const matches = confirmMatches(typed, profile)
  return (
    <AlertDialog open onOpenChange={(open) => !open && onClose()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Eliminare il profilo «{label}»?</AlertDialogTitle>
          <AlertDialogDescription>
            {summary.data
              ? summaryText(summary.data)
              : summary.isError
                ? "Non riesco a contare i dati del profilo."
                : "Conto i dati del profilo…"}{" "}
            Spariscono anche la scheda, le preferenze e le fonti di questo
            profilo. Gli altri profili non cambiano.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <div className="grid gap-2">
          <Label htmlFor="conferma-elimina-profilo">
            Per confermare scrivi il nome del profilo: <strong>{label}</strong>
          </Label>
          <Input
            id="conferma-elimina-profilo"
            autoComplete="off"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && matches && !remove.isPending)
                remove.mutate()
            }}
          />
          {remove.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorText(remove.error, "Eliminazione non riuscita")}
            </p>
          )}
        </div>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>
            Annulla
          </AlertDialogCancel>
          <div className="grid gap-1">
            <LoadingButton
              variant="destructive"
              loading={remove.isPending}
              disabled={!matches}
              aria-describedby="perche-elimina-spento"
              onClick={() => remove.mutate()}
            >
              Elimina per sempre
            </LoadingButton>
            <DisabledHint
              id="perche-elimina-spento"
              reason={
                matches ? null : "Scrivi il nome del profilo per confermare."
              }
            />
          </div>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
