// Campi della sezione «Notifiche» delle Impostazioni (indice in ../settingsFields.ts).

import { c, type FieldDef, s } from "./builders"

export const NOTIFICHE_FIELDS: FieldDef[] = [
  c(
    "notify_events",
    "notifiche",
    "Per evento",
    "Notifiche per evento",
    "Scegli quali eventi ti avvisano: in app, con gli avvisi del sistema o del browser.",
    [
      "avvisi",
      "risposta",
      "sollecito",
      "colloquio",
      "scadenza",
      "sistema",
      "windows",
      "browser",
      "promemoria",
    ],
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
]
