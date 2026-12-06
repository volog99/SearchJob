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
  /** Dopo un salvataggio: cosa fa «Annulla» nell'avviso (F17), o niente. */
  undo?: (saved: unknown) => (() => void) | null,
) {
  const queryClient = useQueryClient()
  return {
    onSuccess: (saved?: unknown) => {
      queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
      queryClient.invalidateQueries({ queryKey: [K.completeness] })
      const back = undo?.(saved)
      toast.success(
        "Salvato",
        back ? { action: { label: "Annulla", onClick: back } } : undefined,
      )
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
