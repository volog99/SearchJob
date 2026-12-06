// Campi della sezione «Avanzate» delle Impostazioni (indice in ../settingsFields.ts).

import { c, type FieldDef } from "./builders"

export const AVANZATE_FIELDS: FieldDef[] = [
  c(
    "dev_mode",
    "avanzate",
    "Assistente",
    "Modalità sviluppatore",
    "Chiedi modifiche all'app dal pannello dell'assistente.",
    ["sviluppatore", "agente"],
  ),
  c(
    "connettori",
    "avanzate",
    "Connettori",
    "Connettori e plugin",
    "Servizi collegati e plugin installati.",
    ["plugin", "mcp", "calendario", "drive"],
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
