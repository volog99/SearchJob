// Dati delle righe della tabella Fonti: tutto viene dalla fonte stessa, nulla è inventato.
import type { SourceOut } from "@/client"
import type { BadgeTone } from "@/components/ui/badge"
import { KIND_LABEL, NEEDS_FIX } from "./sourceLabels"

export const REMOTE_KINDS = new Set([
  "arbeitnow",
  "remotive",
  "remoteok",
  "jobicy",
  "himalayas",
  "weworkremotely",
])

/** Fonti che il sito stesso vieta di leggere: restano un'eccezione dichiarata (F57). */
export const EXCEPTION_KINDS: Record<string, string> = {
  jobspy: "Indeed vieta la lettura automatica nei suoi termini",
}

const isOn = (s: SourceOut) => s.status !== "disattiva" && !s.key_missing

export function rowState(
  s: SourceOut,
  ctx: { mail?: boolean } = {},
): { label: string; tone: BadgeTone } {
  if (s.status === "disattiva") return { label: "Spenta", tone: "neutral" }
  if (s.status === "errore") return { label: "Errore", tone: "destructive" }
  if (s.status === "da_aggiornare")
    return { label: "Da reimparare", tone: "warning" }
  if (s.status === "da_configurare")
    return { label: "Da configurare", tone: "warning" }
  if (s.status === "in_attesa_chiave" || s.key_missing)
    return { label: "Serve la chiave", tone: "warning" }
  if (s.kind === "manual") return { label: "Attiva", tone: "success" }
  // senza posta collegata gli avvisi non arrivano: «In coda» prometterebbe una lettura che non avverrà
  if (s.kind === "email_alert" && ctx.mail === false)
    return { label: "Da configurare", tone: "warning" }
  return s.last_run_at
    ? { label: "Fatto", tone: "success" }
    : { label: "In coda", tone: "neutral" }
}

export function whenText(s: SourceOut): string {
  if (s.kind === "manual") return "Quando li aggiungi tu"
  if (s.kind === "email_alert")
    return "Con la ricerca automatica, dalla posta collegata"
  return "Con la ricerca automatica"
}

export const needsFix = (s: SourceOut) =>
  NEEDS_FIX.has(s.status) || Boolean(s.key_missing && s.status !== "disattiva")

export function tableSummary(all: SourceOut[]): string {
  const rows = all.filter((s) => s.status !== "proposta")
  const on = rows.filter(isOn)
  const auto = on.filter((s) => s.kind !== "manual")
  return `${on.length} attive su ${rows.length} · ${auto.length} nella ricerca automatica`
}

/** Riga grigia sotto il nome: solo ciò che il nome non dice già («EURES» → «centri per l'impiego…»). */
export function descriptionOf(s: SourceOut): string {
  const label = KIND_LABEL[s.kind] ?? "Sito"
  const name = (s.name || label).trim()
  const n = name.toLowerCase()
  const l = label.toLowerCase()
  if (n.includes(l)) return ""
  if (!l.startsWith(n)) return label
  return label
    .slice(name.length)
    .replace(/^[\s,·(-]+|[\s)]+$/g, "")
    .trim()
}

export function groupSources(all: SourceOut[]) {
  const rows = all.filter((s) => s.status !== "proposta")
  return {
    remote: rows.filter((s) => REMOTE_KINDS.has(s.kind)),
    main: rows.filter((s) => !REMOTE_KINDS.has(s.kind)),
  }
}
