// Scorciatoie da tastiera e loro elenco (spec 2026-11-11 §5.1): un piccolo hook nostro, nessuna libreria.
import { useNavigate } from "@tanstack/react-router"
import { useEffect, useRef, useState } from "react"

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  GO,
  goTarget,
  isTypingTarget,
  OPEN_PALETTE,
  OPEN_SHORTCUTS,
  shortcutsEnabled,
} from "@/lib/shortcuts"

/** Ascolta la tastiera in tutta l'app: Ctrl+K sempre, le altre solo se accese e mai mentre si scrive. */
export function useShortcuts() {
  const navigate = useNavigate()
  const pendingG = useRef(0)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault()
        window.dispatchEvent(new CustomEvent(OPEN_PALETTE))
        return
      }
      if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return
      if (!shortcutsEnabled() || isTypingTarget(e.target)) return
      if (document.querySelector("[role=dialog]")) return // una finestra aperta ha i suoi tasti
      if (pendingG.current && Date.now() - pendingG.current < 1000) {
        pendingG.current = 0
        const to = goTarget(e.key)
        if (to) {
          e.preventDefault()
          navigate({ to })
        }
        return
      }
      if (e.key === "g") {
        pendingG.current = Date.now()
      } else if (e.key === "/") {
        const field = document.querySelector<HTMLInputElement>(
          'main input[type="search"], main input[placeholder^="Cerca"]',
        )
        if (field) {
          e.preventDefault()
          field.focus()
        }
      } else if (e.key === "?") {
        e.preventDefault()
        window.dispatchEvent(new CustomEvent(OPEN_SHORTCUTS))
      }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [navigate])
}

const OTHER: [string, string][] = [
  ["Ctrl K", "Ricerca veloce e comandi (⌘K su Mac)"],
  ["/", "Campo di ricerca della pagina"],
  ["?", "Questo elenco"],
  ["Esc", "Chiude finestre e pannelli"],
]

/** Elenco delle scorciatoie: si apre con «?» o dalla palette. */
export function ShortcutsHelp() {
  const [open, setOpen] = useState(false)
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
