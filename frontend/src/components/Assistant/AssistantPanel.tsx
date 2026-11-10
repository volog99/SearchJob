// Pannello laterale dell'Assistente (spec 2026-11-10 §11, decisione 3): 480 px da destra, tutto schermo sotto
// `lg`, Esc chiude, focus intrappolato. Si apre dall'icona nell'intestazione; la bolla fluttuante non c'è più.
import type { ReactNode, RefObject } from "react"

import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
} from "@/components/ui/sheet"

export default function AssistantPanel({
  open,
  onOpenChange,
  returnFocusTo,
  children,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Alla chiusura il focus torna qui (l'icona nell'intestazione), non dove capita. */
  returnFocusTo?: RefObject<HTMLElement | null>
  children: ReactNode
}) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        className="w-full p-4"
        aria-label="Assistente"
        onCloseAutoFocus={(e) => {
          if (!returnFocusTo?.current) return
          e.preventDefault()
          returnFocusTo.current.focus()
        }}
      >
        <SheetTitle className="sr-only">Assistente</SheetTitle>
        <SheetDescription className="sr-only">
          Chat di aiuto di SearchJob
        </SheetDescription>
        {children}
      </SheetContent>
    </Sheet>
  )
}
