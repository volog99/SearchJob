// Involucro della finestra «Nuova ricerca» (spec ridisegno §3.1). In R4 racchiude solo il punto d'aggancio: dice con
// quali filtri parte la ricerca e la avvia. Il costruttore a gruppi, la stima e le ricerche salvate li scrive R5
// dentro questo componente, senza toccare la pagina.
import type { ReactNode } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"

export default function NewSearchDialog({
  open,
  onOpenChange,
  running,
  onStart,
  children,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  running: boolean
  onStart: () => void
  /** Il contenuto vero (R5); senza, una frase che dice cosa succede. */
  children?: ReactNode
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Nuova ricerca</DialogTitle>
          <DialogDescription>
            Cerca annunci nuovi nelle fonti attive, con le tue preferenze.
          </DialogDescription>
        </DialogHeader>
        {children}
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Chiudi
          </Button>
          <Button
            disabled={running}
            onClick={() => {
              onStart()
              onOpenChange(false)
            }}
          >
            {running ? "Ricerca in corso…" : "Avvia la ricerca"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
