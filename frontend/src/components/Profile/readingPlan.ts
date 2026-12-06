// Lettura animata (F36): quante parole mostrare a un certo istante e come si disegnano i riquadri.

/** Parole già «lette» dopo `elapsed` ms su `duration` totali; con «meno movimento» tutte subito. */
export function visibleWords(
  elapsed: number,
  total: number,
  duration: number,
  reduced: boolean,
): number {
  if (reduced || duration <= 0) return total
  return Math.min(total, Math.max(0, Math.floor((total * elapsed) / duration)))
}

/** Posizione di un riquadro, in percentuale della pagina (le coordinate del server vanno da 0 a 1). */
export function boxStyle(b: { x: number; y: number; w: number; h: number }) {
  const pct = (n: number) => `${Math.round(n * 10000) / 100}%`
  return {
    left: pct(b.x),
    top: pct(b.y),
    width: pct(b.w),
    height: pct(b.h),
  }
}

export function readingNote(
  method: "testo" | "ocr" | "nessuna",
  words: number,
): string {
  if (method === "nessuna")
    return "Per vedere le parole sulla pagina serve l'OCR (Tesseract): la pagina si vede, le parole no."
  if (words === 0) return "Nessuna parola letta su questa pagina."
  const n = `${words} ${words === 1 ? "parola" : "parole"}`
  return method === "testo"
    ? `${n} ${words === 1 ? "letta" : "lette"} dal file.`
    : `${n} ${words === 1 ? "letta" : "lette"} con l'OCR del PC.`
}
