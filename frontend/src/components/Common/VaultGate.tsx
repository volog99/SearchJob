// Guardia della cassaforte: wizard se non è inizializzata, schermo di blocco se è chiusa, riquadro di errore
// con «Riprova» se lo stato non si legge. Mai una pagina bianca.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import type { ReactNode } from "react"

import { VaultService } from "@/client"
import LockScreen from "@/components/Common/LockScreen"
import { PageError, PageLoading } from "@/components/Common/PageState"
import Wizard from "@/components/Onboarding/Wizard"
import useAuth from "@/hooks/useAuth"
import { errorText } from "@/lib/errorText"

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
  const tooMany =
    (unlock.error as { response?: { status?: number } } | null)?.response
      ?.status === 429
  return (
    <LockScreen
      onUnlock={(password) => unlock.mutate(password)}
      pending={unlock.isPending}
      error={unlock.isError}
      message={tooMany ? errorText(unlock.error) : undefined}
    />
  )
}

function WaitForAdmin() {
  return (
    <div
      role="status"
      className="mx-auto mt-10 flex max-w-sm flex-col gap-2 text-center text-sm"
    >
      <p className="font-medium">La cassaforte non è ancora stata creata</p>
      <p className="text-foreground-secondary">
        Chiedi all'amministratore di SearchJob di completare il primo avvio, poi
        ricarica la pagina.
      </p>
    </div>
  )
}

export default function VaultGate({ children }: { children: ReactNode }) {
  const { user } = useAuth()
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
  if (!data.initialized) {
    // la cassaforte è unica per tutta l'installazione: la crea solo l'amministratore
    if (!user) return <PageLoading />
    return user.is_superuser ? <Wizard /> : <WaitForAdmin />
  }
  if (!data.unlocked) return <Unlock />
  return <>{children}</>
}
