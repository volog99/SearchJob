# Contatti — Specifica di design

Nuova funzione da integrare dopo lo sviluppo iniziale. Unisce i contatti di
`2026-11-09-fonti-intelligenti-design.md` (contatti degli annunci) e
`2026-11-09-candidature-spontanee-design.md` (contatti delle aziende) in una rubrica unica,
modificabile dall'utente. Si collega a `2026-11-09-dashboard-design.md` (Da fare oggi).

## 1. Obiettivo

Una rubrica dove SearchJob e l'utente salvano email, telefoni e referenti degli annunci e delle
aziende, con lo storico dei contatti, i promemoria e il blocco "Non contattare".

## 2. Cosa entra nella rubrica

1. **Contatti degli annunci rilevati** (anche senza candidatura), estratti da `jobs/contacts.py`.
2. **Contatti delle aziende** della ricerca per le candidature spontanee.
3. **Mittenti delle risposte**: un'email ricevuta via IMAP da un'azienda collegata a una candidatura
   crea o aggiorna il contatto, con l'evento "email ricevuta".
4. **Inseriti a mano** dall'utente.

## 3. Conservazione

- Contatti di annunci **senza candidatura né risposta**: scadenza alla prima tra archiviazione
  dell'annuncio e 90 giorni dalla rilevazione.
- Alla candidatura, alla risposta o all'inserimento manuale la scadenza si toglie: il contatto resta
  finché l'utente non lo cancella.
- Un compito giornaliero cancella i contatti scaduti (con link ed eventi).

## 4. Dati (modulo `backend/searchjob/contacts/`, SQLModel + migrazione Alembic)

- `Contact`: `name`, `role`, `company_name`, `company_id` (facoltativo), `email`, `phone`
  (normalizzato E.164), `linkedin_url` (solo inserito dall'utente), `notes`, `status`
  (normal / do_not_contact), `expires_at` (null = permanente), `created_at`, `updated_at`.
  Nessun campo obbligatorio oltre ad almeno uno tra `email` e `phone`.
- `ContactLink`: `contact_id`, `job_id` / `application_id` / `company_id`, `origin`
  (annuncio / sito_aziendale / risposta_email / manuale), `source_url`, `found_at`.
- `ContactEvent`: `contact_id`, `kind` (email_inviata / email_ricevuta / chiamata / colloquio /
  nota), `at`, `summary`, riferimento al messaggio o alla candidatura.
- `ContactReminder`: `contact_id`, `due_at`, `text`, `done`.

`JobContact` e `CompanyContact` degli spec precedenti diventano viste o alimentano `Contact`
tramite l'interfaccia pubblica di `contacts` (un solo posto dove vivono i contatti).

## 5. Deduplica

- Stessa email (minuscole) o stesso telefono normalizzato → stesso contatto; i campi si uniscono e
  ogni valore conserva origine e data.
- Stesso nome e azienda con email/telefono diversi → **proposta di unione** all'utente, mai
  automatica.

## 6. Blocco "Non contattare"

- Impostabile su contatto; si estende alla sua azienda (`CompanyBlock` delle candidature spontanee).
- Disattiva "Scrivi email" e le candidature spontanee verso quel contatto e quell'azienda.
- Una risposta riconosciuta via IMAP come "non contattare" lo attiva in automatico.

## 7. Interfaccia — pagina "Contatti"

- Voce nel menu tra Candidature e Risultati.
- Ricerca libera e filtri: **Candidato**, **Mi ha risposto**, **Solo annuncio**,
  **Non contattare**, **Con promemoria**.
- Tabella: nome, ruolo, azienda, email, telefono, ultimo contatto, scadenza (se presente).
- **Scheda contatto** (pannello laterale): dati modificabili, candidature e annunci collegati,
  storico, promemoria, note, origine di ogni dato.
- **Azioni rapide:**
  - **Scrivi email**: editor con bozza facoltativa del Copywriter (testo pseudonimizzato, verifica
    di fedeltà), invio con l'account del profilo, evento "email inviata";
  - **Chiama**: link `tel:` o copia del numero; dopo, "Segna chiamata" con esito → evento;
  - **Copia** email o telefono.
- **Promemoria**: "Richiama il…", "Scrivi tra 2 settimane"; compaiono in "Da fare oggi" della
  Dashboard e nella scheda.
- **Aggiungi contatto** a mano.

## 8. Privacy

- Tutto in locale; dati di terzi usati solo per la ricerca di lavoro.
- Bozze verso il provider cloud passano da `privacy.pseudonymize()`.
- Il link LinkedIn non viene mai letto in automatico.

## 9. Errori e casi limite

| Caso | Comportamento |
|---|---|
| Email non valida o rimbalzata | segnata nella scheda, "Scrivi email" con avviso |
| Contatto bloccato | "Scrivi email" disattivato con il motivo |
| Unione dubbia | proposta, mai forzata |
| Contatto senza nome o azienda | mostrato con email o telefono come titolo |
| Annuncio archiviato con contatto senza candidatura | contatto cancellato dalla pulizia |

## 10. Test

Dati finti, provider finti, nessun token.
- Creazione da annuncio, da azienda, da candidatura, da risposta IMAP, a mano.
- Deduplica per email e telefono; proposta di unione per nome + azienda.
- Scadenza: 90 giorni, archiviazione, rimozione della scadenza alla candidatura; pulizia
  giornaliera.
- Blocco: estensione all'azienda, esclusione dalle spontanee, attivazione da risposta IMAP.
- Promemoria in "Da fare oggi".
- Contatto con il solo telefono.
- E2E: pagina, filtri, scheda, "Scrivi email" con bozza, "Segna chiamata".
