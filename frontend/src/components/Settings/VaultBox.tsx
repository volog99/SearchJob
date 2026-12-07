// Cassaforte nelle Impostazioni › Sicurezza: stato con l'ora di apertura, «Blocca ora» e, solo se le chiavi non si
// leggono, «Reimposta le chiavi» con la conferma nella stessa riga (nessuna finestra).
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { type ReactNode, useState } from "react"
import { toast } from "sonner"

import { VaultService } from "@/client"
import { useVaultStatus } from "@/components/Common/VaultGate"
import { Button } from "@/components/ui/button"
import { formatTime } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

type Status = {
  initialized: boolean
  unlocked: boolean
  unlocked_at?: string | null
  keys_readable?: boolean
}

export function vaultSentence(status: Status | undefined): string {
  if (!status) return "…"
  if (!status.initialized) return "Non ancora creata."
  if (!status.unlocked) return "Bloccata."
  return status.unlocked_at
    ? `Aperta dalle ${formatTime(status.unlocked_at)}: chiavi e documenti sono leggibili dall'app.`
    : "Aperta: chiavi e documenti sono leggibili dall'app."
}

/** «Reimposta le chiavi» serve solo quando le chiavi salvate non si leggono più. */
export function showResetKeys(status: Status | undefined): boolean {
  return Boolean(status?.initialized) && status?.keys_readable === false
}

export const RESET_WARNING =
  "Le chiavi API salvate vengono eliminate e dovrai reinserirle. Password e documenti non si toccano."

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
    <div
      role="alertdialog"
      aria-labelledby="reimposta-chiavi"
      className="flex flex-wrap items-center gap-2"
    >
      <span id="reimposta-chiavi" className="text-sm text-destructive">
        {RESET_WARNING}
      </span>
      <Button
        variant="destructive"
        size="sm"
        disabled={pending}
        autoFocus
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
    </div>
  )
}

function Row({
  title,
  description,
  children,
}: {
  title: string
  description: ReactNode
  children?: ReactNode
}) {
  return (
    <div className="grid items-center gap-x-6 gap-y-2 md:grid-cols-[minmax(0,1fr)_auto]">
      <div className="flex min-w-0 flex-col gap-1">
        <span className="text-sm font-medium">{title}</span>
        <span className="text-xs text-muted-foreground">{description}</span>
      </div>
      {children && <div className="md:justify-self-end">{children}</div>}
    </div>
  )
}

/** L'esito di «Blocca ora», scritto nella riga (oltre all'avviso che sparisce). */
export function lockNote(state: "idle" | "pending" | "success" | "error") {
  if (state === "pending") return "Si sta bloccando…"
  if (state === "success") return "Bloccata."
  if (state === "error") return "Non si è bloccata: riprova."
  return null
}

export default function VaultBox({ admin }: { admin: boolean }) {
  const queryClient = useQueryClient()
  const status = useVaultStatus().data
  const lock = useMutation({
    mutationFn: () => VaultService.lock(),
    onSuccess: () => toast.success("Cassaforte bloccata."),
    onError: () => toast.error("La cassaforte non si è bloccata: riprova."),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.vault] }),
  })
  const reset = useMutation({
    mutationFn: () => VaultService.resetKeys(),
    onSuccess: () =>
      toast.success("Chiavi reimpostate: reinserisci le chiavi API."),
    onError: () => toast.error("Le chiavi non si sono reimpostate: riprova."),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.vault] }),
  })
  return (
    <div className="flex flex-col divide-y [&>*]:py-3 first:[&>*]:pt-0">
      <Row title="Stato" description={vaultSentence(status)}>
        {admin && (status?.unlocked || lock.isError) && (
          <div className="flex items-center gap-3">
            {lockNote(lock.status) && (
              <span
                role="status"
                className={
                  lock.isError
                    ? "text-xs text-destructive"
                    : "text-xs text-muted-foreground"
                }
              >
                {lockNote(lock.status)}
              </span>
            )}
            {status?.unlocked && (
              <Button
                disabled={lock.isPending}
                variant="outline"
                size="sm"
                onClick={() => lock.mutate()}
              >
                Blocca ora
              </Button>
            )}
          </div>
        )}
      </Row>
      {admin && showResetKeys(status) && (
        <Row
          title="Chiavi non leggibili"
          description="Le chiavi salvate non si leggono più (di un altro account o danneggiate). Reimpostandole, quelle salvate si tolgono e le riaggiungi."
        >
          <ResetKeys onReset={() => reset.mutate()} pending={reset.isPending} />
        </Row>
      )}
    </div>
  )
}
