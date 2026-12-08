// Gruppo «Calendario» della sezione «Candidature» (indice in ../settingsFields.ts). File a parte: il feed è del
// profilo, non delle impostazioni globali (`AppSettings`), e la sua scheda si disegna in `CalendarFeedCard`.

import { c, type FieldDef } from "./builders"

export const CALENDARIO_FIELDS: FieldDef[] = [
  c(
    "calendario_feed",
    "candidature",
    "Calendario",
    "Calendario in abbonamento",
    "Colloqui, scadenze e solleciti in Outlook classico o Thunderbird, aggiornati da soli; per il nuovo Outlook e Google, «Scarica tutto in .ics».",
    ["calendario", "ics", "outlook", "thunderbird", "abbonamento", "feed"],
  ),
]
