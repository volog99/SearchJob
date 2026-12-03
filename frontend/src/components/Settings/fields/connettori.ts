// Campi della sezione «Connettori» delle Impostazioni (indice in ../settingsFields.ts).

import { c, type FieldDef } from "./builders"

export const CONNETTORI_FIELDS: FieldDef[] = [
  c(
    "connettori",
    "connettori",
    "Connettori",
    "Connettori e plugin",
    "Servizi collegati e plugin installati.",
    ["plugin", "mcp", "calendario", "drive"],
  ),
]
