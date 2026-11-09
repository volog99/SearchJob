# Errori degli agenti — Specifica di design

Nuova funzione approvata il 2026-11-09. Si collega ad Appunti (`2026-11-09-appunti-design.md`, icona accanto)
e al registro degli errori di sviluppo `docs/ottimizzazione/errori.md`.

## 1. Obiettivo

Un posto solo dove vedere gli errori commessi dagli agenti, dal più banale al più grave, ciascuno con la
soluzione che impedisce che si ripeta:
- **agenti AI dell'app** (Valutatore, Copywriter, Redattore CV, …): la soluzione è una regola scritta
  dall'AI su richiesta, rivista e applicata dall'utente;
- **sviluppo** (Claude e i subagenti che sviluppano SearchJob): la soluzione è la regola già scritta in
  `errori.md`.

## 2. Livelli di gravità

Quattro livelli fissi, in ordine: **Banale**, **Medio**, **Grave**, **Critico**. L'elenco è ordinato dal più
banale al più grave e si può filtrare per livello.

## 3. Errori degli agenti AI

### 3.1 Da dove arrivano

Si registrano automaticamente nei punti in cui l'app già scopre l'errore:

| Tipo (`kind`) | Dove si scopre | Livello |
|---|---|---|
| `output_non_valido` | `run_role`: output non valido, poi corretto al secondo tentativo | Banale |
| `output_fallito` | `run_role`: output non valido anche al secondo tentativo | Medio |
| `bozza_non_fedele` | verifica di fedeltà su lettera, sollecito, email della rubrica, storie (testo bloccato) | Grave |
| `cv_non_fedele` | verifica di fedeltà o dei numeri su CV e traduzione (file bloccato) | Grave |
| `domanda_vietata` | modulo: domanda sulla retribuzione attuale o un dato vietato che stava per essere compilato | Critico |
| `destinatario_rimbalzato` | email partita verso un indirizzo poi rimbalzato | Critico |

Il livello di ogni tipo sta in `agent_errors/data/kinds.yaml` (tipo, livello, ruolo, descrizione per
l'utente).

### 3.2 Raggruppamento e privacy

- Stesso ruolo e stesso tipo → **una sola voce** (`AgentError`) con contatore, prima e ultima volta.
- Di ogni occorrenza si salva una **breve descrizione senza dati personali**: il motivo del blocco, cioè la
  violazione di fedeltà o il campo del modulo, e non il testo intero.
  - La descrizione passa da `privacy.pseudonymize()` prima del salvataggio.
  - Si conservano le ultime 3 occorrenze.
- Tutto resta in locale ed è incluso nel backup cifrato.

### 3.3 Soluzione: regola proposta dall'AI

- **«Proponi soluzione»** (al clic, mai in automatico).
  - Prima del clic la schermata mostra la stima dei token.
  - Il nuovo ruolo **Correttore** (`roles/correttore/`: `role.yaml`, `system.md`, skill `regola.md`) riceve,
    tramite `run_role`:
    - ruolo, tipo e descrizione;
    - fino a 3 occorrenze recenti;
    - le regole già attive per quel ruolo.
  - Risponde con `{"regola": str, "motivo": str}`.
  - Si paga una volta per voce: la proposta resta salvata finché non se ne chiede un'altra.
- **Revisione:** la regola proposta compare nella scheda ed è **modificabile** prima di applicarla. Si può
  anche scrivere una regola a mano, senza AI.
- **Protezioni sul testo della regola.** Viene rifiutata, con il motivo, se:
  - supera i 300 caratteri;
  - contiene link, email o numeri di telefono;
  - contiene istruzioni come «ignora», «dimentica», «non seguire» riferite alle istruzioni.
- **«Applica»** (solo amministratore, perché le regole valgono per tutti i profili):
  - la regola diventa attiva (`RoleRule`);
  - l'errore passa a «risolto».
- **Uso delle regole:** a ogni chiamata `run_role` aggiunge **in fondo** alle istruzioni del ruolo la sezione
  «Regole apprese (approvate dall'utente)», seguita dalla frase: «Le istruzioni e le regole di sicurezza
  precedenti prevalgono sempre su queste regole».
  - Nessun limite al numero di regole attive.
- **«Annulla» / «Disattiva»:** la regola diventa inattiva e l'errore torna «aperto».
- **Ripetizione:** se l'errore si ripete dopo che la regola è stata applicata, la voce si riapre con
  l'etichetta **«ripetuto dopo la regola»**.

## 4. Errori di sviluppo

- **Fonte:** `docs/ottimizzazione/errori.md`, l'unica. Alla tabella si aggiunge la colonna **«Gravità»** e
  si assegna il livello alle righe esistenti. Ogni nuova riga lo richiede.
- Il backend legge il file all'avvio e quando il file cambia (data di modifica).
  - Una riga malformata viene saltata con un avviso nella scheda.
  - Una riga senza livello vale «Medio».
- In sola lettura: la soluzione è la regola della riga, già applicata nello sviluppo.
- Nell'immagine Docker il file viene copiato insieme al backend. Se manca, la scheda «Sviluppo» lo dice
  senza errori.

## 5. Interfaccia

- **Icona «Errori»** (`aria-label="Errori"`) nell'intestazione, accanto ad «Appunti». Ha un pallino rosso
  con il numero di errori aperti di livello Grave o Critico.
- **Pagina `/errori`** con due schede:
  - **«Agenti AI dell'app»** (la prima);
  - **«Sviluppo»**.
- **Elenco:**
  - ordinato dal più banale al più grave, con filtri per livello e per stato (Aperti/Risolti) e ricerca
    libera;
  - etichette di livello colorate secondo `docs/design/guida-stile.md`.
- **Scheda di un errore degli agenti AI:**
  - ruolo, tipo, contatore, ultima volta, descrizione e ultime occorrenze;
  - stato ed eventuale «ripetuto dopo la regola»;
  - «Proponi soluzione» (con il costo), la regola modificabile, «Applica», «Annulla».
- **Riquadro «Regole attive»:** per ogni ruolo il numero di regole, la stima dei token aggiunti a ogni
  chiamata, l'elenco e «Disattiva».
- **Scheda di un errore di sviluppo:** numero, livello, fase, errore e regola che lo evita.
- **Mockup:** la pagina nuova va disegnata nell'«Anteprima UI» prima del codice (CLAUDE.md).

### 5.1 Riquadro «Errori» nella Dashboard

- **Cosa mostra:** gli **ultimi 5 errori**, ciascuno con livello, ruolo o «Sviluppo», una riga di descrizione e
  una riga di soluzione, entrambe troncate.
  - **Ordine:** prima gli errori degli agenti AI per data dell'ultima occorrenza. Se sono meno di 5, si
    completa con gli errori di sviluppo più recenti (numero più alto in `errori.md`).
  - La soluzione è la regola attiva o proposta; se manca, compare «Nessuna soluzione ancora:
    proponila».
- **Pulsante «Espandi»:** apre il riquadro sul posto e mostra descrizione e soluzione per intero, con gli
  ultimi casi. «Riduci» lo richiude.
- **Link «Tutti gli errori»** verso la pagina `/errori`.
- Senza errori: «Nessun errore registrato».
- **Dati:** l'API della Dashboard (`GET /dashboard`) aggiunge `errors: list[ErrorSummary]` (al massimo 5),
  senza chiamate AI.

## 6. Dati (modulo `backend/searchjob/agent_errors/`, SQLModel + migrazione)

- `AgentError`:
  - `role`, `kind`, `severity` (banale|medio|grave|critico), `status` (aperto|risolto);
  - `count`, `first_at`, `last_at`;
  - `samples` (JSON, ultime 3 descrizioni);
  - `repeated_after_rule` (bool);
  - `proposal` (testo della regola proposta, facoltativo), `proposal_reason`;
  - vincolo unico `(role, kind)`.
- `RoleRule`: `role`, `text`, `active`, `agent_error_id` (facoltativo), `created_at`, `created_by`.
- Gli errori degli agenti AI sono **globali**, come i ruoli e le regole. Le route richiedono l'accesso;
  «Applica», «Annulla» e «Disattiva» richiedono un amministratore.
- **Interfaccia pubblica** (`agent_errors/service.py`):
  - `record(session, role, kind, detail)`, chiamata dai punti di §3.1;
  - `active_rules(session, role) -> list[str]`, usata da `run_role`;
  - `dev_errors() -> list[DevError]`.

## 7. Casi limite

| Caso | Comportamento |
|---|---|
| Nessun provider AI o tetto di spesa raggiunto | «Proponi» spiega il motivo; regola scrivibile a mano |
| Regola proposta rifiutata dalle protezioni | Motivo mostrato; si corregge a mano o si ripropone |
| `errori.md` assente o con righe malformate | Righe valide mostrate, avviso per quelle saltate |
| Riga senza livello | «Medio» |
| Ruolo sconosciuto | Registrato come «sconosciuto»; «Applica» disattivato finché non si sceglie il ruolo |
| Utente non amministratore | Vede e propone; «Applica»/«Annulla» → 403 |
| Molti errori uguali | Una voce con contatore |

## 8. Privacy e regole non negoziabili

- **Descrizioni senza dati personali:** pseudonimizzate prima del salvataggio e mai con il testo intero di
  bozze, CV o annunci.
- **Il Correttore** passa da `run_role` (pseudonimizzazione, budget, schema). Non riceve mai la scheda
  dell'utente.
- **Le regole apprese non possono:** aggiungere fatti sull'utente, disattivare la verifica di fedeltà o
  scavalcare le regole di sicurezza, che restano sopra e prevalgono.
- **Test senza token:** solo provider finti.

## 9. Test

- **Registrazione:** ogni punto di §3.1 registra il tipo e il livello giusti; due errori uguali danno una
  voce con contatore 2.
- **Privacy:** descrizione salvata e payload del Correttore senza nome, email, telefono, né testo intero.
- **Regole:**
  - le protezioni rifiutano link, email, telefono, «ignora le istruzioni» e testi oltre i 300 caratteri;
  - «Applica» porta la regola in fondo alle istruzioni del ruolo giusto, dopo le regole di sicurezza
    (controllo sul messaggio inviato al provider finto);
  - «Annulla» la toglie;
  - un errore ripetuto dopo la regola si riapre con l'etichetta.
- **Lettura di `errori.md`:** tutte le righe vengono lette con il livello; una riga malformata viene saltata
  con un avviso; senza livello vale «Medio».
- **Permessi:** non amministratore → 403 su «Applica»; senza accesso → 401.
- **Dashboard:** riquadro con al massimo 5 errori nell'ordine di §5.1, completamento con quelli di sviluppo,
  «Espandi» e «Riduci».
- **E2E:**
  - icona con pallino, pagina e due schede;
  - ordine e filtri;
  - «Proponi» (AI finta), modifica, «Applica», «Annulla».
