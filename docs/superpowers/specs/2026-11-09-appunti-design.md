# Appunti — Specifica di design

Nuova funzione da integrare dopo lo sviluppo iniziale. Si collega a Annunci, Candidature
(`2026-11-08-searchjob-design.md`) e Contatti (`2026-11-09-contatti-design.md`).

## 1. Obiettivo

Un bloc note semplice, sempre a portata di clic, che si salva da solo. Pezzi di testo si possono
collegare a un annuncio, una candidatura o un contatto. Una cronologia giornaliera protegge dalle
cancellazioni per errore.

## 2. Interfaccia

- **Icona "Appunti"** nell'intestazione di ogni pagina, accanto alle Impostazioni
  (`aria-label="Appunti"`). Apre un **pannello laterale** che resta aperto cambiando pagina;
  si chiude con lo stesso pulsante o con ✕.
- **Un foglio per profilo.** Editor con testo semplice, **grassetto** e **liste di controllo**
  (☐/☑ con un clic). Nient'altro.
- **Stato** in alto: "Salvato" / "Salvataggio…" / "Non salvato: nuovo tentativo".
- **"Collega a…"**: si seleziona un pezzo di testo e si sceglie, con una ricerca, un annuncio,
  una candidatura o un contatto. Il pezzo resta evidenziato nel foglio; nella scheda collegata
  compare il riquadro **"Dagli appunti"** con il testo e il link al bloc note.
- **"Cronologia"**: versioni giornaliere degli ultimi 30 giorni con anteprima e "Ripristina".

## 3. Dati (modulo `backend/searchjob/notes/`, SQLModel + migrazione Alembic)

- `Note`: `profile_id` (unico), `content` (Markdown ridotto: grassetto `**…**` e liste
  `- [ ]` / `- [x]`), `version` (intero, cresce a ogni salvataggio), `updated_at`.
- `NoteLink`: `note_id`, `target_kind` (job / application / contact), `target_id`,
  `snippet` (copia del testo collegato), `anchor` (posizione nel foglio), `created_at`.
- `NoteVersion`: `note_id`, `day`, `content`; una per giorno, cancellate oltre i 30 giorni.

## 4. Salvataggio automatico

- Il frontend invia `PUT /notes/{profile_id}` con `content` e `version` dopo **1 secondo di pausa**
  nella scrittura e alla chiusura del pannello.
- **Backend non raggiungibile:** la bozza resta nel browser (archivio locale) e si invia al ritorno
  della connessione; stato "Non salvato: nuovo tentativo".
- **Conflitto** (due schede aperte): se `version` è più vecchia di quella salvata, il backend
  rifiuta; il frontend ricarica il foglio aggiornato e mostra il testo rifiutato in un riquadro
  "Testo non salvato" da copiare. Nessuna perdita silenziosa.
- **Versione giornaliera:** al primo salvataggio di ogni giorno si conserva in `NoteVersion` il
  contenuto del giorno precedente.
- **Ripristino:** prima di sostituire il contenuto si salva la versione attuale.

## 5. Collegamenti

- Il `snippet` è una copia: se il testo nel foglio cambia, il riquadro "Dagli appunti" mostra la
  copia con l'etichetta "modificato negli appunti"; se il pezzo viene cancellato, "rimosso dagli
  appunti" con possibilità di eliminare il collegamento.
- Cancellare l'annuncio, la candidatura o il contatto rimuove i collegamenti, non il testo.
- I contatti scaduti (spec Contatti, § 3) perdono il collegamento con la loro cancellazione.

## 6. Privacy

- Gli appunti restano in locale e **non vanno mai all'AI**. Un uso futuro da parte dell'Assistente
  richiede conferma esplicita e passa da `privacy.pseudonymize()`.
- Inclusi nel backup cifrato come il resto dei dati.

## 7. Componenti

- Backend: `notes/models.py`, `notes/service.py` (salvataggio con controllo di versione,
  versioni giornaliere, ripristino, pulizia), `notes/api.py`.
- Frontend: `components/Notes/NotesButton`, `NotesPanel`, `LinkDialog`, `History`;
  `components/Notes/FromNotes` per il riquadro nelle schede collegate.
- Ogni modulo collegato mostra "Dagli appunti" leggendo da `notes` tramite l'interfaccia pubblica.

## 8. Errori e casi limite

| Caso | Comportamento |
|---|---|
| Foglio vuoto | nessun errore; nessuna versione salvata per un giorno vuoto |
| Backend non raggiungibile | bozza nel browser, nuovo tentativo |
| Conflitto tra schede | rifiuto, ricarica, testo rifiutato da copiare |
| Pezzo collegato cancellato | "rimosso dagli appunti" nella scheda |
| Destinazione cancellata | collegamento rimosso, testo intatto |

## 9. Test

- Salvataggio dopo la pausa e alla chiusura; bozza nel browser e invio al ritorno della connessione.
- Conflitto di versione: rifiuto e testo recuperabile.
- Liste di controllo: spunta e salvataggio.
- Collegamenti: creazione, riquadro nella scheda, "modificato" e "rimosso", destinazione cancellata.
- Versioni: una al giorno, pulizia oltre 30 giorni, ripristino che salva prima la versione attuale.
- Foglio vuoto.
- E2E: icona, pannello aperto cambiando pagina, "Collega a…" con un contatto.
