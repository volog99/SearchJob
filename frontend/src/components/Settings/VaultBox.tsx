// Cassaforte nelle Impostazioni › Sicurezza: stato con l'ora di apertura, «Blocca ora» e «Reimposta le chiavi»
// con la conferma nella stessa riga (nessuna finestra).
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { VaultService } from "@/client"
import { useVaultStatus } from "@/components/Common/VaultGate"
import { Button } from "@/components/ui/button"
import { formatTime } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

export function vaultSentence(
  status:
    | { initialized: boolean; unlocked: boolean; unlocked_at?: string | null }
    | undefined,
): string {
  if (!status) return "…"
  if (!status.initialized) return "Non ancora creata."
  if (!status.unlocked) return "Bloccata."
  return status.unlocked_at
    ? `Aperta dalle ${formatTime(status.unlocked_at)}: chiavi e documenti sono leggibili dall'app.`
    : "Aperta: chiavi e documenti sono leggibili dall'app."
}

export function ResetKeys({
  onReset,
  pending,
}: {
  onReset: () => void
  pending?: boolean
}) {
  const [sure, setSure] = useState(false)
  if (!sure)
    return (
      <Button variant="outline" size="sm" onClick={() => setSure(true)}>
        Reimposta le chiavi
      </Button>
    )
  return (
    <span className="flex flex-wrap items-center gap-2">
      <span className="text-warning">
        Le chiavi salvate si tolgono e si riaggiungono. Password e documenti non
        si toccano.
      </span>
      <Button
        variant="destructive"
        size="sm"
        disabled={pending}
        onClick={() => {
          onReset()
          setSure(false)
        }}
      >
        Sì, reimposta
      </Button>
      <Button variant="outline" size="sm" onClick={() => setSure(false)}>
        Annulla
      </Button>
    </span>
  )
}

export default function VaultBox({ admin }: { admin: boolean }) {
  const queryClient = useQueryClient()
  const status = useVaultStatus().data
  const lock = useMutation({
    mutationFn: () => VaultService.lock(),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.vault] }),
  })
  const reset = useMutation({
    mutationFn: () => VaultService.resetKeys(),
    onSettled: () => queryClient.invalidateQueries(),
  })
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <span>{vaultSentence(status)}</span>
      {admin && status?.unlocked && (
        <Button
          disabled={lock.isPending}
          variant="outline"
          size="sm"
          onClick={() => lock.mutate()}
        >
          Blocca ora
        </Button>
      )}
      {admin && status?.initialized && (
        <ResetKeys onReset={() => reset.mutate()} pending={reset.isPending} />
      )}
    </div>
  )
}
