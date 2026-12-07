// Lettura del contratto (spec Funzioni prima del collaudo §2.4): stati delle voci e risposte del server.
import type { ClauseCheck, ContractDocument } from "@/client"
import type { BadgeTone } from "@/components/ui/badge"

type Status = ClauseCheck["status"]

// Mai «illegale»: le parole dicono cosa fare, non giudicano.
export const STATUS: Record<Status, { label: string; tone: BadgeTone }> = {
  attenzione: { label: "Da guardare", tone: "warning" },
  manca: { label: "Da chiedere", tone: "neutral" },
  non_verificabile: { label: "Da controllare", tone: "info" },
  ok: { label: "In regola", tone: "success" },
}

// Prima ciò che chiede un'azione, poi il resto; dentro ogni gruppo l'ordine della pagina.
const ORDER: Status[] = ["attenzione", "manca", "non_verificabile", "ok"]

export function sortedItems(items: ClauseCheck[]): ClauseCheck[] {
  return [...items].sort(
    (a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status),
  )
}

export function countLine(items: ClauseCheck[]): string {
  const n = (s: Status) => items.filter((i) => i.status === s).length
  const parts = [
    [n("attenzione"), "da guardare"],
    [n("manca"), "da chiedere"],
    [n("non_verificabile"), "da controllare"],
  ]
    .filter(([count]) => count)
    .map(([count, what]) => `${count} ${what}`)
  return parts.length ? parts.join(" · ") : "Nessuna voce da guardare"
}

/** Ogni 1,5 s finché un documento è ancora in lettura (né pronto né fermo con un motivo), poi `idle`. */
export function docsPoll(
  docs: ContractDocument[] | undefined,
  idle: number | false = false,
): number | false {
  return docs?.some((d) => !d.ready && !d.note) ? 1500 : idle
}

/** La conferma vale solo per `documentId`: è quello che si manda quando l'utente accetta. */
export type ConsentAsk = {
  detail: string
  provider: string
  documentId: string
}

/** La domanda di conferma (409 con `ask`) o null per gli altri errori. */
export function consentAsk(error: unknown, documentId = ""): ConsentAsk | null {
  const answer = (
    error as {
      response?: {
        status?: number
        data?: { ask?: string; provider?: string; detail?: string }
      }
    }
  )?.response
  if (answer?.status !== 409 || answer.data?.ask !== "identita") return null
  return {
    detail: answer.data.detail ?? "Serve la tua conferma",
    provider: answer.data.provider ?? "AI",
    documentId,
  }
}

/** Perché «Leggi il contratto» è spento, o null se si può leggere. */
export function readBlock(
  chosen: ContractDocument | undefined,
  hasDocs: boolean,
  aiReady = true,
): string | null {
  if (!aiReady) return "Per leggerlo serve un'AI collegata"
  if (!hasDocs) return "Carica il contratto o la lettera d'offerta"
  if (!chosen) return "Scegli il documento da leggere"
  if (chosen.ready) return null
  // conferma o errore rimasti nell'archivio: si dice il motivo e dove risolverlo
  return chosen.note
    ? `${chosen.note.replace(/\.$/, "")}. Puoi risolverlo dall'archivio dei documenti nel Profilo.`
    : "Sto leggendo il testo del documento…"
}
