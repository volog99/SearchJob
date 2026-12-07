// Dati delle righe della tabella Fonti: tutto viene dalla fonte stessa, nulla è inventato.
import type { RobotsOut, SourceOut } from "@/client"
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

const fails = (n: number) => `${n} ${n === 1 ? "errore" : "errori"} di fila`

/** Errori di fila sulla riga (promessa di «Quando una fonte non risponde»); la fonte spenta da sola dice perché. */
export function streakText(s: SourceOut): string {
  const n = s.error_streak ?? 0
  if (n < 1) return ""
  if (s.status === "disattiva")
    return s.auto_off ? `Spenta dopo ${fails(n)}` : ""
  return s.status === "errore" ? fails(n) : ""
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

const plural = (n: number, one: string, many: string) =>
  `${n} ${n === 1 ? one : many}`

/** Frase sotto «Lavoro da remoto»: solo numeri contati davvero, un motivo solo se è > 0. */
export function discardsSentence(remote: SourceOut[], roles: string[]): string {
  const sum = (
    key: "read" | "fit" | "role" | "zone" | "language" | "timezone",
  ) => remote.reduce((n, s) => n + (s.discards?.[key] ?? 0), 0)
  const read = sum("read")
  if (read === 0) return "Negli ultimi 7 giorni nessun annuncio letto."
  const cats = [...new Set(remote.flatMap((s) => s.discards?.categories ?? []))]
    .slice(0, 3)
    .join(", ")
  const reasons: string[] = []
  const far = sum("role")
  if (far > 0)
    reasons.push(
      `${plural(far, "lavoro", "lavori")}${cats ? ` (${cats})` : ""} lontani dalle tue mansioni${roles.length > 0 && roles.length <= 2 ? ` di ${roles.join(" e ")}` : ""}`,
    )
  if (sum("zone") > 0)
    reasons.push(`${sum("zone")} solo per chi vive fuori dall'Europa`)
  if (sum("language") > 0) reasons.push(`${sum("language")} scritti in tedesco`)
  if (sum("timezone") > 0)
    reasons.push(`${sum("timezone")} con 6 ore di fuso o più`)
  const head = `Negli ultimi 7 giorni ${plural(read, "annuncio letto", "annunci letti")}, ${sum("fit")} adatti`
  return reasons.length
    ? `${head}: ${reasons.join(", ")}. Restano accese: poche richieste, e se cambi mansioni non perdi niente.`
    : `${head}.`
}

/** Riga dell'eccezione accettata (F57): informa del rischio, non dice mai «permesso». */
export function exceptionText(s: SourceOut, formatted: string | null): string {
  const site = s.kind === "jobspy" ? "Indeed" : "il sito"
  const head = `Contro i termini di ${site}, rischio di blocco delle letture.`
  if (!formatted)
    return `${head} Accendere l'interruttore è la tua scelta: resta registrata con la data.`
  return `${head} Eccezione accettata da te il ${formatted}. La candidatura rapida è un'altra eccezione, in Candidature.`
}

/** Esito di robots.txt all'ultima lettura: un'informazione, mai un blocco (decisione del 06/12/2026). */
export function robotsText(r: RobotsOut): string {
  const rule = r.allowed
    ? "consente la lettura automatica"
    : "chiede di non leggere in automatico (solo un'informazione: la lettura continua)"
  const pace = r.crawl_delay
    ? ` · chiede ${r.crawl_delay} s tra una richiesta e l'altra`
    : ""
  return `robots.txt di ${r.host}: ${rule}${pace}`
}
