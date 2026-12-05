// Come mostrare un documento nell'anteprima: il PDF in un iframe, le immagini con <img>, il resto come testo.
export type PreviewKind = "pdf" | "image" | "text"

const IMAGES = ["png", "jpg", "jpeg", "webp", "gif", "bmp", "tif", "tiff"]

/** Foto da leggere con l'OCR: anche HEIC/HEIF del telefono, che il browser non mostra in anteprima. */
export function isPhoto(name: string): boolean {
  return previewKind(name) === "image" || /\.(heic|heif)$/i.test(name)
}

export function previewKind(name: string): PreviewKind {
  const ext = name.split(".").pop()?.toLowerCase() ?? ""
  if (ext === "pdf") return "pdf"
  return IMAGES.includes(ext) ? "image" : "text"
}

/** Fasi dell'analisi in ordine (spec Fase 9 §1): servono allo stepper. */
export const PHASES = ["caricato", "lettura del testo", "analisi AI", "fatto"]

/** In analisi: fase in corso e non finita. Un documento già analizzato o in errore non lo è mai, anche se la
 * fase è rimasta quella iniziale (i CV generati nascono «analizzato» con la fase «caricato»). */
export const isAnalyzing = (d: {
  status?: string | null
  phase?: string | null
  progress?: number
}) =>
  !["analizzato", "errore"].includes(d.status ?? "") &&
  Boolean(d.phase) &&
  (d.progress ?? 100) < 100

/** Apre l'anteprima di un documento da un'altra parte del Profilo (es. «da: CV.pdf»). */
export const OPEN_DOCUMENT = "searchjob:open-document"

/** Nomi delle categorie dell'archivio (spec Fase 11 §B.2). */
export const CATEGORY: Record<string, string> = {
  identita: "Identità",
  lavoro: "Lavoro",
  formazione: "Formazione",
  previdenza: "Previdenza (buste paga, CU, INPS)",
  impiego: "Centro per l'Impiego",
  salute: "Salute",
  cv_generati: "CV generati",
  annuncio: "Allegati degli annunci",
  altro: "Altro",
}
