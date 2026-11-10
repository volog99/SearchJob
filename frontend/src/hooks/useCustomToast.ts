import { toast } from "sonner"

const useCustomToast = () => {
  const showSuccessToast = (description: string) => {
    toast.success("Fatto", {
      description,
    })
  }

  const showErrorToast = (description: string) => {
    toast.error("Qualcosa è andato storto", {
      description,
    })
  }

  return { showSuccessToast, showErrorToast }
}

export default useCustomToast
