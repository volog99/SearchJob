// Fuoco a chi ha aperto (G15): Radix lo rende da solo solo quando la finestra nasce da un suo «Trigger». Per le
// finestre aperte da uno stato (riga, evento, scorciatoia) si ricorda l'elemento col fuoco al momento dell'apertura.
import { useRef } from "react"

export function useFocusReturn(open: boolean) {
  const opener = useRef<HTMLElement | null>(null)
  const wasOpen = useRef(false)
  // letto durante il disegno dell'apertura: il fuoco non è ancora entrato nella finestra
  if (open && !wasOpen.current && typeof document !== "undefined")
    opener.current = document.activeElement as HTMLElement | null
  wasOpen.current = open
  /** Da passare a `onCloseAutoFocus` del contenuto della finestra. */
  return (e: Event) => {
    const el = opener.current
    opener.current = null
    if (el?.isConnected && el !== document.body) {
      e.preventDefault()
      el.focus()
    }
  }
}
