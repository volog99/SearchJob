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
    "profilo_attivo",
    "generale",
    "Profilo e chiusura",
    "Profilo attivo",
    "Il profilo con cui cerchi e ti candidi; si cambia anche dalla barra laterale.",
    ["profilo", "cambia profilo"],
  ),
  c(
    "chiedi_prima_di_chiudere",
    "generale",
    "Profilo e chiusura",
    "Chiedi prima di chiudere",
    "Il browser chiede conferma prima di chiudere SearchJob. Vale solo per questo browser.",
    ["chiudere", "uscire", "conferma"],
  ),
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
