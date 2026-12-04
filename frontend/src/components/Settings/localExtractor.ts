// Modello locale dell'Estrattore (spec estrazione locale §4): nomi veri da `catalog/models.yaml` e dal Modelfile.
import type { KeyOut } from "@/client"

/** Id come lo elenca `ollama list` (con il tag, errore E2 n. 7). */
export const NUEXTRACT_ID = "nuextract3-searchjob:latest"

export const NUEXTRACT_COMMANDS = [
  "ollama pull numind/nuextract3:q4_k_m",
  "ollama create nuextract3-searchjob -f roles/estrattore/nuextract.Modelfile",
]

/** `true` se la «Verifica» di Ollama l'ha trovato, `false` se non c'è, `null` se Ollama non è collegato o verificato. */
export function nuextractInstalled(keys: KeyOut[]): boolean | null {
  const ollama = keys.filter((k) => k.service === "ollama" && k.checked_at)
  if (ollama.length === 0) return null
  return ollama.some((k) =>
    (k.offers ?? []).some((o) => o.id === NUEXTRACT_ID && o.ok === true),
  )
}
