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
  adattatore:
    "Lo legge già un lettore dedicato di SearchJob, senza AI: si accende quella fonte.",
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
  "adattatore",
])
/** Classi che si attivano subito, senza AI; `layout` resta tra le proposte («Impara» chiede il costo). */
const DIRECT = new Set([
  "api_ufficiale",
  "endpoint_pubblico",
  "jsonld_ats",
  "solo_email",
])

export const IN_PROPOSALS = "Tra le proposte: selezionalo per attivarlo da qui."
export const IN_USE = "Già tra le tue fonti."

/** Motivo dell'esito: quello vero della verifica (`motivo` dell'elenco), altrimenti il significato dell'esito. */
export function siteReason(site: UserSiteOut): string {
  if (!site.address) return NO_ADDRESS
  if (site.reason) return site.reason
  if (!site.outcome) return NOT_READ
  return OUTCOME_REASON[site.outcome] ?? site.outcome
}

/** Riga sotto il nome: dove sta già il sito, oppure il motivo dell'esito. */
export function siteNote(site: UserSiteOut): string {
  if (site.source_status === "proposta") return IN_PROPOSALS
  if (site.source_status) return IN_USE
  return siteReason(site)
}

/** Nota tecnica sotto il motivo: esito, lettore dedicato, pagina che si riempie solo con JavaScript. */
export function siteTechnical(site: UserSiteOut): string {
  const parts = [site.outcome ?? "non letto"]
  if (site.outcome === "adattatore" && site.adapter) parts.push(site.adapter)
  if (site.serve_js) parts.push("serve JavaScript")
  return parts.join(" · ")
}

/** Si può selezionare: ha un indirizzo, un esito leggibile e non è già una fonte (una proposta sì). */
export const selectable = (site: UserSiteOut) =>
  Boolean(site.address) &&
  ACTIVATABLE.has(site.outcome ?? "") &&
  (!site.source_status || site.source_status === "proposta")

export const siteUrl = (address: string) =>
  address.includes("://") ? address : `https://${address}/`

/** Pagina da cui attivare: la sezione lavoro usata nella verifica, altrimenti la home. */
export const activationUrl = (site: UserSiteOut) =>
  site.page || siteUrl(site.address ?? "")

export type ActivationSummary = {
  active: string[]
  toLearn: string[]
  toFinish: string[]
  failed: string[]
}

/** Cosa manca a una fonte che non è «attiva» dopo «Attiva selezionati». */
const MISSING: Record<string, string> = {
  in_attesa_chiave: "serve una chiave tua (vedi «Da sistemare»)",
  da_configurare: "da configurare (vedi «Da sistemare»)",
  solo_email:
    "si usano i suoi avvisi email: attivali sul sito (guida tra le fonti)",
  da_aggiornare: "già tra le fonti, da reimparare",
  disattiva: "già tra le fonti, ma spenta",
  errore: "già tra le fonti, ma in errore",
}
const missing = (status: string) => MISSING[status] ?? `stato «${status}»`

export type ActivationApi = {
  addByHand: (url: string) => Promise<Source>
  activate: (
    domain: string,
    kind: string,
    adapter?: string,
  ) => Promise<{ status: string; reason?: string }>
}

/** Uno alla volta (ritmo moderato per sito): proposta, poi attivazione se non serve l'AI. */
export async function activateSites(
  sites: UserSiteOut[],
  api: ActivationApi,
  onStep: (done: number) => void = () => {},
): Promise<ActivationSummary> {
  const out: ActivationSummary = {
    active: [],
    toLearn: [],
    toFinish: [],
    failed: [],
  }
  // solo «attiva» conta come attivata; il resto dice cosa manca
  const place = (name: string, status: string, reason?: string) => {
    if (status === "attiva") out.active.push(name)
    else if (status === "proposta" || status === "conferma_costo")
      out.toLearn.push(name)
    else if (status === "non_trovata" || status === "non_leggibile")
      out.failed.push(`${name}: ${reason || status}`)
    else out.toFinish.push(`${name}: ${missing(status)}`)
  }
  for (const [i, site] of sites.entries()) {
    onStep(i)
    try {
      if (site.outcome === "adattatore") {
        // lo legge un lettore dedicato: si accende quella fonte, nessuna proposta da «Aggiungi a mano»
        const done = await api.activate(
          site.address ?? "",
          "adattatore",
          site.adapter ?? undefined,
        )
        place(site.name, done.status, done.reason)
        continue
      }
      const source = await api.addByHand(activationUrl(site))
      const cfg = (source.config ?? {}) as Record<string, unknown>
      const classe = typeof cfg.classe === "string" ? cfg.classe : ""
      if (source.status !== "proposta") place(site.name, source.status ?? "")
      else if (!DIRECT.has(classe)) out.toLearn.push(site.name)
      else {
        const done = await api.activate(String(cfg.domain ?? ""), classe)
        place(site.name, done.status, done.reason)
      }
    } catch (e) {
      out.failed.push(`${site.name}: ${errorText(e)}`)
    }
  }
  onStep(sites.length)
  return out
}
