import { toast } from "sonner"

import { markErrorShown } from "@/lib/notices"

const useCustomToast = () => {
  const showSuccessToast = (description: string) => {
    toast.success("Fatto", {
      description,
    })
  }

  const showErrorToast = (description: string) => {
    markErrorShown() // l'avviso dell'azione fallita non si aggiunge a questo
    toast.error("Qualcosa è andato storto", {
      description,
    })
  }

  return { showSuccessToast, showErrorToast }
}

export default useCustomToast
