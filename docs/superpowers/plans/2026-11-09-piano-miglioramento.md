# Piano di miglioramento dopo il primo uso reale (9/11/2026)

Stato: **approvato dall'utente il 9/11** (piano, spec, mockup e i 9 punti aperti con i valori proposti).

## Da dove nasce
Tre analisi in sola lettura del 9/11:
- **sessione reale** dell'utente: registro `data/logs/avvio.log` e una copia del DB;
- **impostazioni e selezione**: come si scelgono provider, fonti, connettori e plugin;
- **spec contro codice**: funzioni mancanti, testi in inglese, gestione degli errori.

### Cosa è successo nella sessione (19:05–19:37)
- Profilo creato vuoto, connessione Anthropic, email candidature (Gmail).
- La ricerca ha raccolto 263 annunci e ne ha valutati 100. **Nessuno ha superato la soglia 70**
  (massimo 25): preferenze e profilo erano vuoti.
- Il «Percorso lavoratore» caricato è rimasto **12 minuti in coda** dietro la ricerca. L'utente in
  chat: «come mai non funziona nulla?», «non lo ha scannerizzato». L'assistente non vedeva la coda.
- Accettate 20 proposte di profilo: sono partiti **20 controlli separati (18 chiamate Opus, 4,18 € su
  5,66 € totali)**.
- 4 risposte AI troncate a 4096 token (valutatore a lotti, analista documenti): lavoro perso e pagato.
- Tre fonti in errore a ogni ricerca: Adzuna e Jooble senza chiave, IMAP Gmail rifiutato.
- Una ricerca è rimasta «in coda» per sempre.
- Non c'è un log del server. Il backup prima della migrazione è già stato sovrascritto (ne restano 5).
- La password dell'amministratore è scritta in chiaro nel registro di avvio.

## Fase 0 — Urgenze emerse dall'uso (bug, nessuna nuova pagina)
1. **Coda dei task**: le azioni dell'utente (estrazione documenti, chat, CV) non aspettano la ricerca.
   Due corsie (interattiva / di sfondo) o più worker; la ricerca in coda bloccata va sbloccata.
2. **Risposte troncate**: `max_tokens` per ruolo in `role.yaml`. Se il JSON è troncato si riprova una
   volta con un limite più alto o con un lotto dimezzato (valutatore).
3. **Controllo del profilo**: uno solo per profilo, accorpato (attesa di qualche secondo dopo
   l'ultima proposta accettata). Controlli di sola forma con il livello economico.
4. **Fonti senza chiave**: stato «da configurare» (non «errore»), saltate dalla ricerca, con un
   collegamento a dove si inserisce la chiave. IMAP: messaggio chiaro («Gmail: serve una password per
   le app e IMAP attivo») e scelta del server da elenco.
5. **Profilo vuoto**: prima di ricerca e CV, un avviso che dice cosa manca. Nulla si blocca (nessun
   campo è obbligatorio), ma l'utente sa perché i punteggi sono bassi.
6. **Assistente**: vede lo stato di task e documenti («il documento è in coda, parte tra poco»).
7. **Avvio e log**:
   - log del server in `data/logs/server.log` a rotazione;
   - nessuna password nel registro;
   - niente falso «Errore fatale» del controllo «già acceso?»;
   - il backup fatto prima di una migrazione non ruota mai via;
   - spegnimento con la riga finale nel registro.
8. **Icona e titolo**: `index.html` con `lang="it"`, titolo «SearchJob», favicon giusta (oggi
   `/vite.svg` dà 404).

## Fase 1 — Libreria di selezione rapida (fondamenta)
Oggi quasi tutto usa `<select>` e checkbox nativi o testo libero separato da virgole. Non esistono
Combobox, Command o Popover.
- **Componenti UI** (shadcn, già in uso):
  - Popover, Command (`cmdk`), Switch, Accordion, ToggleGroup;
  - un componente unico **`CatalogPicker`**: tendina con ricerca istantanea, gruppi, icone, breve
    descrizione, scelta singola o multipla, valore personalizzato e, in fondo, **«Cerca con il
    sistema»**.
- **Backend**:
  - un registro unico dei cataloghi, `GET /catalog/{tipo}?q=`;
  - i tipi: provider, modelli, comuni, ruoli ESCO, settori, agenzie, portali, preset email,
    connettori, plugin;
  - si eliminano gli elenchi duplicati (provider in frontend e backend, portali in due file).
- **«Cerca con il sistema»**: usa ciò che esiste (`find_sites` per le fonti, ESCO per i ruoli) e
  propone risultati da confermare, mai attivati da soli.
- **Primo uso**:
  - preferenze: ruoli da ESCO, zona dai comuni, settori dal catalogo, al posto del testo con le
    virgole;
  - provider e modello;
  - server email.

## Fase 2 — Libreria di connettori e plugin
- `catalog/connectors.yaml`: per ogni connettore nome, descrizione, tipo (MCP locale o remoto),
  comando o URL modello, campi da compilare (chiavi → cassaforte), avvertenze (termini d'uso), icona.
- Tendina con ricerca in Connettori: si sceglie, si compilano solo i campi richiesti, «Verifica».
- **«Cerca con il sistema»** per connettori e plugin non in libreria: ricerca web e AI, con una
  scheda di proposta (fonte, rischi, permessi richiesti). L'utente conferma, nulla si installa da solo.
- Plugin: la libreria affianca il caricamento `.zip`, che resta.
- Gli scraper contro i termini dei portali (es. JobSpy) restano spenti di default, con un avviso.

## Fase 3 — Impostazioni: complete ma semplici
Oggi ci sono 10 schede in una riga e voci sparse in altre pagine:
- chiavi delle fonti in Annunci;
- tema nella barra laterale;
- nessuna scheda per cassaforte, backup, notifiche;
- campi del backend senza interfaccia: candidature spontanee, esperimenti, Places, Reddit.

Proposta (il layout va disegnato nel mockup prima del codice):
1. **Generale**: lingua, tema, dati e backup (con «Ripristina»), esportazione.
2. **Account e sicurezza**: account, password, cassaforte, privacy e documenti d'identità, elimina
   account.
3. **Intelligenza artificiale**:
   - provider con **verifica delle chiavi** (spec `2026-11-09-verifica-chiavi-design.md`);
   - livello e modello per ruolo;
   - spesa del mese e tetto.
4. **Ricerca annunci**: fonti, chiavi API, limiti, frequenze, ricerca web (tutto qui, non più in
   Annunci).
5. **Candidature**: email candidature, candidature spontanee, CV e lettere, esperimenti.
6. **Connettori e plugin**: la libreria della Fase 2.
7. **Notifiche**: quali eventi, in app e/o email.
8. **Avanzate**: assistente (modalità sviluppatore), utenti (solo amministratore).

Regole comuni:
- per ogni sezione, valori consigliati già impostati e un riquadro «Avanzate» chiuso;
- una riga di spiegazione per campo;
- salvataggio con stato («Salvataggio…» → «Salvato»);
- «Ripristina predefiniti»;
- un campo di **ricerca nelle impostazioni**;
- nessun campo obbligatorio;
- niente nomi tecnici visibili (es. `valutatore_lotto`).

**Spec delle Fasi 1–3** (con Chiavi API e Ruoli, decisioni 5–6):
`docs/superpowers/specs/2026-11-09-selezione-rapida-impostazioni-design.md`; mockup nella riga «Fasi 1–3»
dell'Anteprima UI (https://claude.ai/artifact/Wuuuofy6MsRDQ1S9Byktgn).

## Fase 4 — Tutto in italiano
Login, registrazione, recupero e reset password, utenti amministratore, impostazioni account, pagine
di errore e «non trovato», toast, tabella dati, messaggi d'errore del backend (login, utenti, deps) e
le 3 email. Il footer perde i link social di FastAPI.

## Fase 5 — Robustezza dell'interfaccia
- Pagine bianche senza profilo o in caricamento (aziende, contatti, risultati) → stato vuoto con
  invito.
- Errori di lettura mostrati sempre (gestore globale): oggi si vedono solo 401 e 403.
- Un 403 «privilegi insufficienti» non fa più uscire l'utente.
- `onError` sulle ~27 azioni che ne sono prive.
- «Preferenze» nel menu laterale.

## Fase 6 — Funzioni dello spec ancora mancanti
- **Errori degli agenti** (spec `2026-11-09-errori-agenti-design.md`): pagina, icona, riquadro.
- Riquadri «Chiavi API» ed «Errori» nella Dashboard.
- Eval per ruolo (`backend/tests/evals/`).
- Interfaccia per escludere un'agenzia.
- Tipo di provider «abbonamento».

## Fase 7 — Verifica finale completa
- `scripts/check.sh` con E2E.
- Prova reale guidata nel browser di ogni pagina con un profilo finto.
- Misura del costo AI di un giro tipico (obiettivo: controllo profilo e valutazione sotto 1 €).
- Rapporto in `docs/ottimizzazione/`.

## Ordine e consegna
Fase 0 subito (una PR). Fasi 1→3 in sequenza, ognuna con spec, mockup, PR e merge. Fasi 4–5
possono andare in parallelo alla 1. Fase 6 dopo la 3. Fase 7 alla fine.

## Decisioni dell'utente (9/11)
1. Primi connettori in libreria: **email** (Gmail, Outlook…), **ricerca web** (Tavily, Brave…),
   **portali di lavoro** (spenti di default se contrari ai termini d'uso, con avviso).
2. «Cerca con il sistema»: **ricerca web + AI con tetto di spesa mensile modificabile**; ogni proposta
   va confermata.
3. Impostazioni: **menu laterale** con le 8 sezioni, contenuto a destra, ricerca in alto.
5. **Chiavi API riorganizzate** in un unico posto: collega → verifica → salva; sotto il nome di ogni
   chiave l'elenco salvato dei modelli o servizi che offre (aggiornabile con «Verifica di nuovo»).
   Accanto al nome: saldo (del servizio o **stimato** da credito caricato − spesa misurata) e token in
   input/output del **mese corrente** (spec §6.5).
6. **Ruoli in ordine** (nomi e gruppi comprensibili): l'utente sceglie il modello di ogni ruolo, anche
   diverso dal consigliato, e salva la configurazione; più configurazioni con nome (es. «Economica»,
   «Qualità») tra cui passare, una attiva (confermato dall'utente).
4. Ordine: **prima spec e mockup delle fasi 1–3, nessun codice** (compresa la Fase 0) finché l'utente
   non li approva.
