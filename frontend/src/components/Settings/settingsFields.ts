// Indice statico delle Impostazioni (spec Selezione rapida §8): sezioni, gruppi e campi.
// Serve a disegnare le sezioni e alla ricerca. Un test del backend controlla che ogni campo di
// AppSettings abbia qui il suo posto (`backend/tests/settings/test_sections.py`).

export type SectionId =
  | "generale"
  | "sicurezza"
  | "ai"
  | "sistema"
  | "ricerca"
  | "candidature"
  | "connettori"
  | "notifiche"
  | "avanzate"

export type Section = {
  id: SectionId
  title: string
  description: string
  sub?: boolean // sottovoce rientrata (Chiavi API sotto Intelligenza artificiale)
  adminOnly?: boolean // per gli altri utenti: sola lettura
}

export const SECTIONS: Section[] = [
  {
    id: "generale",
    title: "Generale",
    description: "Aspetto, lingua, dati e backup.",
  },
  {
    id: "sicurezza",
    title: "Account e sicurezza",
    description: "Il tuo account, la password, la cassaforte e la privacy.",
  },
  {
    id: "ai",
    title: "Intelligenza artificiale",
    description: "Livello di qualità, ruoli e spesa dell'AI.",
    adminOnly: true,
  },
  {
    id: "sistema",
    title: "Sistema",
    description: "Stato della ricerca automatica, uso dell'AI e chiavi API.",
    sub: true,
  },
  {
    id: "ricerca",
    title: "Ricerca annunci",
    description: "Fonti, valutazione, frequenze e regole di lettura dei siti.",
    adminOnly: true,
  },
  {
    id: "candidature",
    title: "Candidature",
    description: "Posta, limiti, portali, spontanee, CV ed esperimenti.",
    adminOnly: true,
  },
  {
    id: "connettori",
    title: "Connettori e plugin",
    description: "Servizi collegati e plugin installati.",
  },
  {
    id: "notifiche",
    title: "Notifiche",
    description: "Quali eventi ti avvisano e il riepilogo settimanale.",
    adminOnly: true, // le impostazioni dell'app sono comuni a tutti gli utenti
  },
  {
    id: "avanzate",
    title: "Avanzate",
    description: "Modalità sviluppatore e utenti.",
    adminOnly: true,
  },
]

export type FieldKind = "number" | "switch" | "select" | "custom"

export type FieldDef = {
  key: string
  section: SectionId
  group: string
  label: string
  help: string
  kind: FieldKind
  advanced?: boolean // nel riquadro «Avanzate» chiuso
  recommended?: number | boolean | string | null
  min?: number
  max?: number
  step?: number
  options?: [string, string][]
  presets?: number[] // numeri usati spesso: tendina con questi valori più «Altro…»
  keywords?: string[]
}

const n = (
  key: string,
  section: SectionId,
  group: string,
  label: string,
  help: string,
  recommended: number | null,
  extra: Partial<FieldDef> = {},
): FieldDef => ({
  key,
  section,
  group,
  label,
  help,
  kind: "number",
  recommended,
  min: 0,
  ...extra,
})

const s = (
  key: string,
  section: SectionId,
  group: string,
  label: string,
  help: string,
  recommended: boolean,
  extra: Partial<FieldDef> = {},
): FieldDef => ({
  key,
  section,
  group,
  label,
  help,
  kind: "switch",
  recommended,
  ...extra,
})

const c = (
  key: string,
  section: SectionId,
  group: string,
  label: string,
  help: string,
  keywords: string[] = [],
): FieldDef => ({ key, section, group, label, help, kind: "custom", keywords })

export const FIELDS: FieldDef[] = [
  // Generale
  s(
    "show_technical",
    "generale",
    "Aspetto",
    "Mostra dettagli tecnici",
    "Token, scheda «Sviluppo» degli errori, stato del sistema e tipi tecnici delle fonti. Spento: si vedono solo le cose utili e i costi in euro.",
    false,
  ),
  c("lingua", "generale", "Aspetto", "Lingua", "SearchJob è in italiano.", [
    "italiano",
  ]),
  s(
    "auto_accept_proposals",
    "generale",
    "Dati e backup",
    "Dati dei documenti nel profilo da soli",
    "I dati nuovi letti dai documenti entrano nel profilo senza chiedere; si possono annullare. Quelli in conflitto, il nome e la data di nascita chiedono sempre conferma.",
    true,
  ),
  c(
    "backup",
    "generale",
    "Dati e backup",
    "Backup e ripristino",
    "Una copia cifrata di tutti i dati, da conservare al sicuro.",
    ["copia", "ripristina", "esporta"],
  ),
  // Account e sicurezza
  s(
    "allow_signup",
    "sicurezza",
    "Utenti",
    "Registrazione aperta",
    "Acceso: chiunque raggiunga SearchJob dalla tua rete può registrarsi da solo e usare le tue chiavi AI. Spento: i nuovi utenti li crei tu dalla pagina Utenti.",
    false,
    { keywords: ["registrati", "nuovo utente", "iscrizione", "signup"] },
  ),
  c(
    "account",
    "sicurezza",
    "Account",
    "Nome ed email",
    "I dati del tuo account.",
    ["email", "nome", "utente"],
  ),
  c(
    "password",
    "sicurezza",
    "Password",
    "Cambia password",
    "La password per entrare in SearchJob.",
  ),
  c(
    "cassaforte",
    "sicurezza",
    "Cassaforte",
    "Cassaforte",
    "Custodisce chiavi e password cifrate. Bloccala quando lasci il PC.",
    ["vault", "blocca", "master password"],
  ),
  c(
    "privacy",
    "sicurezza",
    "Privacy",
    "Anonimizzazione e documenti d'identità",
    "I dati personali sono sostituiti prima di ogni richiesta al cloud.",
    ["anonimizzazione", "documenti", "identità"],
  ),
  c(
    "elimina_account",
    "sicurezza",
    "Elimina account",
    "Elimina account",
    "Cancella il tuo account e i tuoi dati.",
  ),
  // Intelligenza artificiale
  c(
    "chiavi_ai",
    "ai",
    "Chiavi AI",
    "Chiavi dei provider AI",
    "Riepilogo delle chiavi collegate, con saldo e uso del mese.",
    ["provider", "anthropic", "openai", "gemini", "ollama", "openrouter"],
  ),
  c(
    "livello_ai",
    "ai",
    "Ruoli",
    "Livello di qualità",
    "Economico, bilanciato o massima qualità.",
    ["economico", "bilanciato", "qualità", "modello"],
  ),
  c(
    "ruoli_ai",
    "ai",
    "Ruoli",
    "Ruoli e modelli",
    "Quale modello usa ogni ruolo dell'AI.",
    ["valutatore", "redattore", "modello"],
  ),
  n(
    "system_search_monthly_cap_eur",
    "ai",
    "Spesa",
    "Tetto mensile di «Cerca con il sistema» (€)",
    "Vuoto = 1 €. Le ricerche negli elenchi del PC sono sempre gratis.",
    1,
    { max: 100, step: 0.5, keywords: ["tetto", "spesa", "budget"] },
  ),
  n(
    "auto_ai_monthly_cap_eur",
    "ai",
    "Spesa",
    "Tetto mensile dell'AI automatica (€)",
    "Quanto può spendere al mese l'AI che lavora da sola (es. la lettera aggiornata dopo un documento). Superato il tetto, chiede prima.",
    2,
    {
      max: 100,
      step: 0.5,
      keywords: ["tetto", "spesa", "lettera", "automatica"],
    },
  ),
  // Chiavi API
  c(
    "chiavi_api",
    "sistema",
    "Chiavi",
    "Chiavi API",
    "Collega, verifica e controlla saldo e uso di ogni chiave.",
    ["adzuna", "jooble", "tavily", "brave", "google", "reddit", "credito"],
  ),
  // Ricerca annunci
  c(
    "fonti",
    "ricerca",
    "Fonti",
    "Fonti del profilo",
    "Le fonti si attivano e si controllano nella pagina Annunci.",
  ),
  n(
    "score_threshold",
    "ricerca",
    "Valutazione",
    "Soglia di punteggio",
    "Da 0 a 100: sopra questa soglia l'annuncio è tra i migliori e ricevi una notifica.",
    70,
    { max: 100, presets: [60, 70, 80, 90] },
  ),
  n(
    "search_every_hours",
    "ricerca",
    "Frequenze",
    "Ricerca ogni (ore)",
    "Ogni quante ore SearchJob cerca nuovi annunci.",
    24,
    { min: 1, presets: [6, 12, 24, 48] },
  ),
  n(
    "discovery_every_days",
    "ricerca",
    "Frequenze",
    "Scoperta di nuove fonti ogni (giorni)",
    "Ogni quanti giorni cerca siti nuovi da leggere.",
    30,
    { min: 1, presets: [7, 14, 30, 60] },
  ),
  c(
    "moderate_rate",
    "ricerca",
    "Regole di lettura",
    "Ritmo moderato",
    "Una richiesta ogni pochi secondi per sito.",
  ),
  c(
    "confirm_ai_cost",
    "ricerca",
    "Regole di lettura",
    "Conferma del costo AI",
    "Chiede conferma prima delle letture che usano l'AI.",
  ),
  c(
    "respect_robots",
    "ricerca",
    "Regole di lettura",
    "Rispetto di robots.txt",
    "Rispetta le regole dei siti sulla lettura automatica.",
  ),
  c(
    "blocked_list",
    "ricerca",
    "Regole di lettura",
    "Lista dei portali vietati",
    "Non legge i portali che vietano la lettura automatica.",
  ),
  n(
    "places_monthly_cap",
    "ricerca",
    "Aziende",
    "Richieste a Google Places al mese",
    "Resta sotto la soglia gratuita di 5.000 richieste.",
    4500,
    { max: 5000, keywords: ["google", "aziende vicine"] },
  ),
  s(
    "reviews_reddit",
    "ricerca",
    "Aziende",
    "Recensioni da Reddit",
    "Legge le opinioni sulle aziende con l'API ufficiale di Reddit (serve la chiave).",
    false,
    { keywords: ["reputazione", "opinioni"] },
  ),
  n(
    "stale_days",
    "ricerca",
    "Annunci affidabili",
    "Annuncio vecchio dopo (giorni)",
    "Oltre questa età l'annuncio perde punti.",
    45,
    { min: 1, advanced: true },
  ),
  n(
    "stale_malus",
    "ricerca",
    "Annunci affidabili",
    "Punti tolti a un annuncio vecchio",
    "Da 0 a 50.",
    10,
    { max: 50, advanced: true },
  ),
  n(
    "repost_count",
    "ricerca",
    "Annunci affidabili",
    "Ripubblicazioni per l'etichetta «ripubblicato»",
    "Quante volte in 90 giorni.",
    3,
    { min: 2, max: 20, advanced: true },
  ),
  n(
    "repost_malus",
    "ricerca",
    "Annunci affidabili",
    "Punti tolti a un annuncio ripubblicato",
    "Da 0 a 50.",
    5,
    { max: 50, advanced: true },
  ),
  n(
    "requirement_cap",
    "ricerca",
    "Annunci affidabili",
    "Punteggio massimo con un requisito mancante",
    "Se manca un requisito obbligatorio il punteggio non supera questo valore.",
    50,
    { max: 100, advanced: true },
  ),
  n(
    "minimi_malus",
    "ricerca",
    "Annunci affidabili",
    "Punti tolti sotto i minimi contrattuali",
    "Quando la paga è sotto i minimi del contratto nazionale.",
    15,
    { max: 50, advanced: true },
  ),
  c(
    "routing_url",
    "ricerca",
    "Tragitto",
    "Server dei percorsi (OSRM)",
    "Vuoto = server pubblico gratuito di OpenStreetMap (FOSSGIS). Indica un tuo server OSRM solo se ne hai uno.",
    ["osrm", "tragitto", "percorso", "minuti", "viaggio"],
  ),
  n(
    "protected_bonus",
    "ricerca",
    "Annunci affidabili",
    "Punti in più per gli annunci L. 68/99 compatibili",
    "Solo se sei iscritto alle categorie protette.",
    10,
    { max: 30, advanced: true },
  ),
  n(
    "ghost_no_deadline_malus",
    "ricerca",
    "Annunci affidabili",
    "Annuncio senza scadenza (punti in meno)",
    "Molti annunci veri indicano una scadenza; da solo non basta. 0 = segnale spento.",
    2,
    { max: 50, advanced: true },
  ),
  n(
    "ghost_unstructured_malus",
    "ricerca",
    "Annunci affidabili",
    "Pagina senza dati strutturati (punti in meno)",
    "Pagine lette senza i dati dell'annuncio in forma leggibile dalle macchine. 0 = spento.",
    3,
    { max: 50, advanced: true },
  ),
  n(
    "ghost_gone_malus",
    "ricerca",
    "Annunci affidabili",
    "Non più sul sito dell'azienda (punti in meno)",
    "Il link dell'annuncio non risponde più. 0 = spento.",
    15,
    { max: 50, advanced: true },
  ),
  n(
    "ghost_multicity_malus",
    "ricerca",
    "Annunci affidabili",
    "Stesso testo in più città (punti in meno)",
    "Lo stesso annuncio uguale in 3 o più città. 0 = spento.",
    5,
    { max: 50, advanced: true },
  ),
  s(
    "affinity_prefilter",
    "ricerca",
    "Affinità in locale",
    "Prefiltro prima della valutazione AI",
    "Gli annunci poco affini al profilo non vengono valutati dall'AI (niente token) e restano tra gli scartati con il motivo. Serve il modello locale.",
    false,
    { keywords: ["affinità", "prefiltro", "token", "modello"] },
  ),
  n(
    "affinity_threshold",
    "ricerca",
    "Affinità in locale",
    "Soglia di affinità (%)",
    "Sotto questa affinità l'annuncio non va all'AI. Da misurare sui tuoi annunci prima di alzarla.",
    25,
    { max: 100, presets: [15, 25, 35, 45] },
  ),
  // Candidature
  c(
    "email_candidature",
    "candidature",
    "Posta",
    "Posta per le candidature",
    "L'indirizzo da cui partono le candidature e da cui leggere le risposte.",
    ["smtp", "imap", "gmail", "posta"],
  ),
  n(
    "daily_apply_cap",
    "candidature",
    "Limiti e portali",
    "Massimo candidature al giorno",
    "Vuoto = nessun limite.",
    null,
    { min: 1 },
  ),
  n(
    "min_apply_score",
    "candidature",
    "Limiti e portali",
    "Punteggio minimo per candidarsi",
    "Vuoto = nessun minimo.",
    null,
    { max: 100 },
  ),
  c(
    "portals",
    "candidature",
    "Limiti e portali",
    "Portali di lavoro",
    "Spenti di default: i loro termini vietano l'automazione.",
    ["linkedin", "indeed", "infojobs"],
  ),
  n(
    "followup_days",
    "candidature",
    "Sollecito",
    "Giorni prima del sollecito",
    "Dopo quanti giorni senza risposta prepara un sollecito.",
    10,
    { min: 1, presets: [5, 7, 10, 14] },
  ),
  {
    key: "spont_mode",
    section: "candidature",
    group: "Candidature spontanee",
    label: "Invio delle spontanee",
    help: "Approvi tu a gruppi, oppure partono da sole a intervalli casuali.",
    kind: "select",
    recommended: "B",
    options: [
      ["B", "Approvo io a gruppi"],
      ["C", "Automatico, con intervalli casuali"],
    ],
  },
  s(
    "spont_auto_find",
    "candidature",
    "Candidature spontanee",
    "Trova aziende in automatico",
    "Cerca nuove aziende vicine ogni 30 giorni.",
    false,
  ),
  n(
    "spont_daily_cap",
    "candidature",
    "Candidature spontanee",
    "Spontanee al giorno (massimo)",
    "Da 1 a 50.",
    15,
    { min: 1, max: 50, advanced: true },
  ),
  n(
    "spont_followup_days",
    "candidature",
    "Candidature spontanee",
    "Giorni prima del sollecito",
    "Per le spontanee c'è un solo sollecito.",
    14,
    { min: 3, max: 60, advanced: true },
  ),
  n(
    "spont_recontact_months",
    "candidature",
    "Candidature spontanee",
    "Mesi prima di ricontattare un'azienda",
    "Da 1 a 24.",
    6,
    { min: 1, max: 24, advanced: true },
  ),
  n(
    "spont_radius_km",
    "candidature",
    "Candidature spontanee",
    "Raggio di ricerca (km)",
    "Vuoto = il raggio delle preferenze.",
    null,
    { min: 1, max: 200, advanced: true },
  ),
  {
    key: "privacy_clause",
    section: "candidature",
    group: "CV e lettere",
    label: "Clausola privacy nel CV",
    help: "Il consenso al trattamento dei dati in fondo al CV.",
    kind: "select",
    recommended: "automatica",
    options: [
      ["automatica", "Automatica (solo se l'annuncio la chiede)"],
      ["sempre", "Sempre"],
      ["mai", "Mai"],
    ],
  },
  n(
    "keyword_cap",
    "candidature",
    "CV e lettere",
    "Parole chiave dell'annuncio aggiunte al CV",
    "Il massimo che il Redattore può aggiungere, solo se vere.",
    5,
    { max: 15, advanced: true },
  ),
  n(
    "style_max_rewritten",
    "candidature",
    "CV e lettere",
    "Avviso di stile oltre questa % di frasi riscritte",
    "Da 10 a 100.",
    70,
    { min: 10, max: 100, advanced: true },
  ),
  n(
    "style_max_length_delta",
    "candidature",
    "CV e lettere",
    "Avviso di stile oltre questa % di frasi più lunghe o corte",
    "Da 10 a 200.",
    50,
    { min: 10, max: 200, advanced: true },
  ),
  s(
    "experiments_enabled",
    "candidature",
    "Esperimenti A/B",
    "Esperimenti A/B",
    "Prova due versioni di CV o lettera e tiene quella che funziona meglio.",
    true,
  ),
  n(
    "exp_min_n",
    "candidature",
    "Esperimenti A/B",
    "Candidature minime per versione",
    "Da 5 a 100.",
    15,
    { min: 5, max: 100, advanced: true },
  ),
  n(
    "exp_threshold",
    "candidature",
    "Esperimenti A/B",
    "Probabilità per dichiarare un vincitore (%)",
    "Da 60 a 99.",
    90,
    { min: 60, max: 99, advanced: true },
  ),
  n(
    "exp_cap",
    "candidature",
    "Esperimenti A/B",
    "Tetto per versione",
    "Oltre questo numero: «nessuna differenza».",
    40,
    { min: 10, max: 200, advanced: true },
  ),
  // Connettori
  c(
    "connettori",
    "connettori",
    "Connettori",
    "Connettori e plugin",
    "Servizi collegati e plugin installati.",
    ["plugin", "mcp", "calendario", "drive"],
  ),
  // Notifiche
  c(
    "notify_events",
    "notifiche",
    "Per evento",
    "Notifiche per evento",
    "Scegli quali eventi ti avvisano.",
    ["avvisi", "risposta", "sollecito", "colloquio"],
  ),
  s(
    "notify_above_threshold",
    "notifiche",
    "Per evento",
    "Annunci sopra soglia",
    "Una notifica per ogni annuncio sopra la soglia di punteggio.",
    true,
  ),
  s(
    "weekly_summary_email",
    "notifiche",
    "Riepilogo settimanale",
    "Riepilogo anche via email",
    "Oltre che nell'app, ricevi il riepilogo per email.",
    false,
  ),
  s(
    "ai_weekly_comment",
    "notifiche",
    "Riepilogo settimanale",
    "Osservazioni dell'Assistente",
    "Qualche consiglio dell'Assistente in fondo al riepilogo.",
    true,
  ),
  // Avanzate
  c(
    "dev_mode",
    "avanzate",
    "Assistente",
    "Modalità sviluppatore",
    "Chiedi modifiche all'app dal pannello dell'assistente.",
    ["sviluppatore", "agente"],
  ),
  c(
    "utenti",
    "avanzate",
    "Utenti",
    "Utenti",
    "Aggiungi o gestisci gli utenti di SearchJob.",
    ["admin", "amministratore"],
  ),
]

export const sectionOf = (id: string) => SECTIONS.find((x) => x.id === id)

export const fieldsOf = (section: SectionId, group: string) =>
  FIELDS.filter((f) => f.section === section && f.group === group)

/** Ricerca nelle impostazioni: nome, spiegazione e parole chiave, senza accenti né maiuscole. */
const fold = (text: string) =>
  text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()

export function searchFields(query: string): FieldDef[] {
  const words = fold(query).split(/\s+/).filter(Boolean)
  if (!words.length) return []
  return FIELDS.filter((f) => {
    const text = fold(
      [f.label, f.help, f.group, ...(f.keywords ?? [])].join(" "),
    )
    return words.every((w) => text.includes(w))
  }).slice(0, 12)
}

export const fieldAnchor = (key: string) => `campo-${key}`
