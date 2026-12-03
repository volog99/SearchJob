// Nomi in chiaro delle fonti (spec Fase 10 §10.1): i nomi tecnici restano solo nella modalità esperta.
export const KIND_LABEL: Record<string, string> = {
  email_alert: "Avvisi email (LinkedIn, Indeed, InfoJobs…)",
  manual: "Annunci aggiunti a mano",
  jsonld: "Annunci letti direttamente",
  ats: "Annunci letti direttamente",
  public_endpoint: "Annunci letti direttamente",
  recipe_page: "Sito imparato (con l'AI, una volta)",
  api: "Serve una chiave",
  portale: "Solo avviso email",
  adzuna: "Adzuna",
  jooble: "Jooble",
  inpa: "Concorsi pubblici (inPA)",
  gu_concorsi: "Gazzetta Ufficiale, concorsi",
  agency: "Agenzie per il lavoro",
  jobspy: "Indeed Italia",
  arbeitnow: "Arbeitnow (da remoto)",
  remotive: "Remotive (da remoto)",
  remoteok: "Remote OK (da remoto)",
  eures: "EURES (centri per l'impiego italiani e UE)",
  jobicy: "Jobicy (da remoto)",
  himalayas: "Himalayas (da remoto)",
  weworkremotely: "We Work Remotely (da remoto)",
  hn_hiring: "Hacker News, «Who is hiring?»",
}

/** Classe del classificatore (`classify_site`) → cosa vuol dire per chi usa l'app. */
export const CLASS_LABEL: Record<string, string> = {
  jsonld_ats: "Annunci letti direttamente",
  endpoint_pubblico: "Annunci letti direttamente",
  layout: "Sito da imparare (con l'AI, una volta)",
  solo_email: "Solo avviso email",
  api_ufficiale: "Serve una chiave",
}

export const ACTIVATE_LABEL: Record<string, string> = {
  jsonld_ats: "Attiva",
  endpoint_pubblico: "Attiva",
  layout: "Impara",
  solo_email: "Usa gli avvisi email",
  api_ufficiale: "Chiedi la chiave",
}

/** Stati che chiedono un intervento: finiscono in «Da sistemare». */
export const NEEDS_FIX = new Set([
  "errore",
  "da_aggiornare",
  "da_configurare",
  "in_attesa_chiave",
])
