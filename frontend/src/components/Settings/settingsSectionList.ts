// Sezioni delle Impostazioni, in un modulo piccolo: la rotta le usa in `beforeLoad`, che resta nel bundle
// d'ingresso; l'indice dei campi (settingsFields) si scarica solo aprendo le Impostazioni.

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
    description:
      "Stato della ricerca automatica, uso dell'AI, manutenzione del database e chiavi API.",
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

export const sectionOf = (id: string) => SECTIONS.find((x) => x.id === id)
