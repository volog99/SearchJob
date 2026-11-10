import { toast } from "sonner"

import { markErrorShown } from "@/lib/notices"

const useCustomToast = () => {
  const showSuccessToast = (description: string) => {
    toast.success("Fatto", {
      description,
    })
  }

  const showErrorToast = (description: string) => {
    const id = `errore-${Date.now()}`
    markErrorShown(Date.now(), { id, description }) // l'azione fallita aggiorna questo avviso, non ne fa un altro
    toast.error("Qualcosa è andato storto", { id, description })
  }

  return { showSuccessToast, showErrorToast }
}

export default useCustomToast
