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

/** Quante righe di dati mostrare: crescono con i dati già «accesi» sulla pagina (`lit` su `total`); senza dati
 * sulla pagina, o con «meno movimento», ci sono tutte. */
export function rowsShown(
  lit: number,
  rows: number,
  total: number,
  reduced: boolean,
): number {
  if (reduced || total <= 0) return rows
  return Math.min(rows, Math.floor((rows * Math.min(lit, total)) / total))
}

/** Una proposta è «da verificare» se un suo valore è tra quelli che la pagina non riporta (altra pagina, o letto
 * male): mai evidenziato a occhio. */
export function needsCheck(
  patch: { path: string; value: Record<string, unknown> },
  unplaced: { section?: string; value: string }[],
): boolean {
  const values = Object.values(patch.value ?? {}).filter(
    (v): v is string => typeof v === "string",
  )
  return unplaced.some(
    (u) => u.section === patch.path && values.includes(u.value),
  )
}
