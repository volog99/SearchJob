// «Dal tuo elenco» (spec estrazione locale §3): cosa vuol dire l'esito di ogni sito e come si attivano i selezionati
// con le rotte che esistono già («Aggiungi a mano» classifica di nuovo il sito, poi «Attiva» la proposta).
import type { Source, UserSiteOut } from "@/client"
import { errorText } from "@/lib/errorText"

/** Esito della classificazione (`jobs.classify.Kind`) in parole semplici; `null` = sito non letto. */
export const OUTCOME_REASON: Record<string, string> = {
  api_ufficiale: "Ha un'API ufficiale: serve una chiave tua.",
  endpoint_pubblico: "Gli annunci si leggono direttamente, senza AI.",
  jsonld_ats: "Gli annunci si leggono direttamente, senza AI.",
  layout:
    "Nessun dato pronto: il sito si impara una volta con l'AI, o si legge con il modello locale.",
  solo_email:
    "Il sito vieta la lettura automatica: si usano i suoi avvisi email.",
  vietato:
    "SearchJob non lo legge (rete privata, portale vietato o aggregatore).",
}

export const NOT_READ =
  "Non si è riusciti a leggerlo nella verifica (sito chiuso, irraggiungibile o che rifiuta le richieste)."
export const NO_ADDRESS = "Manca l'indirizzo: aggiungilo a mano qui sopra."

/** Esiti che «Attiva selezionati» sa trattare. */
const ACTIVATABLE = new Set([
  "api_ufficiale",
  "endpoint_pubblico",
  "jsonld_ats",
  "layout",
  "solo_email",
])
/** Classi che si attivano subito, senza AI; `layout` resta tra le proposte («Impara» chiede il costo). */
const DIRECT = new Set([
  "api_ufficiale",
  "endpoint_pubblico",
  "jsonld_ats",
  "solo_email",
])

export function siteReason(site: UserSiteOut): string {
  if (!site.address) return NO_ADDRESS
  if (!site.outcome) return NOT_READ
  return OUTCOME_REASON[site.outcome] ?? site.outcome
}

/** Si può selezionare: ha un indirizzo, un esito leggibile e non è già tra le fonti del profilo. */
export const selectable = (site: UserSiteOut) =>
  Boolean(site.address) &&
  ACTIVATABLE.has(site.outcome ?? "") &&
  !site.source_status

export const siteUrl = (address: string) =>
  address.includes("://") ? address : `https://${address}/`

export type ActivationSummary = {
  active: string[]
  toLearn: string[]
  failed: string[]
}

export type ActivationApi = {
  addByHand: (url: string) => Promise<Source>
  activate: (
    domain: string,
    kind: string,
  ) => Promise<{ status: string; reason?: string }>
}

/** Uno alla volta (ritmo moderato per sito): proposta, poi attivazione se non serve l'AI. */
export async function activateSites(
  sites: UserSiteOut[],
  api: ActivationApi,
  onStep: (done: number) => void = () => {},
): Promise<ActivationSummary> {
  const out: ActivationSummary = { active: [], toLearn: [], failed: [] }
  for (const [i, site] of sites.entries()) {
    onStep(i)
    try {
      const source = await api.addByHand(siteUrl(site.address ?? ""))
      const cfg = (source.config ?? {}) as Record<string, unknown>
      const classe = typeof cfg.classe === "string" ? cfg.classe : ""
      if (source.status !== "proposta") out.active.push(site.name)
      else if (!DIRECT.has(classe)) out.toLearn.push(site.name)
      else {
        const done = await api.activate(String(cfg.domain ?? ""), classe)
        if (done.status === "non_trovata" || done.status === "non_leggibile")
          out.failed.push(`${site.name}: ${done.reason || done.status}`)
        else out.active.push(site.name)
      }
    } catch (e) {
      out.failed.push(`${site.name}: ${errorText(e)}`)
    }
  }
  onStep(sites.length)
  return out
}
