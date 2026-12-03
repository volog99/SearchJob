// Campi della sezione «Sistema» delle Impostazioni: manutenzione e chiavi API (indice in ../settingsFields.ts).

import { c, type FieldDef, n } from "./builders"

export const SISTEMA_FIELDS: FieldDef[] = [
  n(
    "cleanup_months",
    "sistema",
    "Manutenzione",
    "Proponi di pulire i dati più vecchi di (mesi)",
    "Annunci scartati o scaduti da più di tanti mesi, senza candidatura: ogni mese ricevi una proposta, si cancellano solo se confermi. 0 = nessuna proposta.",
    6,
    {
      max: 120,
      presets: [3, 6, 12],
      keywords: ["pulizia", "spazio", "database", "vacuum"],
    },
  ),
  c(
    "chiavi_api",
    "sistema",
    "Chiavi",
    "Chiavi API",
    "Collega, verifica e controlla saldo e uso di ogni chiave.",
    ["adzuna", "jooble", "tavily", "brave", "google", "reddit", "credito"],
  ),
]
