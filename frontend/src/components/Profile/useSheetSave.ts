// Dopo un salvataggio a mano: scheda e completezza si ricaricano, «Salvato» e la finestra si chiude.
// Con un errore (anche il 409 «La scheda è cambiata…») il messaggio resta nel modulo, che resta aperto.
import { useQueryClient } from "@tanstack/react-query"
import type { UseFormReturn } from "react-hook-form"
import { toast } from "sonner"

import { errorText } from "@/lib/errorText"
import { markErrorShown } from "@/lib/notices"
import { K, PROFILES_KEY } from "@/lib/queryKeys"
import type { FormValues } from "./sheetFields"

export default function useSheetSave(
  form: UseFormReturn<FormValues>,
  onClose: () => void,
) {
  const queryClient = useQueryClient()
  return {
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
      queryClient.invalidateQueries({ queryKey: [K.completeness] })
      toast.success("Salvato")
      onClose()
    },
    onError: (err: unknown) => {
      markErrorShown()
      form.setError("root", {
        message: errorText(err, "Salvataggio non riuscito"),
      })
    },
  }
}
