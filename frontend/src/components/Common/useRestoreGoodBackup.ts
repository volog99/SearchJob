// Ripristino dell'ultimo backup buono (spec otto funzioni §2.6), sempre dopo una conferma: lo usano l'avviso in
// cima all'app e il riquadro Manutenzione delle Impostazioni.
import { useMutation, useQueryClient } from "@tanstack/react-query"

import { MaintenanceService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

export default function useRestoreGoodBackup() {
  const qc = useQueryClient()
  const confirm = useConfirm()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  return useMutation({
    mutationFn: async () => {
      const ok = await confirm({
        title: "Ripristinare l'ultimo backup buono?",
        description:
          "Al prossimo avvio il database torna com'era in quel backup: le modifiche fatte dopo si perdono.",
        confirmLabel: "Ripristina",
        destructive: true,
      })
      if (!ok) return null
      return (await MaintenanceService.restoreGoodBackup()).data
    },
    onSuccess: (done) => {
      if (!done) return
      showSuccessToast(
        `Ripristino pronto (backup ${done.backup}): riavvia SearchJob`,
      )
      qc.invalidateQueries({ queryKey: [K.maintenance] })
    },
    onError: (e) => showErrorToast(errorText(e)),
  })
}
