// Dimensione del testo (F50): Normale, Grande, Molto grande. La scelta è per utente e resta in questo browser.
export const TEXT_SIZES = [
  { id: "normale", label: "Normale", zoom: 1 },
  { id: "grande", label: "Grande", zoom: 1.15 },
  { id: "molto-grande", label: "Molto grande", zoom: 1.3 },
] as const

export type TextSize = (typeof TEXT_SIZES)[number]["id"]

const keyOf = (userId: string | null | undefined) =>
  `searchjob:testo:${userId ?? "anonimo"}`

export function readTextSize(userId: string | null | undefined): TextSize {
  try {
    const saved = localStorage.getItem(keyOf(userId))
    return TEXT_SIZES.find((s) => s.id === saved)?.id ?? "normale"
  } catch {
    return "normale"
  }
}

/** Applica la dimensione a tutta la pagina (nessun dato salvato = Normale). */
export function applyTextSize(size: TextSize) {
  const root = document.documentElement
  if (size === "normale") delete root.dataset.testo
  else root.dataset.testo = size
}

export function saveTextSize(
  userId: string | null | undefined,
  size: TextSize,
) {
  try {
    if (size === "normale") localStorage.removeItem(keyOf(userId))
    else localStorage.setItem(keyOf(userId), size)
  } catch {
    // archivio del browser non disponibile: la scelta vale solo fino alla chiusura
  }
  applyTextSize(size)
}
