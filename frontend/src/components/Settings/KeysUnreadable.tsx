// «Le chiavi salvate non si leggono» (R9, decisione D): il file `keys.key` è di un altro account o PC, o è rovinato.
// Mai un errore muto: la frase dice cosa è successo e il pulsante le reimposta, poi si riaggiungono.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { VaultService } from "@/client"
import { useVaultStatus } from "@/components/Common/VaultGate"
import { Button } from "@/components/ui/button"

export function KeysUnreadableView({
  onReset,
  pending,
}: {
  onReset: () => void
  pending?: boolean
}) {
  const [sure, setSure] = useState(false)
  return (
    <div
      role="alert"
      data-testid="chiavi-non-leggibili"
      className="border-warning/40 text-warning flex flex-col gap-2 rounded-md border p-3 text-sm"
    >
      <strong>Le chiavi salvate non si leggono da questo account.</strong>
      <span className="text-foreground">
        Succede se il file delle chiavi viene da un altro computer o da un altro
        utente di Windows. Le password e i documenti non sono toccati. Per
        andare avanti reimposta le chiavi e riaggiungile qui sotto: quelle
        vecchie si tolgono, il file illeggibile resta da parte nella cartella
        dei dati.
      </span>
      {sure ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant="destructive"
            disabled={pending}
            onClick={onReset}
          >
            Sì, reimposta le chiavi
          </Button>
          <Button size="sm" variant="outline" onClick={() => setSure(false)}>
            Annulla
          </Button>
        </div>
      ) : (
        <div>
          <Button size="sm" variant="outline" onClick={() => setSure(true)}>
            Reimposta le chiavi
          </Button>
        </div>
      )}
    </div>
  )
}

export default function KeysUnreadable({ admin }: { admin: boolean }) {
  const queryClient = useQueryClient()
  const status = useVaultStatus().data
  const reset = useMutation({
    mutationFn: () => VaultService.resetKeys(),
    onSuccess: () => queryClient.invalidateQueries(),
  })
  if (!admin || !status || status.keys_readable !== false) return null
  return (
    <KeysUnreadableView
      onReset={() => reset.mutate()}
      pending={reset.isPending}
    />
  )
}
