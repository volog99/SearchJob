// Campi della sezione «Generale» delle Impostazioni (indice in ../settingsFields.ts).

import { c, type FieldDef, s } from "./builders"

export const GENERALE_FIELDS: FieldDef[] = [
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
  c(
    "dimensione_testo",
    "generale",
    "Leggibilità e tastiera",
    "Dimensione del testo",
    "Normale, Grande o Molto grande: vale per il tuo account.",
    ["testo", "grande", "leggibilità", "zoom"],
  ),
  c(
    "scorciatoie",
    "generale",
    "Leggibilità e tastiera",
    "Scorciatoie da un solo tasto",
    "Spegnile se ti capita di premere i tasti per sbaglio; Ctrl K ed Esc restano.",
    ["tastiera", "tasti"],
  ),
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
]
