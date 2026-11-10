// Regole della finestra «Gestisci profili» (spec 2026-11-10 §2): le stesse del server, dette prima di inviare.

type Named = { id?: string | null; name?: string | null }
type Summary = {
  jobs: number
  applications: number
  documents: number
  contacts: number
}

/** Voce del selettore che apre la finestra «Gestisci profili». */
export const MANAGE = "__manage__"
export const NO_NAME = "Profilo senza nome"
const MAX_NAME = 120

export const profileLabel = (p?: Named | null) => p?.name?.trim() || NO_NAME

const key = (s?: string | null) => (s ?? "").trim().toLocaleLowerCase("it")

/** Errore del nome (nuovo o rinominato) o `null`; `selfId` è il profilo che si sta rinominando. */
export function nameError(name: string, profiles: Named[], selfId?: string) {
  if (!name.trim()) return "Scrivi un nome"
  if (name.trim().length > MAX_NAME) return `Al massimo ${MAX_NAME} caratteri`
  const taken = profiles.some(
    (p) => p.id !== selfId && key(p.name) === key(name),
  )
  return taken ? "Hai già un profilo con questo nome" : null
}

/** «Elimina per sempre» si accende solo se il nome scritto coincide (spazi ai lati e maiuscole ignorati). */
export const confirmMatches = (typed: string, profile: Named) =>
  typed.trim() !== "" && key(typed) === key(profileLabel(profile))

/** Perché «Elimina» è spento: l'unico profilo non si elimina. */
export const deleteHint = (count: number) =>
  count <= 1 ? "È il tuo unico profilo: non si può eliminare" : null

const WORDS: [keyof Summary, string, string][] = [
  ["jobs", "annuncio", "annunci"],
  ["applications", "candidatura", "candidature"],
  ["documents", "documento", "documenti"],
  ["contacts", "contatto", "contatti"],
]

/** Cosa si perde eliminando il profilo; i conteggi a zero non si mostrano. */
export function summaryText(s: Summary) {
  const parts = WORDS.filter(([k]) => s[k] > 0).map(
    ([k, one, many]) => `${s[k]} ${s[k] === 1 ? one : many}`,
  )
  return parts.length
    ? `Si perdono per sempre: ${parts.join(", ")}.`
    : "Il profilo è vuoto: non si perde nessun dato."
}

/** Profilo da rendere attivo dopo l'eliminazione: il primo rimasto se si elimina l'attivo, altrimenti `null`. */
export function nextActive(
  profiles: Named[],
  deletedId: string,
  activeId: string | null | undefined,
) {
  if (deletedId !== activeId) return null
  return profiles.find((p) => p.id && p.id !== deletedId)?.id ?? null
}
