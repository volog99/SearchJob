// Mappa degli annunci (spec connettori e carriera §2.7): fasce di colore per tempo di tragitto e punti raggruppati
// per comune. Logica pura, senza Leaflet: la provano i test unitari.
import type { JobWithMatch, MapPoint } from "@/client"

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
