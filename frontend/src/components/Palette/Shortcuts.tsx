// Scorciatoie da tastiera e loro elenco (spec 2026-11-11 §5.1): un piccolo hook nostro, nessuna libreria.
import { useEffect, useState } from "react"

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog"
import { GO, OPEN_SHORTCUTS } from "@/lib/shortcuts"

const OTHER: [string, string][] = [
  ["Ctrl K", "Ricerca veloce e comandi (⌘K su Mac)"],
  ["/", "Campo di ricerca della pagina"],
  ["?", "Questo elenco"],
  ["Esc", "Chiude finestre e pannelli"],
]

/** Elenco delle scorciatoie: si apre con «?» o dalla palette. */
export default function ShortcutsHelp({
  defaultOpen = false,
}: {
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(defaultOpen)
  useEffect(() => {
    const show = () => setOpen(true)
    window.addEventListener(OPEN_SHORTCUTS, show)
    return () => window.removeEventListener(OPEN_SHORTCUTS, show)
  }, [])
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent className="sm:max-w-md">
        <DialogTitle>Scorciatoie da tastiera</DialogTitle>
        <DialogDescription>
          Non scattano mentre scrivi in un campo. Si spengono da Impostazioni →
          Generale.
        </DialogDescription>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
          {OTHER.map(([k, what]) => (
            <Row key={k} keys={k} what={what} />
          ))}
          {Object.entries(GO).map(([letter, g]) => (
            <Row key={letter} keys={`g ${letter}`} what={g.label} />
          ))}
        </dl>
      </DialogContent>
    </Dialog>
  )
}

function Row({ keys, what }: { keys: string; what: string }) {
  return (
    <>
      <dt>
        <kbd className="rounded border bg-surface-2 px-1.5 py-0.5 font-mono text-xs">
          {keys}
        </kbd>
      </dt>
      <dd className="text-muted-foreground">{what}</dd>
    </>
  )
}
