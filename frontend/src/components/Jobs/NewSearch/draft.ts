// Bozza della «Nuova ricerca» (F12, F13): i campi come li compila la persona (elenchi veri, numeri, interruttori) e il
// ritorno ai filtri semplici che il server salva (`JobFilters`). Ogni campo è facoltativo: bozza vuota = «come nel
// profilo e nelle Preferenze».
import { activeFilters, type JobFilters, listOf } from "@/lib/jobFilters"

export type Draft = {
  ruoli: string[]
  escludi: string[]
  luogo: string
  raggio?: number
  contratto?: string
  minuti?: number
  remoto: boolean
  ral?: number
  /** Punteggio minimo 0-100 (la finestra lo sceglie come voto da 1 a 10). */
  punteggio?: number
  fonte?: string
  giorni?: number
}

export const EMPTY_DRAFT: Draft = {
  ruoli: [],
  escludi: [],
  luogo: "",
  remoto: false,
}

export type Frequency = "manuale" | "automatica" | "giornaliera" | "settimanale"

export const FREQUENCIES: { value: Frequency; label: string }[] = [
  { value: "manuale", label: "Solo a mano" },
  { value: "automatica", label: "Con la ricerca automatica" },
  { value: "giornaliera", label: "Ogni giorno" },
  { value: "settimanale", label: "Ogni settimana" },
]

export const frequencyLabel = (f: string | null | undefined) =>
  FREQUENCIES.find((x) => x.value === f)?.label ?? "Solo a mano"

export const CONTRACTS = [
  "Indeterminato",
  "Determinato",
  "Somministrazione",
  "Apprendistato",
  "Partita IVA",
]
export const RADII = [10, 20, 30, 50, 100]
export const DAYS = [1, 3, 7, 14, 30]

/** Voci scritte a mano come le legge il server: maiuscole e accenti dell'utente restano, i doppioni no. */
const items = (v: unknown): string[] => {
  const seen = new Set<string>()
  const out: string[] = []
  for (const part of String(v ?? "").split(/[,;\n]/)) {
    const text = part.trim()
    const key = text.toLowerCase()
    if (text && !seen.has(key)) {
      seen.add(key)
      out.push(text)
    }
  }
  return out
}

export function draftFromFilters(f: JobFilters): Draft {
  return {
    ruoli: items(f.ruoli),
    escludi: items(f.escludi),
    luogo: (f.luogo ?? "").trim(),
    raggio: f.raggio || undefined,
    contratto: f.contratto?.trim() || undefined,
    minuti: f.minuti || undefined,
    remoto: Boolean(f.remoto),
    ral: f.ral || undefined,
    punteggio: f.punteggio || undefined,
    fonte: f.fonte || undefined,
    giorni: f.giorni || undefined,
  }
}

const sameSet = (a: string[], b: string[]) => {
  const x = new Set(a.map((v) => v.toLowerCase()))
  const y = new Set(b.map((v) => v.toLowerCase()))
  return x.size === y.size && [...x].every((v) => y.has(v))
}

/** I filtri da salvare. Le mansioni del profilo, lasciate come sono, non sono un filtro: la ricerca le usa già. */
export function filtersFromDraft(d: Draft, profileRoles: string[]): JobFilters {
  const own = d.ruoli.length > 0 && !sameSet(d.ruoli, profileRoles)
  return activeFilters({
    ruoli: own ? d.ruoli.join(", ") : undefined,
    escludi: d.escludi.length ? d.escludi.join(", ") : undefined,
    luogo: d.luogo.trim() || undefined,
    raggio: d.raggio,
    contratto: d.contratto,
    minuti: d.minuti,
    remoto: d.remoto || undefined,
    ral: d.ral,
    punteggio: d.punteggio,
    fonte: d.fonte,
    giorni: d.giorni,
  })
}

export type Chip = { label: string; key: keyof Draft; value: string }
export type Defaults = { zone?: string; radius?: number }

const euro = (n: number) => n.toLocaleString("it-IT")

/** I filtri attivi come chip. Le mansioni del profilo (non cambiate) si mostrano comunque, come scelte già fatte. */
export function activeChips(
  d: Draft,
  _profileRoles: string[],
  defaults: Defaults,
): Chip[] {
  const out: Chip[] = []
  for (const r of d.ruoli) out.push({ label: r, key: "ruoli", value: r })
  for (const w of d.escludi)
    out.push({ label: `senza «${w}»`, key: "escludi", value: w })
  if (d.luogo.trim())
    out.push({
      label: d.raggio
        ? `entro ${d.raggio} km da ${d.luogo.trim()}`
        : `da ${d.luogo.trim()}`,
      key: "luogo",
      value: d.luogo,
    })
  else if (d.raggio)
    out.push({
      label: `entro ${d.raggio} km${defaults.zone ? ` da ${defaults.zone}` : ""}`,
      key: "raggio",
      value: String(d.raggio),
    })
  if (d.contratto)
    out.push({
      label: d.contratto.charAt(0).toUpperCase() + d.contratto.slice(1),
      key: "contratto",
      value: d.contratto,
    })
  if (d.minuti)
    out.push({
      label: `tragitto fino a ${d.minuti} min`,
      key: "minuti",
      value: String(d.minuti),
    })
  if (d.remoto) out.push({ label: "solo remoto", key: "remoto", value: "1" })
  if (d.ral)
    out.push({
      label: `da ${euro(d.ral)} € l'anno`,
      key: "ral",
      value: String(d.ral),
    })
  if (d.punteggio)
    out.push({
      label: `punteggio da ${d.punteggio}`,
      key: "punteggio",
      value: String(d.punteggio),
    })
  if (d.fonte) out.push({ label: d.fonte, key: "fonte", value: d.fonte })
  if (d.giorni)
    out.push({
      label: d.giorni === 1 ? "ultime 24 ore" : `ultimi ${d.giorni} giorni`,
      key: "giorni",
      value: String(d.giorni),
    })
  return out
}

export function removeChip(d: Draft, key: keyof Draft, value: string): Draft {
  if (key === "ruoli" || key === "escludi")
    return { ...d, [key]: d[key].filter((v) => v !== value) }
  if (key === "luogo") return { ...d, luogo: "" }
  if (key === "remoto") return { ...d, remoto: false }
  return { ...d, [key]: undefined }
}

/** «Magazziniere e Carrellista, Bologna e 30 km»: segue i filtri finché la persona non scrive un nome. */
export function autoName(
  d: Draft,
  defaults: Defaults & { roles?: string[] },
): string {
  const roles = d.ruoli.length ? d.ruoli : (defaults.roles ?? [])
  const what = roles.length ? roles.slice(0, 2).join(" e ") : "Dal profilo"
  const where = d.luogo.trim() || defaults.zone || ""
  const radius = d.raggio ?? defaults.radius
  const tail = where
    ? radius && (d.luogo.trim() || d.raggio || defaults.zone)
      ? `${where} e ${radius} km`
      : where
    : ""
  const name = tail ? `${what}, ${tail}` : what
  return d.contratto ? `${name}, ${d.contratto.toLowerCase()}` : name
}

export { listOf }
