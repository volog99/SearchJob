// Filtri degli Annunci (spec otto funzioni §2.3), gemelli di backend/searchjob/jobs/saved_filters.py: i due lati
// si provano sugli stessi casi (tests/unit/fixtures/job-filters.json). Un filtro vuoto non filtra nulla.
export type JobFilters = {
  q?: string
  luogo?: string
  minuti?: number
  remoto?: boolean
  ral?: number
  punteggio?: number
  fonte?: string
  mansione?: string
  giorni?: number
  /** «Cosa»: mansioni separate da virgola (titolo o mestiere). */
  ruoli?: string
  /** Parole da escludere, separate da virgola. */
  escludi?: string
  contratto?: string
  /** Raggio in km: vale per la ricerca presso le fonti, non filtra l'elenco. */
  raggio?: number
}

export type FilterableJob = {
  source?: string | null
  created_at?: string | null
  occupation_label?: string | null
  data?: Record<string, unknown> | null
  score?: number | null
  commute_minutes?: number | null
}

export const FILTER_KEYS = [
  "q",
  "luogo",
  "minuti",
  "remoto",
  "ral",
  "punteggio",
  "fonte",
  "mansione",
  "giorni",
  "ruoli",
  "escludi",
  "contratto",
  "raggio",
] as const

const REMOTE = /\b(remot[oaie]|remote|smart working|da casa|telelavoro)\b/i

const fold = (v: unknown) =>
  String(v ?? "")
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()

/** Elenco scritto a mano: voci separate da virgola, punto e virgola o a capo, senza accenti. */
export const listOf = (v: unknown) =>
  String(v ?? "")
    .split(/[,;\n]/)
    .map((w) => fold(w).trim())
    .filter(Boolean)

/** Stipendio annuo lordo stimato: RAL com'è; un importo al mese ×13 (anche se netto: è solo un filtro). */
export function annualSalary(data: Record<string, unknown>): number | null {
  const values = [data.salary_max, data.salary_min].filter(
    (v): v is number => typeof v === "number" && v > 0,
  )
  if (!values.length) return null
  const top = Math.max(...values)
  const unit = data.salary_unit
  return unit === "ral" || (unit == null && top >= 10_000) ? top : top * 13
}

export function matchesFilters(
  job: FilterableJob,
  f: JobFilters,
  now: number = Date.now(),
): boolean {
  const data = job.data ?? {}
  const words = fold(f.q).split(/\s+/).filter(Boolean)
  if (words.length) {
    const hay = fold([data.title, data.company, data.description].join(" "))
    if (!words.every((w) => hay.includes(w))) return false
  }
  const roles = listOf(f.ruoli)
  if (roles.length) {
    const label = fold(`${data.title ?? ""} ${job.occupation_label ?? ""}`)
    if (!roles.some((r) => label.includes(r))) return false
  }
  const bad = listOf(f.escludi)
  if (bad.length) {
    const hay = fold([data.title, data.company, data.description].join(" "))
    if (bad.some((w) => hay.includes(w))) return false
  }
  const kind = fold(f.contratto).trim()
  if (kind && !fold(data.contract).includes(kind)) return false
  const place = fold(f.luogo).trim()
  if (place && !fold(`${data.location} ${data.comune}`).includes(place))
    return false
  if (f.minuti && job.commute_minutes != null && job.commute_minutes > f.minuti)
    return false // senza tempo calcolato l'annuncio resta visibile
  if (
    f.remoto &&
    !REMOTE.test([data.title, data.location, data.description].join(" "))
  )
    return false
  if (f.ral) {
    const pay = annualSalary(data)
    if (pay == null || pay < f.ral) return false
  }
  if (f.punteggio && (job.score == null || job.score < f.punteggio))
    return false
  if (f.fonte && job.source !== f.fonte) return false
  if (f.mansione && job.occupation_label !== f.mansione) return false
  if (f.giorni && job.created_at) {
    const since = now - f.giorni * 86_400_000
    if (new Date(job.created_at).getTime() < since) return false
  }
  return true
}

/** Solo i filtri impostati (per l'URL e per salvare una ricerca). */
export function activeFilters(f: JobFilters): JobFilters {
  const out: Record<string, unknown> = {}
  for (const k of FILTER_KEYS) {
    const v = f[k]
    if (v !== undefined && v !== null && v !== "" && v !== false && v !== 0)
      out[k] = v
  }
  return out as JobFilters
}

/** Filtri letti dall'URL, con i tipi giusti (valori estranei ignorati). */
export function readFilters(search: Record<string, unknown>): JobFilters {
  const num = (v: unknown) => (Number(v) > 0 ? Number(v) : undefined)
  const str = (v: unknown) =>
    typeof v === "string" && v.trim() ? v.trim() : undefined
  return activeFilters({
    q: str(search.q),
    luogo: str(search.luogo),
    minuti: num(search.minuti),
    remoto: search.remoto === true || search.remoto === "true" || undefined,
    ral: num(search.ral),
    punteggio: num(search.punteggio),
    fonte: str(search.fonte),
    mansione: str(search.mansione),
    giorni: num(search.giorni),
    ruoli: str(search.ruoli),
    escludi: str(search.escludi),
    contratto: str(search.contratto),
    raggio: num(search.raggio),
  })
}

export const sameFilters = (a: JobFilters, b: JobFilters) =>
  JSON.stringify(activeFilters(a), [...FILTER_KEYS].sort()) ===
  JSON.stringify(activeFilters(b), [...FILTER_KEYS].sort())
