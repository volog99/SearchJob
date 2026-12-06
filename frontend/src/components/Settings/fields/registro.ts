// Campi della sezione «Registro delle modifiche» delle Impostazioni (indice in ../settingsFields.ts).

import { c, type FieldDef } from "./builders"

export const REGISTRO_FIELDS: FieldDef[] = [
  c(
    "registro",
    "registro",
    "Registro",
    "Registro delle modifiche",
    "Ogni impostazione cambiata, con chi e quando; si annulla una voce alla volta.",
    ["annulla", "cronologia", "storico", "modifiche"],
  ),
  c(
    "esporta_impostazioni",
    "registro",
    "Esporta e importa",
    "Esporta e importa le impostazioni",
    "Un file con le impostazioni, senza chiavi né dati personali; l'importazione mostra prima cosa cambia.",
    ["esporta", "importa", "copia"],
  ),
]
