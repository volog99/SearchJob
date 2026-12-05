// Tinte per significato (spec ridisegno variante F §2.2): ghiaccio = tempo e scadenze, salvia = valutazione,
// sabbia = ricerche e fonti. Senza significato: grafite neutra (nessuna classe). Adattato da
// docs/design/prototipo/index.src.html (catalogo ZT), controllato lì da tinte.py.
export type Tint = "f-ice" | "f-sage" | "f-sand"

export const TINTS: Readonly<Record<string, Tint>> = {
  "Solleciti e scadenze": "f-ice",
  "Riepilogo settimanale": "f-ice",
  "Soglia di affinità": "f-sage",
  Soglia: "f-sage",
  "Criteri e pesi": "f-sage",
  "Annunci poco affidabili": "f-sage",
  "Prefiltro sul tuo PC": "f-sage",
  "Ricerca automatica": "f-sand",
  Fonti: "f-sand",
  "Quando una fonte non risponde": "f-sand",
  "Regole di lettura dei siti": "f-sand",
  "Siti da imparare": "f-sand",
  Ruoli: "f-sand",
  "Zona e tragitto": "f-sand",
  "Parole da escludere": "f-sand",
}

/** Classe di tinta di un riquadro dal suo titolo; stringa vuota = grafite neutra. */
export function tintFor(title: string): Tint | "" {
  return TINTS[title] ?? ""
}
