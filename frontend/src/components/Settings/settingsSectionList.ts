// Sezioni delle Impostazioni, in un modulo piccolo: la rotta le usa in `beforeLoad`, che resta nel bundle
// d'ingresso; l'indice dei campi (settingsFields) si scarica solo aprendo le Impostazioni.

export type SectionId =
  | "generale"
  | "ricerca"
  | "valutazione"
  | "candidature"
  | "notifiche"
  | "ai"
  | "sicurezza"
  | "sistema"
  | "registro"
  | "avanzate"

export type Section = {
  id: SectionId
  title: string
  description: string
  adminOnly?: boolean // per gli altri utenti: sola lettura
}

export const SAVES_ALONE =
  "Si salvano da sole: ogni cambio va nel registro e si annulla."

export const SECTIONS: Section[] = [
  {
    id: "generale",
    title: "Generale",
    description: "Profilo attivo, avvio, lingua e leggibilità.",
  },
  {
    id: "ricerca",
    title: "Fonti di ricerca",
    description:
      "Dove cerca SearchJob, ogni quanto e con quali regole di lettura.",
    adminOnly: true,
  },
  {
    id: "valutazione",
    title: "Valutazione degli annunci",
    description:
      "Come nasce il punteggio da 0 a 100 di ogni annuncio, e cosa lo abbassa.",
    adminOnly: true,
  },
  {
    id: "candidature",
    title: "Candidature",
    description: "Posta, limiti, portali, spontanee, CV ed esperimenti.",
    adminOnly: true,
  },
  {
    id: "notifiche",
    title: "Notifiche",
    description: "Quali eventi ti avvisano e il riepilogo settimanale.",
    adminOnly: true, // le impostazioni dell'app sono comuni a tutti gli utenti
  },
  {
    id: "ai",
    title: "Intelligenza artificiale",
    description: "Livello di qualità, ruoli, chiavi e spesa dell'AI.",
    adminOnly: true,
  },
  {
    id: "sicurezza",
    title: "Sicurezza e privacy",
    description:
      "Il tuo account, la cassaforte, cosa esce dal PC e la zona pericolosa.",
  },
  {
    id: "sistema",
    title: "Manutenzione e aggiornamenti",
    description:
      "Stato della ricerca automatica, aggiornamenti e pulizia del database.",
  },
  {
    id: "registro",
    title: "Registro delle modifiche",
    description:
      "Ogni impostazione cambiata, con chi e quando: si annulla una voce alla volta.",
  },
  {
    id: "avanzate",
    title: "Avanzate",
    description: "Assistente, connettori, esperimenti e utenti.",
    adminOnly: true,
  },
]

export const sectionOf = (id: string) => SECTIONS.find((x) => x.id === id)
