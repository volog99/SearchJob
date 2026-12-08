// Chiavi di cache condivise (F1, F11): un solo posto, così chi scrive e chi legge usano la stessa chiave.
import type { QueryClient } from "@tanstack/react-query"

type Id = string | null | undefined

/** Elenco dei profili: lo legge anche la «Scheda personale». */
export const PROFILES_KEY = ["profiles"] as const

/** Dati di un profilo: `profileKey(id, "answers")`, `profileKey(id, "preferences")`… */
export const profileKey = (id: Id, ...parts: unknown[]) =>
  ["profile", id, ...parts] as const

/** Dopo ogni modifica al profilo: rilegge l'elenco (scheda) e tutti i dati del profilo. */
export function refreshProfile(queryClient: QueryClient, id: Id) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: PROFILES_KEY }),
    queryClient.invalidateQueries({ queryKey: profileKey(id) }),
  ])
}

/**
 * Dopo una modifica: rilegge davvero da capo. `invalidateQueries` da solo, se la prima lettura è ancora in
 * corso (nessun dato in cache), si accoda a quella e mostra la risposta di prima della modifica (errore 317).
 */
export async function refetchAfterWrite(
  queryClient: QueryClient,
  queryKey: readonly unknown[],
) {
  await queryClient.cancelQueries({ queryKey })
  return queryClient.invalidateQueries({ queryKey })
}

/** Radici delle chiavi degli altri ambiti (F1): chi legge e chi invalida usano lo stesso nome. */
export const K = {
  affinityStatus: "affinity-status",
  escoStatus: "esco-status", // dati ESCO scaricati dall'app (T3b)
  aiAdvice: "ai-advice", // consiglio sull'AI dal primo avvio (F41)
  similarJobs: "similar-jobs",
  inquiry: "inquiry", // indagine online su chi assume
  knownContacts: "known-contacts", // CRM: chi conosco nell'azienda dell'annuncio
  jobAttachments: "job-attachments", // allegati della pagina dell'annuncio (spec JS e formati §6)
  quickSearch: "quick-search",
  currentUser: "currentUser",
  actionFailures: "action-failures",
  agentErrors: "agent-errors",
  ai: "ai",
  aiEstimate: "ai-estimate",
  aiRoles: "ai-roles",
  appSettings: "app-settings",
  monitorStatus: "monitor-status",
  monitorRoles: "monitor-roles",
  collaudo: "collaudo",
  maintenance: "maintenance",
  startupStatus: "startup-status",
  updates: "updates",
  applications: "applications",
  applicationPosting: "application-posting", // copia dell'annuncio salvata con la candidatura (F26)
  catalog: "catalog",
  chat: "chat",
  commute: "commute",
  jobCompany: "job-company",
  companies: "companies",
  companyOverview: "company-overview", // R10a: panoramica per azienda (annunci, candidature, contatti)
  completeness: "completeness",
  connectors: "connectors",
  contact: "contact",
  contacts: "contacts",
  cv: "cv",
  dashboard: "dashboard",
  agenda: "agenda", // «Prossimo impegno» del Pannello (R9)
  aiSpend: "ai-spend", // spesa AI del mese nella barra di stato (R9, F54)
  dashboardSystem: "dashboard-system",
  debriefs: "debriefs",
  devChange: "dev-change",
  devChanges: "dev-changes",
  devMode: "dev-mode",
  documentData: "document-data",
  documentText: "document-text",
  documentReading: "document-reading",
  events: "events",
  fuelPrices: "fuel-prices",
  insightProposals: "insight-proposals",
  insights: "insights",
  andamento: "andamento",
  jobs: "jobs",
  savedSearches: "saved-searches",
  searchEstimate: "search-estimate",
  journal: "journal",
  mail: "mail",
  mcpConfig: "mcp-config",
  noteLinks: "note-links",
  noteTargets: "note-targets",
  noteVersions: "note-versions",
  notices: "notices",
  notifications: "notifications",
  obligations: "obligations",
  offerContacts: "offer-contacts",
  offers: "offers",
  outreach: "outreach",
  plugins: "plugins",
  prep: "prep",
  publicServices: "public-services",
  profileDeleteSummary: "profile-delete-summary",
  reviews: "reviews",
  searchLast: "search-last",
  sectors: "sectors",
  signupOpen: "signup-open",
  simulation: "simulation",
  atsCompanies: "ats-companies",
  learning: "learning",
  sources: "sources",
  sourcesLimits: "sources-limits",
  sourcesRaw: "sources-raw",
  stories: "stories",
  summons: "summons",
  supports: "supports",
  tasksActive: "tasks-active",
  userActions: "user-actions",
  users: "users",
  vault: "vault",
} as const
