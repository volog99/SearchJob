// Frasi italiane del monitor, composte solo dai campi chiusi degli eventi (dal backend non arriva testo libero).
import type { Group, MonitorEvent } from "./model"

export type RoleLabels = Record<string, string>

// Stessi nomi di `core/task_labels.py` (il test li confronta).
export const TASK_NAMES: Record<string, string> = {
  "document.extract": "Lettura di un documento",
  "document.analyze": "Analisi di un documento",
  "search.run": "Ricerca annunci",
  "discovery.run": "Ricerca di nuove fonti",
  "job.import": "Importazione di un annuncio",
  "application.form": "Compilazione del modulo di candidatura",
  "interview.prep": "Preparazione al colloquio",
  "profile.checks": "Controllo del profilo",
  "cv.refresh": "Aggiornamento del CV",
  "letter.refresh": "Aggiornamento della lettera",
  "autoapply.prepare": "Candidature inviate da sole",
  "sources.find": "Ricerca di nuove fonti",
  "backup.run": "Backup dei dati",
  "affinita.scarica": "Scaricamento del modello di affinità",
  "esco.scarica": "Scaricamento dei dati ESCO",
  "devmode.run": "Modifica in modalità sviluppo",
  "inquiry.run": "Indagine su chi assume",
}

// Nomi delle funzioni registrate con `register_periodic`; quelli ambigui restano «Pianificazione».
const PERIODIC_NAMES: Record<string, string> = {
  schedule_due: "Ricerche programmate",
  poll_replies: "Controllo delle risposte",
  poll_followups: "Solleciti delle candidature",
  poll_reminders: "Promemoria degli obblighi",
  poll_updates: "Controllo degli aggiornamenti",
  poll_weekly: "Riepilogo settimanale",
  poll_monthly: "Manutenzione mensile",
  poll_daily_check: "Controllo giornaliero delle chiavi",
  poll_auto_find: "Ricerca automatica di aziende",
  poll_outreach: "Contatti con le aziende",
  poll_fuel: "Prezzo dei carburanti",
  poll_sfl: "Controllo del Supporto Formazione e Lavoro",
  release_idle: "Pausa del modello di affinità",
  poll_esco_update: "Controllo degli aggiornamenti ESCO",
  daily_cleanup: "Pulizia giornaliera",
}

const CATEGORIES = {
  rete: "rete",
  chiave: "chiave non valida",
  limite: "limite raggiunto",
  non_disponibile: "non disponibile",
  risposta_non_valida: "risposta non valida",
  troncata: "risposta troncata",
  interno: "errore interno",
}

const SKIP_REASONS = {
  budget: "budget esaurito",
  privacy: "privacy",
  conferma: "serve conferma",
  immagini: "non legge le immagini",
  non_avviabile: "non avviabile",
}

const NOT_RUN_REASONS = {
  nessun_modello: "nessun modello AI collegato",
  chiave_mancante: "la chiave scelta non c'è più",
  serve_pc: "serve un modello sul PC",
  tutti_saltati: "tutti i modelli saltati",
}

const OPERATIONS = {
  siti: "Ricerca di siti",
  a_mano: "Sito aggiunto a mano",
  reimpara: "Sito imparato di nuovo",
  attiva: "Attivazione di fonti",
}

const whole = new Intl.NumberFormat("it-IT", { useGrouping: true })
const tenth = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 })

export function formatSeconds(seconds: number): string {
  if (seconds < 10) return `${tenth.format(seconds)} s`
  const s = Math.round(seconds)
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`
}

const count = (n: number, one: string, many: string) =>
  `${whole.format(n)} ${n === 1 ? one : many}`

const optional = (
  n: number | null | undefined,
  one: string,
  many: string,
): string | null => (n == null ? null : count(n, one, many))

export function activityName(kind: string, name: string): string {
  return kind === "pianificazione"
    ? (PERIODIC_NAMES[name] ?? "Pianificazione")
    : (TASK_NAMES[name] ?? "Operazione in corso")
}

const roleName = (role: string, roles: RoleLabels) =>
  roles[role] ?? (role || "ruolo sconosciuto")

function parts(
  event: MonitorEvent,
  roles: RoleLabels,
): (string | null | undefined)[] {
  switch (event.type) {
    case "attivita":
      return [
        activityName(event.kind, event.name),
        event.progress == null ? null : `${event.progress} %`,
      ]
    case "ai":
      return [
        `AI: ${roleName(event.role, roles)}`,
        event.local ? "sul PC" : "cloud",
        event.model,
        event.reserve ? "di riserva" : null,
      ]
    case "ai_salto":
      return [
        `Modello saltato: ${roleName(event.role, roles)}`,
        event.model,
        SKIP_REASONS[event.reason],
      ]
    case "ai_non_usata":
      return [
        `AI non usata: ${roleName(event.role, roles)}`,
        NOT_RUN_REASONS[event.reason],
      ]
    case "verifica":
      return ["Verifica del collegamento", event.provider]
    case "fonte":
      return [
        `Fonte ${event.name || event.kind}`,
        optional(event.jobs, "annuncio", "annunci"),
      ]
    case "documento":
      return [`Documento: ${event.document_type ?? "Documento"}`]
    case "errore_server":
      return [
        "Errore del server",
        `${event.method} ${event.route ?? ""}`.trim(),
      ]
    case "scoperta":
      return [
        OPERATIONS[event.operation],
        event.name,
        optional(event.found, "sito", "siti"),
      ]
    case "aziende":
      return ["Ricerca di aziende", optional(event.found, "azienda", "aziende")]
    case "link":
      return [
        "Controllo dei link",
        count(event.checked, "controllato", "controllati"),
        count(event.dead, "non più online", "non più online"),
      ]
    case "import":
      return [
        event.origin === "link"
          ? "Annuncio importato da un link"
          : "Annuncio importato da un testo",
      ]
    case "ripiego":
      return [
        `Lettura con l'AI di ${event.name || "una pagina"}`,
        optional(event.jobs, "annuncio", "annunci"),
      ]
    case "affinita":
      return ["Affinità ricalcolata", count(event.jobs, "annuncio", "annunci")]
    default: {
      const never: never = event
      return [String(never)]
    }
  }
}

/** La riga in italiano, con categoria dell'errore e durata se ci sono. */
export function phrase(event: MonitorEvent, roles: RoleLabels = {}): string {
  const failure = "failure" in event ? event.failure : null
  const seconds = "seconds" in event ? event.seconds : null
  return [
    ...parts(event, roles),
    failure ? CATEGORIES[failure.category] : null,
    seconds == null ? null : formatSeconds(seconds),
  ]
    .filter(Boolean)
    .join(" · ")
}

/** Dettaglio tecnico, mostrato al clic. */
export function details(event: MonitorEvent): string[] {
  const out: string[] = []
  if (event.type === "ai") {
    if (event.provider) out.push(`Fornitore: ${event.provider}`)
    if (event.input_tokens != null || event.output_tokens != null)
      out.push(
        `${whole.format(event.input_tokens ?? 0)} + ${whole.format(event.output_tokens ?? 0)} token`,
      )
    if (event.cache_tokens)
      out.push(`${whole.format(event.cache_tokens)} token dalla cache`)
    if ((event.attempt ?? 1) > 1) out.push(`Tentativo ${event.attempt}`)
  }
  if (event.type === "attivita" && (event.attempt ?? 1) > 1)
    out.push(`Tentativo ${event.attempt}`)
  if (event.type === "fonte" && event.name) out.push(`Tipo: ${event.kind}`)
  if ("failure" in event && event.failure)
    out.push(`Classe dell'errore: ${event.failure.error_class}`)
  return out
}

/** Titolo di un gruppo: il nome del lavoro; per le chiamate sciolte il ruolo o il genere dell'operazione. */
export function groupTitle(group: Group, roles: RoleLabels): string {
  if (group.head?.event.type === "attivita")
    return activityName(group.head.event.kind, group.head.event.name)
  const event = group.rows[0]?.event
  if (!event) return "Operazione"
  if (
    event.type === "ai" ||
    event.type === "ai_salto" ||
    event.type === "ai_non_usata"
  )
    return roleName(event.role, roles)
  return TITLES[event.type]
}

const TITLES: Record<MonitorEvent["type"], string> = {
  attivita: "Operazione in corso",
  ai: "AI",
  ai_salto: "AI",
  ai_non_usata: "AI",
  verifica: "Verifica",
  fonte: "Fonte",
  documento: "Documento",
  errore_server: "Errore del server",
  scoperta: "Scoperta di fonti",
  aziende: "Aziende",
  link: "Link",
  import: "Importazione",
  ripiego: "Lettura di una pagina",
  affinita: "Affinità",
}
