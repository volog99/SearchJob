// Campi della sezione «Chiavi API» delle Impostazioni (indice in ../settingsFields.ts).

import { c, type FieldDef } from "./builders"

export const SISTEMA_FIELDS: FieldDef[] = [
  c(
    "chiavi_api",
    "sistema",
    "Chiavi",
    "Chiavi API",
    "Collega, verifica e controlla saldo e uso di ogni chiave.",
    ["adzuna", "jooble", "tavily", "brave", "google", "reddit", "credito"],
  ),
]
