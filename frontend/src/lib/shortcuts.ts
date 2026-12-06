// Scorciatoie da tastiera (spec 2026-11-11 §5.1): «g» poi una lettera per le pagine, «/» per la ricerca della
// pagina, «?» per l'elenco, Ctrl+K (⌘K) per la palette. Mai mentre si scrive; si spengono dalle Impostazioni.

// L'ordine è quello del menu laterale: Ctrl K mostra le pagine nello stesso ordine.
export const GO: Record<string, { path: string; label: string }> = {
  h: { path: "/", label: "Pannello" },
  a: { path: "/annunci", label: "Annunci" },
  z: { path: "/aziende", label: "Aziende" },
  c: { path: "/candidature", label: "Candidature" },
  t: { path: "/contatti", label: "Contatti" },
  v: { path: "/cv", label: "CV" },
  p: { path: "/profilo", label: "Profilo" },
  f: { path: "/preferenze", label: "Preferenze" },
  o: { path: "/obblighi", label: "Obblighi" },
  i: { path: "/settings", label: "Impostazioni" },
}

export const goTarget = (letter: string): string | null =>
  GO[letter.toLowerCase()]?.path ?? null

/** Vero se il tasto arriva mentre si scrive: allora le scorciatoie a una lettera non scattano. */
export function isTypingTarget(el: EventTarget | null): boolean {
  if (!el || !(el instanceof HTMLElement)) return false
  const tag = el.tagName
  return (
    tag === "INPUT" ||
    tag === "TEXTAREA" ||
    tag === "SELECT" ||
    el.isContentEditable ||
    el.getAttribute("contenteditable") === "true"
  )
}

const KEY = "searchjob:scorciatoie"

/** Accese di serie; la scelta resta in questo browser. */
export function shortcutsEnabled(): boolean {
  try {
    return localStorage.getItem(KEY) !== "spente"
  } catch {
    return true
  }
}

export function setShortcutsEnabled(on: boolean) {
  try {
    if (on) localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, "spente")
  } catch {
    // archivio del browser non disponibile: restano accese
  }
}

/** Eventi per aprire palette, elenco delle scorciatoie e assistente da qualunque punto dell'app. */
export const OPEN_PALETTE = "searchjob:open-palette"
export const OPEN_SHORTCUTS = "searchjob:open-shortcuts"
export const OPEN_ASSISTANT = "searchjob:open-assistant"

/** Comandi della palette che aprono i pannelli del guscio: Avvisi (intestazione), Attività e «Le mie azioni» (barra di stato). */
export const OPEN_NOTICES = "searchjob:open-notices"
export const OPEN_ACTIVITY = "searchjob:open-activity"
export const OPEN_MY_ACTIONS = "searchjob:open-my-actions"
