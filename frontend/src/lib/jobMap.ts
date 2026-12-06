// Mappa degli annunci (spec connettori e carriera §2.7): fasce di colore per tempo di tragitto e punti raggruppati
// per comune. Logica pura, senza Leaflet: la provano i test unitari.
import type { JobWithMatch, MapPoint } from "@/client"
import type { Posting } from "@/components/Jobs/JobRow"
import { voteFromScore } from "@/lib/vote"

export type Band = "vicino" | "medio" | "lontano" | "ignoto"
export const DEFAULT_MAX_MINUTES = 30 // senza «entro N minuti» nelle Preferenze (campo facoltativo)

const limit = (max?: number | null) =>
  max && max > 0 ? max : DEFAULT_MAX_MINUTES

/** Vicino entro il limite delle Preferenze, medio fino a una volta e mezzo, poi lontano. */
export function commuteBand(
  minutes: number | null | undefined,
  max?: number | null,
): Band {
  if (minutes == null) return "ignoto"
  const m = limit(max)
  if (minutes <= m) return "vicino"
  return minutes <= Math.round(m * 1.5) ? "medio" : "lontano"
}

export function bandLabels(max?: number | null): Record<Band, string> {
  const m = limit(max)
  const far = Math.round(m * 1.5)
  return {
    vicino: `entro ${m} min`,
    medio: `${m}–${far} min`,
    lontano: `oltre ${far} min`,
    ignoto: "tempo non calcolato",
  }
}

export type JobPlace = {
  key: string
  lat: number
  lon: number
  place: string
  minutes: number | null
  jobs: JobWithMatch[]
}

/** Punti degli annunci visibili, uno per luogo (stesso comune = stesso punto); `missing` = visibili senza posizione. */
export function groupJobs(
  jobs: JobWithMatch[],
  points: MapPoint[] | undefined,
): { places: JobPlace[]; missing: number } {
  const byId = new Map((points ?? []).map((p) => [p.id, p]))
  const places = new Map<string, JobPlace>()
  let missing = 0
  for (const j of jobs) {
    const p = byId.get(j.job.id ?? "")
    if (!p) {
      missing++
      continue
    }
    const key = `${p.lat},${p.lon}`
    const found = places.get(key)
    if (found) {
      found.jobs.push(j)
      if (p.minutes != null)
        found.minutes = Math.min(found.minutes ?? p.minutes, p.minutes)
    } else
      places.set(key, {
        key,
        lat: p.lat,
        lon: p.lon,
        place: p.place,
        minutes: p.minutes ?? null,
        jobs: [j],
      })
  }
  return { places: [...places.values()], missing }
}

/** Ordine dei punti: le aziende sotto, gli annunci sopra, l'annuncio scelto sopra tutti. */
export function markerZ(kind: "azienda" | "annuncio" | "scelto"): number {
  return { azienda: -1000, annuncio: 0, scelto: 1000 }[kind]
}

/**
 * Un'azienda senza coordinate sta al centro del comune, spesso sul punto di un annuncio: `shift` (0 = al suo
 * posto) dice di quante posizioni spostarla di lato, così annuncio e aziende restano visibili e cliccabili.
 */
export function layoutCompanies(
  companies: MapPoint[],
  places: JobPlace[],
): { point: MapPoint; shift: number }[] {
  const taken = new Map(places.map((p) => [`${p.lat},${p.lon}`, 1]))
  return companies.map((point) => {
    const key = `${point.lat},${point.lon}`
    const shift = taken.get(key) ?? 0
    taken.set(key, shift + 1)
    return { point, shift }
  })
}

/**
 * Gruppi di punti vicini. Da `disableClusteringAtZoom` (scala di una città) restano i punti di sempre, aziende
 * spostate di lato comprese: un clic sul gruppo ingrandisce sempre, senza aprire il ventaglio (che si
 * richiuderebbe alla scelta di un annuncio, quando i punti si rifanno).
 */
export const CLUSTER_OPTIONS = {
  animate: false, // i punti non si muovono sotto il puntatore
  maxClusterRadius: 50,
  disableClusteringAtZoom: 10,
  spiderfyOnMaxZoom: false,
  showCoverageOnHover: false,
}

/** Etichetta letta di un gruppo di punti vicini, senza parti a zero. */
export function clusterLabel(jobs: number, companies: number): string {
  const parts = [
    jobs && `${jobs} ${jobs === 1 ? "annuncio" : "annunci"}`,
    companies && `${companies} ${companies === 1 ? "azienda" : "aziende"}`,
  ].filter(Boolean)
  return `Gruppo: ${parts.join(" e ")}. Premi per aprirlo`
}

/** Stessi elementi nello stesso ordine, anche se l'array è nuovo. */
export function sameItems(a: unknown[], b: unknown[]): boolean {
  return a.length === b.length && a.every((x, i) => x === b[i])
}

export const titleOf = (j: JobWithMatch) =>
  (j.job.data as Posting | undefined)?.title || "Annuncio senza titolo"

export const minutesText = (m: number | null | undefined) =>
  m == null ? "tempo non calcolato" : `${m} min di tragitto`

/** Etichetta letta del punto di un luogo: titolo o numero di annunci, minuti, e se contiene l'annuncio scelto. */
/** Il voto migliore tra gli annunci del punto (è il numero nel cerchio); null se nessuno è valutato. */
export function placeVote(p: JobPlace): number | null {
  const scores = p.jobs.flatMap((j) => (j.match ? [j.match.score ?? 0] : []))
  return scores.length ? voteFromScore(Math.max(...scores)) : null
}

export function placeLabel(p: JobPlace, selectedId: string | null): string {
  const count = p.jobs.length
  const what = count === 1 ? titleOf(p.jobs[0]) : `${count} annunci`
  const chosen = p.jobs.some((j) => j.job.id === selectedId)
  const tail = chosen
    ? count === 1
      ? ", selezionato"
      : ", uno selezionato"
    : ""
  const vote = placeVote(p)
  const voteText =
    vote == null ? "" : `, ${count === 1 ? "voto" : "voto migliore"} ${vote}`
  return `${p.place}: ${what}, ${minutesText(p.minutes)}${voteText}${tail}`
}

/** Etichetta letta di un'azienda, senza parti vuote quando mancano nome o comune. */
export function companyLabel(c: MapPoint): string {
  const head = ["Azienda", c.name].filter(Boolean).join(" ")
  return `${[head, c.place].filter(Boolean).join(", ")}: ${minutesText(c.minutes)}`
}
