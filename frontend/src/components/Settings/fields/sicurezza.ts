// Campi della sezione «Account e sicurezza» delle Impostazioni (indice in ../settingsFields.ts).

import { c, type FieldDef, s } from "./builders"

export const SICUREZZA_FIELDS: FieldDef[] = [
  s(
    "multi_user",
    "sicurezza",
    "Utenti",
    "Più utenti e accesso con password",
    "Spento: SearchJob si apre direttamente sul Pannello, senza password né pagina di accesso (uso da una persona sola). Acceso: torna l'accesso con email e password, con la pagina Utenti e il cambio password.",
    false,
    { keywords: ["login", "accesso", "password", "utenti", "utente unico"] },
  ),
  s(
    "allow_signup",
    "sicurezza",
    "Utenti",
    "Registrazione aperta",
    "Acceso: chiunque raggiunga SearchJob dalla tua rete può registrarsi da solo e usare le tue chiavi AI. Spento: i nuovi utenti li crei tu dalla pagina Utenti.",
    false,
    { keywords: ["registrati", "nuovo utente", "iscrizione", "signup"] },
  ),
  c(
    "account",
    "sicurezza",
    "Account",
    "Nome ed email",
    "I dati del tuo account.",
    ["email", "nome", "utente"],
  ),
  c(
    "password",
    "sicurezza",
    "Password",
    "Cambia password",
    "La password per entrare in SearchJob.",
  ),
  c(
    "cassaforte",
    "sicurezza",
    "Cassaforte",
    "Cassaforte",
    "Custodisce chiavi e password cifrate. Bloccala quando lasci il PC.",
    ["vault", "blocca", "master password"],
  ),
  c(
    "privacy",
    "sicurezza",
    "Privacy",
    "Anonimizzazione e documenti d'identità",
    "I dati personali sono sostituiti prima di ogni richiesta al cloud.",
    ["anonimizzazione", "documenti", "identità"],
  ),
  c(
    "documenti_identita",
    "sicurezza",
    "Documenti d'identità",
    "Documenti d'identità",
    "Vanno a un'AI nel cloud solo con la tua conferma, ogni volta.",
    ["identità", "carta", "passaporto", "conferma"],
  ),
  c(
    "registro_cloud",
    "sicurezza",
    "Cosa esce dal PC",
    "Registro degli invii al cloud",
    "A chi, per cosa, con o senza immagine e quanti dati sostituiti: il testo non si salva.",
    ["cloud", "invii", "privacy", "segnaposto"],
  ),
  c(
    "elimina_account",
    "sicurezza",
    "Elimina account",
    "Elimina account",
    "Cancella il tuo account e i tuoi dati.",
  ),
]
