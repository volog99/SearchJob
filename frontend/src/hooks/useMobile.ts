import * as React from "react"

// Punti di rottura della barra laterale (grafica 2026-11-10 §4): cassetto sotto 768, icone 768–1023, intera da 1024.
const MOBILE_BREAKPOINT = 768
const TABLET_BREAKPOINT = 1024

export type ViewportMode = "phone" | "tablet" | "desktop"

export function viewportMode(width: number): ViewportMode {
  if (width < MOBILE_BREAKPOINT) return "phone"
  if (width < TABLET_BREAKPOINT) return "tablet"
  return "desktop"
}

const current = () =>
  typeof window === "undefined" ? "desktop" : viewportMode(window.innerWidth)

/** Modo della finestra, aggiornato a ogni ridimensionamento. */
export function useViewportMode(): ViewportMode {
  const [mode, setMode] = React.useState<ViewportMode>(current)

  React.useEffect(() => {
    const onChange = () => setMode(current())
    window.addEventListener("resize", onChange)
    onChange()
    return () => window.removeEventListener("resize", onChange)
  }, [])

  return mode
}

export function useIsMobile() {
  return useViewportMode() === "phone"
}

/** Vero quando la finestra è più stretta di `px` (aggiornato a ogni ridimensionamento). */
export function useWidthBelow(px: number) {
  const below = () => typeof window !== "undefined" && window.innerWidth < px
  const [value, setValue] = React.useState(below)
  React.useEffect(() => {
    const onChange = () => setValue(window.innerWidth < px)
    window.addEventListener("resize", onChange)
    onChange()
    return () => window.removeEventListener("resize", onChange)
  }, [px])
  return value
}
