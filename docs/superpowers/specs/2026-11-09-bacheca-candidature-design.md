# Bacheca delle candidature — Specifica di design

Nuova funzione approvata il 2026-11-09. Modifica la pagina Candidature (`routes/_layout/candidature.tsx`) e usa
l'API esistente di cambio stato (`PUT /applications/{id}/status`, che imposta `status_manual`).

## 1. Obiettivo

Vedere tutte le candidature a colpo d'occhio, divise per fase, e spostarle con un trascinamento.

## 2. Interfaccia

- **Interruttore «Elenco | Bacheca»** in cima alla pagina Candidature. La scelta resta ricordata nel browser
  (`localStorage` in try/catch: senza archivio si apre l'Elenco).
- **Colonne,** ciascuna con il conteggio:
  - **Da preparare:** preparazione, serve intervento, da confermare;
  - **Inviata:** inviata;
  - **Risposta:** risposta;
  - **Colloquio:** colloquio;
  - **Offerta:** offerta;
  - **Chiusa:** rifiutata, ritirata. È compressa per impostazione.
- **Scheda:**
  - titolo, azienda, data di invio, etichetta «Spontanea»;
  - icone per sollecito pronto, colloquio fissato, serve intervento;
  - un clic apre il dettaglio esistente (`ApplicationDetail`).
- **Trascinamento** di una scheda in un'altra colonna:
  - cambia lo stato con l'API esistente, che imposta `status_manual`, così le risposte lette dalla posta non lo
    ribaltano;
  - verso **Offerta** o **Chiusa** chiede conferma;
  - verso **Da preparare** non è permesso per una candidatura già inviata.
- **Accessibilità:** ogni scheda ha il menu «Sposta in…» utilizzabile da tastiera, e gli annunci per lettore di
  schermo sono in italiano.
- **Filtri della pagina:** gli stessi dell'Elenco valgono anche per la Bacheca.
- **Mockup:** disposizione nuova di una pagina esistente, da aggiungere all'«Anteprima UI» prima del codice.

## 3. Componenti

- `components/Applications/Board.tsx`, `BoardColumn.tsx`, `BoardCard.tsx`.
- **Libreria di trascinamento leggera e accessibile:** dnd-kit (MIT), da controllare prima nella mappa del riuso
  (`docs/riuso/`).
- **Backend:** nessuna modifica. Al massimo un campo in più nella risposta dell'elenco, se serve per le icone.

## 4. Casi limite

| Caso | Comportamento |
|---|---|
| Nessuna candidatura | Colonne vuote con «Nessuna candidatura» |
| Errore nel cambio di stato | La scheda torna al suo posto con un messaggio di errore |
| Molte candidature | Le colonne scorrono; «Chiusa» resta compressa |
| Doppio trascinamento rapido | Un cambio alla volta per scheda (blocco con `useRef`, regola 51) |
| Interruttore senza archivio locale | Si apre l'Elenco |

## 5. Test

- **E2E:**
  - l'interruttore apre la Bacheca e la scelta resta dopo il ricaricamento;
  - trascinamento da Inviata a Colloquio → stato salvato (`status_manual` vero);
  - conferma richiesta per Chiusa;
  - menu «Sposta in…» da tastiera;
  - errore → la scheda torna al suo posto.
- **Unità:** mappatura tra stati e colonne; spostamento vietato da Inviata a Da preparare.
