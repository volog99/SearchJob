// Pagine recenti per Ctrl K (F48): le ultime 4 visitate in questo browser, la più recente prima.
// Solo l'indirizzo e il nome della pagina: nessun dato del profilo.

import { SECTIONS } from "@/components/Settings/settingsSectionList"
import { GO } from "@/lib/shortcuts"

const KEY = "searchjob:pagine-recenti"
const MAX = 4

export type RecentPage = { path: string; label: string }

export function readRecent(): RecentPage[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]")
    if (!Array.isArray(raw)) return []
    return raw
      .filter(
        (x): x is RecentPage =>
          typeof x?.path === "string" &&
          x.path.startsWith("/") &&
          typeof x?.label === "string",
      )
      .slice(0, MAX)
  } catch {
    return []
  }
}

/** Registra la pagina in cima; una già presente sale in cima, mai doppioni. */
export function rememberPage(page: RecentPage): void {
  if (!page.path.startsWith("/") || !page.label) return
  try {
    const next = [
      page,
      ...readRecent().filter((p) => p.path !== page.path),
    ].slice(0, MAX)
    localStorage.setItem(KEY, JSON.stringify(next))
  } catch {
    // archivio del browser non disponibile: la palette parte senza recenti
  }
}

/** Nome da mostrare per un indirizzo: pagine principali e sezioni delle Impostazioni; altrimenti nessuno. */
export const cleanPath = (raw: string): string => raw.replace(/\/+$/, "") || "/"

export function labelOf(raw: string): string | null {
  const path = cleanPath(raw) // «/aziende/» e «/aziende» sono la stessa pagina
  const page = Object.values(GO).find((g) => g.path === path)
  if (page) return page.label
  const section = SECTIONS.find((s) => `/settings/${s.id}` === path)
  if (section) return `Impostazioni › ${section.title}`
  return null
}
