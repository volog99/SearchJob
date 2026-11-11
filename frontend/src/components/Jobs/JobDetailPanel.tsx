// Pannello di dettaglio dell'annuncio (grafica 2026-11-10 §6 e §11.6): a destra dell'elenco da lg in su, a tutto
// schermo (Sheet) sotto. Esc e «Chiudi dettaglio» lo chiudono.
import { X } from "lucide-react"
import { type ReactNode, useEffect } from "react"

import type { JobWithMatch } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
} from "@/components/ui/sheet"
import { useViewportMode } from "@/hooks/useMobile"
import JobDetail from "./JobDetail"

type Props = {
  item: JobWithMatch | null
  profileId: string
  threshold: number
  applied?: string
  discarded?: boolean
  onClose: () => void
}

function Placeholder({ children }: { children: ReactNode }) {
  return (
    <p className="p-6 text-center text-sm text-muted-foreground">{children}</p>
  )
}

export default function JobDetailPanel({ item, onClose, ...rest }: Props) {
  const desktop = useViewportMode() === "desktop"
  const open = Boolean(item)
  useEffect(() => {
    if (!open || !desktop) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose()
    }
    document.addEventListener("keydown", onKey)
    return () => document.removeEventListener("keydown", onKey)
  }, [open, desktop, onClose])

  if (!desktop)
    return (
      <Sheet open={open} onOpenChange={(v) => !v && onClose()}>
        <SheetContent
          side="right"
          className="overflow-y-auto p-4 pt-12"
          data-testid="dettaglio-annuncio"
        >
          <SheetTitle className="sr-only">Dettaglio annuncio</SheetTitle>
          <SheetDescription className="sr-only">
            Affinità, punti a favore, lacune e azioni sull'annuncio scelto.
          </SheetDescription>
          {item && <JobDetail key={item.job.id} item={item} {...rest} />}
        </SheetContent>
      </Sheet>
    )

  return (
    <aside
      aria-label="Dettaglio annuncio"
      data-testid="dettaglio-annuncio"
      className="sticky top-4 flex max-h-[calc(100dvh-7rem)] flex-col overflow-y-auto rounded-[10px] border bg-card"
    >
      {item ? (
        <div className="relative p-5 animate-fade-in">
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Chiudi dettaglio"
            className="absolute top-3 right-3"
            onClick={onClose}
          >
            <X className="size-4" />
          </Button>
          <JobDetail key={item.job.id} item={item} {...rest} />
        </div>
      ) : (
        <Placeholder>
          Scegli un annuncio per vedere affinità, punti a favore e azioni.
        </Placeholder>
      )}
    </aside>
  )
}
