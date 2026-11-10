// Conferma con un dialogo vero al posto di window.confirm (spec Fase 10 §10.5): `await confirm("…")`.
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useRef,
  useState,
} from "react"

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"

type Options = {
  title: string
  description?: string
  confirmLabel?: string
  destructive?: boolean
}
type Confirm = (opts: Options | string) => Promise<boolean>

const ConfirmContext = createContext<Confirm>(async () => false)

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [opts, setOpts] = useState<Options | null>(null)
  const resolver = useRef<(ok: boolean) => void>(() => undefined)
  const confirm = useCallback<Confirm>((o) => {
    setOpts(typeof o === "string" ? { title: o } : o)
    return new Promise<boolean>((resolve) => {
      resolver.current = resolve
    })
  }, [])
  const close = (ok: boolean) => {
    resolver.current(ok)
    setOpts(null)
  }
  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      <AlertDialog
        open={Boolean(opts)}
        onOpenChange={(o) => !o && close(false)}
      >
        <AlertDialogContent data-testid="conferma">
          <AlertDialogHeader>
            <AlertDialogTitle>{opts?.title}</AlertDialogTitle>
            {opts?.description && (
              <AlertDialogDescription>
                {opts.description}
              </AlertDialogDescription>
            )}
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={() => close(false)}>
              Annulla
            </AlertDialogCancel>
            <AlertDialogAction
              destructive={opts?.destructive ?? true}
              onClick={() => close(true)}
            >
              {opts?.confirmLabel ?? "Conferma"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </ConfirmContext.Provider>
  )
}

export const useConfirm = () => useContext(ConfirmContext)
