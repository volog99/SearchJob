// Pulsante con stato di caricamento: alias dello stato «in attesa» di Button (spec 2026-11-10 §3).
import { Button, type ButtonProps, buttonVariants } from "@/components/ui/button"

type LoadingButtonProps = Omit<ButtonProps, "pending"> & { loading?: boolean }

function LoadingButton({ loading = false, ...props }: LoadingButtonProps) {
  return <Button pending={loading} {...props} />
}

export { type LoadingButtonProps as ButtonProps, buttonVariants, LoadingButton }
