// Guardia della cassaforte: wizard se non è inizializzata, schermo di blocco se è chiusa, riquadro di errore
// con «Riprova» se lo stato non si legge. Mai una pagina bianca.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import type { ReactNode } from "react"

import { VaultService } from "@/client"
import LockScreen from "@/components/Common/LockScreen"
import { PageError, PageLoading } from "@/components/Common/PageState"
import Wizard from "@/components/Onboarding/Wizard"

export function useVaultStatus() {
  return useQuery({
    queryKey: ["vault"],
    queryFn: () => VaultService.status().then((r) => r.data),
    meta: { errorToast: false }, // l'errore lo mostra VaultGate con «Riprova»
  })
}

/** Vero se la cassaforte è chiusa: la barra laterale si attenua (spec §4). */
export function useVaultLocked() {
  const { data } = useVaultStatus()
  return Boolean(data?.initialized && !data.unlocked)
}

function Unlock() {
  const queryClient = useQueryClient()
  const unlock = useMutation({
    mutationFn: (password: string) =>
      VaultService.unlock({ body: { password } }),
    onSuccess: () => queryClient.invalidateQueries(),
    meta: { errorToast: false }, // «Password non corretta» sotto il campo
  })
  return (
    <LockScreen
      onUnlock={(password) => unlock.mutate(password)}
      pending={unlock.isPending}
      error={unlock.isError}
    />
  )
}

export default function VaultGate({ children }: { children: ReactNode }) {
  const { data, isLoading, isError, error, refetch } = useVaultStatus()
  if (isError)
    return (
      <PageError
        what="lo stato della cassaforte"
        error={error}
        onRetry={() => refetch()}
      />
    )
  if (isLoading || !data) return <PageLoading />
  if (!data.initialized) return <Wizard />
  if (!data.unlocked) return <Unlock />
  return <>{children}</>
}
