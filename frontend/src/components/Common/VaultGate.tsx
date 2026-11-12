// Guardia della cassaforte: wizard se non è inizializzata, schermo di blocco se è chiusa, riquadro di errore
// con «Riprova» se lo stato non si legge. Mai una pagina bianca.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { lazy, type ReactNode, Suspense } from "react"

import { AppSettingsService, VaultService } from "@/client"
import LockScreen from "@/components/Common/LockScreen"
import { PageError, PageLoading } from "@/components/Common/PageState"
import {
  useOnboarding,
  vaultView,
} from "@/components/Onboarding/onboardingState"
import useAuth from "@/hooks/useAuth"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

// il primo avvio serve una volta sola: fuori dall'ingresso (P2)
const Wizard = lazy(() => import("@/components/Onboarding/Wizard"))

export function useVaultStatus() {
  return useQuery({
    queryKey: [K.vault],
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
  const { data, isError, error, refetch } = useVaultStatus()
  const onboarding = useOnboarding()
  const app = useQuery({
    queryKey: [K.appSettings], // stessa chiave di useAppSettings: una sola lettura
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  const firstRun = app.data?.onboarding_done === false
  const view = vaultView({ data, isError, user, onboarding, firstRun })
  if (view === "wizard")
    return (
      <Suspense fallback={<PageLoading />}>
        <Wizard vaultReady={Boolean(data?.initialized)} />
      </Suspense>
    ) // resta fino a «Fine», anche a cassaforte già creata (F5)
  if (view === "error")
    return (
      <PageError
        what="lo stato della cassaforte"
        error={error}
        onRetry={() => refetch()}
      />
    )
  if (view === "loading") return <PageLoading />
  // la cassaforte è unica per tutta l'installazione: la crea solo l'amministratore
  if (view === "wait") return <WaitForAdmin />
  if (view === "unlock") return <Unlock />
  return <>{children}</>
}
