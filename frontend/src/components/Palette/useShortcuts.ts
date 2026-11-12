// Scorciatoie da tastiera (spec 2026-11-11 §5.1): hook leggero, sempre caricato; l'elenco e la palette no.
import { useNavigate } from "@tanstack/react-router"
import { useEffect, useRef } from "react"

import {
  goTarget,
  isTypingTarget,
  OPEN_PALETTE,
  OPEN_SHORTCUTS,
  shortcutsEnabled,
} from "@/lib/shortcuts"

/** Ascolta la tastiera in tutta l'app: Ctrl+K sempre, le altre solo se accese e mai mentre si scrive. */
export default function useShortcuts() {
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
