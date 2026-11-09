# Verifica delle chiavi API — Specifica di design

Nuova funzione approvata il 2026-11-09. Riguarda le Impostazioni:
- provider AI: `components/Settings/ProvidersSection.tsx`;
- fonti di annunci: `components/Jobs/SourcesPanel.tsx`.

**Aggiornamento:** dove vivono le chiavi (vista unica «Chiavi API»), l'elenco salvato di modelli e servizi
(`KeyStatus.offers`), il registro dei nomi (`core/keys.py`) e le route `/keys` sono in
`2026-11-09-selezione-rapida-impostazioni-design.md` §6, che prevale in caso di differenze.

## 1. Obiettivo

Quando si inserisce una chiave API, **prima di salvarla** un pulsante «Verifica» deve dire:
- se la chiave funziona;
- cosa dà: servizi, modelli AI, credito residuo e disponibilità d'uso.

Per i provider AI deve mostrare l'elenco dei modelli, con icone che indicano cosa sa fare ciascuno e per
quali compiti è più portato, accompagnato da una leggenda. Dopo il salvataggio le chiavi restano sotto
controllo: stato, avvisi, spesa del mese e tetto.

## 2. Pulsante «Verifica»

- **Posizione:** accanto a ogni campo chiave, con un'icona a scudo con spunta. Si attiva appena il campo
  non è vuoto.
- **Prova senza salvare:**
  - la chiave va solo al backend locale (`POST`, mai nell'URL);
  - non viene scritta nella cassaforte;
  - non compare in log, messaggi d'errore o notifiche.
- **Esito:**
  - verde «Funziona», con quello che la chiave offre;
  - oppure rosso, con il motivo in italiano: chiave errata, permessi insufficienti, quota esaurita, servizio
    non raggiungibile.
- **Salvare senza verifica** resta possibile, con l'avviso «Non verificata».
- **Al massimo una verifica ogni 10 secondi per servizio,** così un doppio clic non consuma richieste.
- **Costo:** dove serve una richiesta vera (Anthropic, OpenAI, Gemini) accanto al pulsante compare «una
  richiesta minima, costo trascurabile». Altrove la verifica è gratuita.

## 3. Cosa rileva per ogni servizio

Credito e disponibilità si mostrano **solo se il servizio li espone**. Altrimenti compaiono «Credito: non
visibile con questa chiave» e il link alla console del servizio. Mai un numero inventato.

| Servizio | Credito | Disponibilità | Come |
|---|---|---|---|
| OpenRouter | sì: residuo, limite, azzeramento | sì | `GET /api/v1/key` |
| Tavily | sì: usati e limite del piano | sì | `GET /usage` |
| Anthropic | no | richieste e token al minuto rimasti | intestazioni `anthropic-ratelimit-*` di una richiesta minima |
| OpenAI (e compatibili) | no | richieste e token al minuto rimasti | intestazioni `x-ratelimit-*` di una richiesta minima |
| Gemini | no | «quota esaurita» se il servizio lo dice | richiesta minima |
| Ollama / LM Studio (locali) | gratis | sempre | elenco dei modelli installati |
| Reddit | gratis | richieste rimaste e azzeramento | intestazioni `x-ratelimit-*` |
| Adzuna, Jooble, Google Places | no | «funziona» o «quota esaurita» | una ricerca di prova |

- Per **Adzuna e Jooble** la verifica mostra anche quanti annunci trova per un mestiere di prova
  («magazziniere»).
- Per **Google Places** ricorda di impostare il tetto di quota nella console Google.

I campi chiave di **Google Places** (`api:google_places`) e **Reddit** (`api:reddit`: client_id,
client_secret, utente, password) oggi mancano nell'interfaccia: si aggiungono nella sezione delle fonti, con
la loro verifica.

## 4. Elenco dei modelli AI con icone

- **Fonte:** l'elenco dei modelli restituiti dalla chiave, arricchito con `catalog/models.yaml`.
- **Icone «cosa sa fare»** (icone lucide):
  - legge immagini e PDF scansionati (`vision`);
  - usa strumenti (`tool_use`, serve all'Assistente con i connettori);
  - ricerca web (`web_search`);
  - testi lunghi (`context` > 100.000);
  - locale e gratuito (`local`);
  - costo €, €€ o €€€, a fasce dal prezzo medio di ingresso e uscita.
- **Icone «più portato per»:** compaiono quando il punteggio `quality` è almeno 8 su 10.
  - **Valutare annunci** (`ragionamento`);
  - **Scrivere lettere e CV** (`scrittura`);
  - **Leggere annunci e documenti** (`estrazione`).

  Il migliore dell'elenco per ogni compito ha una stellina.
- **Leggenda:** una piccola leggenda sopra l'elenco; ogni icona ha anche un tooltip e un `aria-label`.
- **Modello non presente nel catalogo:** «caratteristiche non note».
- **«Cosa userebbe SearchJob»:** sotto l'elenco, per ogni ruolo AI, il modello che l'app sceglierebbe con
  quella chiave. Usa `ai/recommend.py` con il livello attuale e non salva nulla.

## 5. Chiave nel posto sbagliato

- **Prima della verifica:** spazi, a capo e virgolette ai lati vengono tolti da soli.
- **Il tipo si riconosce dal prefisso,** quando è noto: `sk-ant-` Anthropic, `sk-or-` OpenRouter, `sk-`
  OpenAI, `AIza` Google/Gemini e Places, `tvly-` Tavily. Se il prefisso non corrisponde al campo compare
  «Sembra una chiave X: vuoi usarla lì?», con un pulsante che sposta il valore.
- **Il prefisso è solo un suggerimento:** la verifica vera resta quella del servizio.

## 6. Dopo il salvataggio: stato, controllo periodico, avvisi

- **Stato di ogni chiave salvata:** «Verificata il …», l'ultimo credito o disponibilità rilevati, oppure
  «Non funziona più: motivo».
- **Controllo giornaliero gratuito** dove esiste (OpenRouter, Tavily, Ollama/LM Studio, Reddit). Per gli
  altri servizi lo stato si aggiorna con l'uso reale:
  - un errore di autenticazione o di quota in una chiamata vera aggiorna lo stato;
  - nessuna richiesta a pagamento parte in automatico.
- **Avvisi in «Da fare oggi» della Dashboard:**
  - chiave non più valida;
  - quota esaurita;
  - credito sotto la soglia scelta dall'utente per quella chiave (facoltativa).
- **Le chiavi delle fonti** (Adzuna, Jooble, Tavily, Places, Reddit) hanno lo stesso stato e gli stessi
  avvisi.

## 7. Spesa reale e tetto mensile (provider AI)

- Accanto a ogni chiave AI: «Questo mese: X € · N chiamate», dai dati che l'app registra già (`AiCall`).
- **Il tetto mensile per chiave esiste già** (`ProviderConnection.monthly_budget_eur`, rispettato da
  `run_role`): diventa visibile e modificabile nella scheda della chiave. Raggiunto il tetto, l'app passa al
  modello successivo della catena.

## 7.1 Riquadro «Chiavi API» nella Dashboard

- **Una riga per chiave salvata** (provider AI e fonti):
  - nome;
  - stato (✓ funziona / ✗ non funziona / ? mai verificata);
  - credito o disponibilità, se noti;
  - per le chiavi AI, la spesa del mese rispetto al tetto («1,85 € di 10 €»).
- **Ordine:** prima le chiavi con un problema (non valida, quota esaurita, credito sotto soglia), poi le
  altre.
- **Pulsante «Espandi»:** apre il riquadro sul posto e mostra per ogni chiave tutti i dettagli dell'ultima
  verifica (motivo, azzeramento, numero di modelli, ultima verifica) e il pulsante «Verifica ora». «Riduci» lo
  richiude.
- **Link «Gestisci chiavi»** verso le Impostazioni.
- Senza chiavi salvate: «Nessuna chiave: aggiungine una nelle Impostazioni».
- **Dati:** l'API della Dashboard (`GET /dashboard`) aggiunge `keys: list[KeySummary]` dallo stato salvato
  (`KeyStatus`) e da `AiCall`. Nessuna chiamata ai servizi durante il caricamento della Dashboard.

## 8. Dati e componenti

- **Backend:**
  - `ai/keycheck.py`: una funzione `check(provider, key, base_url) -> KeyCheck` per i provider AI, che
    restituisce esito, motivo, modelli, credito e disponibilità;
  - `jobs/keycheck.py`: lo stesso per le fonti;
  - un adattatore per servizio, con una sola chiamata leggera.
- **Route:**
  - `POST /ai/connections/verify` (chiave non salvata);
  - `POST /ai/connections/{id}/verify` (chiave salvata, esistente);
  - `POST /settings/sources/keys/verify`.

  Tutte solo per amministratore.
- **Stato salvato:**
  - `KeyStatus`: `key_ref` (id del collegamento o nome della chiave della fonte), `ok`, `reason`,
    `credit`, `credit_limit`, `availability` (JSON), `checked_at`, `alert_below` (soglia, facoltativa);
  - migrazione.
- **Controllo giornaliero:** registrato con `tasks.register_periodic`, come la pulizia della rubrica.
- **Frontend:**
  - `components/Settings/KeyVerifyButton.tsx`, `KeyStatusBadge.tsx`, `ModelList.tsx`, `ModelLegend.tsx`,
    `RoleRecommendation.tsx`;
  - modifiche a `ProvidersSection.tsx` e `SourcesPanel.tsx`.

## 9. Casi limite

| Caso | Comportamento |
|---|---|
| Cassaforte chiusa | La verifica funziona, perché non salva; «Salva» chiede di sbloccare |
| Servizio non raggiungibile o timeout (10 s) | «Servizio non raggiungibile», chiave non giudicata |
| 401/403 | «Chiave non valida o senza permessi» |
| 429 / quota | «Quota esaurita o limite raggiunto», con l'azzeramento se il servizio lo indica |
| Modelli non nel catalogo | Elenco mostrato con «caratteristiche non note» |
| Credito non esposto | «Credito: non visibile con questa chiave» e link alla console |
| Nessun provider salvato | «Cosa userebbe SearchJob» si basa solo sulla chiave in verifica |

## 10. Privacy e sicurezza

- La chiave non compare mai in log, eccezioni, notifiche, risposte API (salvo l'esito) né nel frontend
  dopo il salvataggio.
- Nessuna chiave passa da un provider AI: la verifica è una chiamata diretta al servizio della chiave.
- Le verifiche periodiche usano solo i controlli gratuiti.

## 11. Test

Servizi finti (`httpx.MockTransport`), nessuna chiamata vera, nessun token.
- **Per ogni adattatore:**
  - chiave valida → esito, modelli o conteggio, credito e disponibilità quando esposti;
  - 401 → «non valida»;
  - 429 → «quota esaurita»;
  - timeout → «non raggiungibile».
- **La chiave non resta salvata:** nessun segreto nella cassaforte dopo la verifica e nessuna traccia nei log
  catturati.
- **Limite di una verifica ogni 10 secondi** per servizio.
- **Icone:** le caratteristiche e le fasce di costo derivano dal catalogo; la stellina va al migliore per
  ogni compito.
- **Prefissi:** riconoscimento, pulizia degli spazi e suggerimento di spostamento.
- **Controllo giornaliero:** aggiorna lo stato; avviso in «Da fare oggi» per chiave non valida e credito
  sotto soglia.
- **Spesa:** il mese e il numero di chiamate per chiave tornano con `AiCall`; il tetto modificabile viene
  rispettato.
- **Permessi:** un utente non amministratore riceve 403.
- **Dashboard:** riquadro con le chiavi con problemi in cima, spesa e tetto, «Espandi» con i dettagli e
  «Verifica ora».
- **E2E:**
  - verifica di una chiave AI (servizio finto) → elenco con icone, leggenda e «Cosa userebbe»;
  - chiave nel campo sbagliato → suggerimento;
  - verifica fallita → motivo;
  - salvataggio → stato.
