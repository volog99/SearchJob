# Corsi gratuiti finanziati — Specifica di design

Nuova funzione approvata il 2026-11-09. Si collega alle lacune (`jobs/learning.py`, `/profiles/{pid}/gaps`),
all'elenco statico `data-static/corsi.yaml`, alla ricerca web (`companies/finders/websearch.py`) e al registro
delle attività (`2026-11-09-obblighi-disoccupato-design.md`).

## 1. Obiettivo

Per ogni lacuna rilevata negli annunci (patente C, HACCP, carrello elevatore, inglese…), trovare corsi
**gratuiti o finanziati** vicini (GOL, Regione, CPI, fondi interprofessionali) con un clic, invece di un elenco
fisso.

## 2. Funzionamento

- **Pulsante «Cerca corsi gratuiti»** per ogni lacuna, nella sezione Lacune del Profilo. Mai in automatico.
- **Ricerca web** con il finder già presente (Tavily o il servizio configurato):
  - una richiesta per lacuna;
  - testo della ricerca: «corso gratuito <lacuna> <regione> GOL OR "finanziato" OR "Regione"»;
  - zona dal comune della scheda;
  - siti preferiti: domini della Regione, `*.gov.it`, enti di formazione accreditati;
  - esclusi i portali vietati dalla lista (`webpolicy.never_read`).
- **Estrazione con regole, senza AI:**
  - titolo, ente, link, sede o modalità (online), data di scadenza delle iscrizioni se presente nel testo;
  - parole come «gratuito», «finanziato», «GOL», «FSE+», «voucher» → etichetta **gratuito/finanziato**.
- **Facoltativo:** «Riassumi con l'AI» al clic su un risultato, con la stima del costo mostrata prima, per avere
  requisiti, durata e sede. Passa da `run_role` (pseudonimizzazione).
- **Risultati salvati 30 giorni** per lacuna: ripetere la ricerca non costa finché non scadono.
- **Ripiego:** se la ricerca web non è configurata o non trova nulla, si mostra l'elenco statico
  `corsi.yaml` con «elenco generale».

## 3. Interfaccia

- **Sotto ogni lacuna:** risultati con titolo, ente, etichetta gratuito/finanziato, scadenza, «Apri» (link) e
  «Segna come seguito».
- **«Segna come seguito»:** il corso entra nel registro delle attività di ricerca, con la data. Se il corso
  rilascia una certificazione, si può aggiungere alla scheda; l'utente conferma e la verifica di fedeltà resta
  valida.

## 4. Dati

- `CourseResult`: `profile_id`, `lacuna`, `titolo`, `ente`, `url`, `gratuito` (bool), `scadenza`,
  `trovato_il`.
- `CourseTaken`: `profile_id`, `titolo`, `url`, `dal`, `al`, `certificazione`.

## 5. Privacy

- **Alla ricerca web vanno solo la lacuna e la regione,** mai nome o dati personali.
- **Il riassunto AI** passa da `run_role`.

## 6. Casi limite

| Caso | Comportamento |
|---|---|
| Ricerca web non configurata | Pulsante con «configura la ricerca web nelle Impostazioni» ed elenco statico |
| Nessun risultato | «Nessun corso gratuito trovato in <regione>», con l'elenco generale |
| Risultato a pagamento | Etichetta «a pagamento?», mostrato in fondo |
| Comune della scheda mancante | Ricerca nazionale, con l'avviso |
| Lacuna già colmata (certificazione presente) | Lacuna non mostrata, come oggi |

## 7. Test

Ricerca web finta, nessuna chiamata vera.
- **Testo della ricerca:** contiene lacuna e regione, nessun dato personale.
- **Estrazione:** etichetta gratuito/finanziato dalle parole chiave; scadenza riconosciuta; portali vietati
  scartati.
- **Cache di 30 giorni:** la seconda ricerca non fa chiamate.
- **Ripiego** sull'elenco statico.
- **«Segna come seguito»:** il corso entra nel registro delle attività.
- **E2E:** lacuna → «Cerca corsi gratuiti» → risultati → «Segna come seguito».
