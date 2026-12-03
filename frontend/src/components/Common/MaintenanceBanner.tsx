// Avviso «problema nel database» (spec otto funzioni §2.6): il controllo mensile ha trovato un errore. Solo per
// l'amministratore, che può ripristinare l'ultimo backup buono (con conferma).
import { useQuery } from "@tanstack/react-query"
import { TriangleAlert } from "lucide-react"

import { MaintenanceService } from "@/client"
import useRestoreGoodBackup from "@/components/Common/useRestoreGoodBackup"
import { Button } from "@/components/ui/button"
import useAuth from "@/hooks/useAuth"
import { K } from "@/lib/queryKeys"

export default function MaintenanceBanner() {
  const { user } = useAuth()
  const restore = useRestoreGoodBackup()
  const { data } = useQuery({
    queryKey: [K.maintenance],
    queryFn: () => MaintenanceService.maintenanceStatus().then((r) => r.data),
    enabled: Boolean(user?.is_superuser),
    staleTime: 10 * 60_000,
    meta: { errorToast: false },
  })
  if (!data?.problem || data.restore_pending) return null
  return (
    <div
      role="alert"
      data-slot="maintenance-banner"
      className="bg-warning-soft text-warning flex min-h-9 flex-wrap items-center gap-3 border-b px-4 py-1 text-[13px]"
    >
      <TriangleAlert className="size-4 shrink-0" aria-hidden="true" />
      <span className="min-w-0 flex-1">
        Il controllo del database ha trovato un problema: i tuoi dati potrebbero
        essere danneggiati.
      </span>
      <Button
        size="sm"
        variant="outline"
        pending={restore.isPending}
        disabled={restore.isPending}
        onClick={() => restore.mutate()}
      >
        Ripristina l'ultimo backup buono
      </Button>
    </div>
  )
}
