// Foglio A4 dell'anteprima e fasi della generazione (piano M6, «Crea CV»).
import type { Phase } from "@/components/Common/Phases"

export const A4_WIDTH = 794 // px a 96 dpi
export const A4_HEIGHT = 1123

/** Scala per far entrare il foglio nello spazio disponibile; mai oltre 1, 1 se non misurato. */
export function sheetScale(available: number) {
  if (available <= 0) return 1
  return Math.min(1, available / A4_WIDTH)
}

type Status = "idle" | "pending" | "success" | "error"
type Generated = {
  pdf_document_id?: string | null
  docx_document_id?: string | null
}

const LABELS = ["Impagino", "Controllo di fedeltà", "PDF", "DOCX"] as const

/** Fasi mostrate sotto «Genera PDF e DOCX»: una sola chiamata al server, quindi la prima è «in corso». */
export function cvPhases({
  status,
  cv,
  error,
}: {
  status: Status
  cv?: Generated
  error?: string
}): Phase[] {
  if (status === "idle") return []
  if (status === "pending")
    return LABELS.map((label, i) => ({
      label,
      state: i === 0 ? "running" : "pending",
    }))
  if (status === "error")
    return LABELS.map((label, i) => ({
      label,
      state: i === 0 ? "error" : "pending",
      detail: i === 0 ? error : undefined,
    }))
  const produced = [
    true,
    true,
    Boolean(cv?.pdf_document_id),
    Boolean(cv?.docx_document_id),
  ]
  return LABELS.map((label, i) => ({
    label,
    state: produced[i] ? "done" : "error",
    detail: produced[i] ? undefined : "non prodotto",
  }))
}
