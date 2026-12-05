# Prova di accettazione dell'estrazione locale (E4, 04/12/2026)

Spec `docs/superpowers/specs/2026-12-03-estrazione-locale-design.md` §5, piano
`docs/superpowers/plans/2026-12-03-estrazione-locale.md` (tappa E4).

> **In evidenza per la regia e l'utente**
> - **Il confronto con l'estrattore nel cloud non è stato fatto.** Le connessioni cloud ci sono (Anthropic, DeepSeek,
>   OpenRouter), ma le chiavi stanno nella cassaforte cifrata con la master password: uno script di prova non può
>   usarle e un agente non può inserire la password. Il confronto è stato fatto con `qwen3:8b` sul PC, cioè lo stesso
>   ruolo e lo stesso percorso dell'estrattore attuale (una lettura, 12.000 caratteri), con un modello di chat locale.
> - **La regola «meno della metà» non scatta contro `qwen3:8b`:** NuExtract trova 95 annunci, `qwen3:8b` 66. Contro il
>   cloud resta da verificare: è la condizione dello spec per rendere NuExtract predefinito, quindi la decisione resta
>   all'utente. Nessuna impostazione predefinita è cambiata.
> - Costo stimato del confronto cloud sulle stesse 20 pagine (token di `qwen3:8b` come misura: 56.935 in ingresso,
>   24.269 in uscita, prezzi di `catalog/models.yaml`): ~0,02 € con `deepseek-flash` o `claude-haiku-5-5`, ~0,32 € con
>   `claude-sonnet-5-5`. Si fa dall'app con la cassaforte aperta: ruolo Estrattore sul modello cloud, stesse pagine.

## Come si è misurato
- **Pagine:** 20 siti di `catalog/user_sites.yaml` con esito `layout` e `pagina` (nessuno `non_strutturata` nell'elenco),
  scelti tra le sezioni che sembrano elenchi di offerte, bandi o lavori. Scaricate una volta con `manual.fetch_page`
  (robots.txt rispettato, 1 richiesta ogni 2 s per dominio): 25 lette, una scartata perché vuota (718 caratteri),
  20 usate. HTML salvato fuori dal repo e cancellabile; qui nessuna pagina e nessun titolo.
- **Percorso:** `jobs.sources.extract_ai.extract_postings` vero, con database SQLite temporaneo, profilo finto senza
  dati, una connessione Ollama locale e il ruolo Estrattore fissato sul modello in prova con riserva «fermati» (nessun
  altro modello entra). Stesse pagine HTML per i due modelli.
- **Misure per pagina:** annunci trovati (dopo verifica di fedeltà, unione dei doppioni e limite di 20); scartati dalla
  verifica di fedeltà (voci restituite dal modello meno voci verificate, per finestra); finestre = chiamate
  dell'Estrattore (per `qwen3:8b` 2 vuol dire una lettura non riuscita e rifatta); secondi dall'inizio alla fine della
  lettura. GPU da 8 GB, un modello alla volta (prima tutto NuExtract, poi tutto `qwen3:8b`).
- **NuExtract:** `nuextract3-searchjob:latest` (Modelfile di E2, `num_ctx` 16384), finestre di E3a fino a 72.800
  caratteri. **`qwen3:8b`:** catena normale dell'Estrattore, una lettura di 12.000 caratteri (`MAX_TEXT`).

## Risultati per pagina
| Sito | NuExtract trovati | NuExtract scartati | Finestre | NuExtract s | qwen3:8b trovati | qwen3:8b scartati | qwen3:8b s |
|---|---|---|---|---|---|---|---|
| trovolavoro | 8 | 0 | 2 | 108,4 | 0 | 4 | 86,3 |
| cercolavoro | 20 | 1 | 2 | 104,9 | 17 | 3 | 184,2 |
| repubblica_degli_stagisti | 0 | 0 | 1 | 0,3 | 0 | 0 | 26,0 |
| politiche_giovanili | 2 | 1 | 1 | 2,5 | 2 | 1 | 60,0 |
| happyangel | 0 | 0 | 1 | 0,7 | 0 | 0 | 31,5 |
| volabo | 0 | 0 | 1 | 0,8 | 0 | 0 | 51,8 |
| scambieuropei | 0 | 1 | 1 | 9,0 | 6 | 3 | 137,6 |
| adecco | 0 | 0 | 1 | 0,5 | 0 | 0 | 23,2 |
| manpower | 0 | 0 | 1 | 0,5 | 0 | 0 | 19,0 |
| synergie | 0 | 0 | 1 | 0,6 | 0 | 0 | 21,4 |
| maw | 20 | 3 | 3 | 96,6 | 2 | 0 | 53,7 |
| orienta | 10 | 0 | 1 | 13,3 | 10 | 0 | 115,2 |
| michael_page | 0 | 0 | 1 | 0,7 | 0 | 0 | 29,2 |
| gazzetta_ufficiale | 0 | 0 | 1 | 0,4 | 0 | 0 | 11,3 |
| concorsi_it | 2 | 0 | 1 | 3,7 | 0 | 2 | 55,2 |
| concorsando | 0 | 0 | 2 | 3,6 | 0 | 0 | 24,6 |
| job_in_tourism | 2 | 17 | 1 | 23,2 | 3 | 1 | 234,9 |
| artribune | 13 | 4 | 1 | 24,5 | 9 | 11 | 271,1 |
| exibart | 9 | 1 | 1 | 17,4 | 7 | 1 | 96,0 |
| cronoshare | 9 | 0 | 1 | 6,3 | 10 | 0 | 403,7 |
| **Totale** | **95** | **28** | 25 | **417,9** | **66** | **26** | **1.935,9** |

## Totali
| Misura | NuExtract | qwen3:8b |
|---|---|---|
| Annunci trovati | 95 | 66 |
| Voci restituite dal modello | 167 | 108 |
| Scartate dalla verifica di fedeltà | 28 (17%) | 26 (24%) |
| Pagine con almeno un annuncio | 10 su 20 | 9 su 20 |
| Secondi per pagina, media su 20 | 20,9 | 96,8 |
| Secondi per pagina, media sulle pagine con annunci | 40,1 | 172,9 |
| Pagina più lenta | 108 s (2 finestre) | 404 s (lettura rifatta) |
| Token in ingresso / in uscita | 88.173 / 29.507 | 56.935 / 24.269 |

## Note
- **NuExtract è 4–5 volte più veloce** di `qwen3:8b` sulla stessa GPU e legge più testo: sulle pagine lunghe le
  finestre trovano annunci oltre i primi 12.000 caratteri (maw 20 contro 2, trovolavoro 8 contro 0).
- **Dove perde:** scambieuropei (0 contro 6): la pagina è un articolo con offerte in paragrafi; NuExtract restituisce
  una voce sola, scartata dalla verifica. job_in_tourism: 17 voci su 19 scartate dalla verifica (titoli non presenti
  così nella pagina); da guardare se la fonte si attiva.
- **Doppioni tra finestre:** le voci verificate erano 139, gli annunci 95: l'unione con `jobs.dedup` toglie le voci
  ripetute da `previous_output` (cercolavoro 39 voci verificate → 20, trovolavoro 17 → 8).
- **9 pagine su 20 senza annunci per entrambi i modelli:** testo quasi vuoto senza JavaScript (Adecco, Manpower,
  Synergie, Michael Page: 550–1.600 token compreso il template), oppure sezioni che non sono elenchi di offerte (bandi per enti, articoli).
  L'esito `layout` della classificazione dice che la pagina ha una struttura ripetuta, non che abbia annunci nel
  testo statico: per questi siti né NuExtract né la ricetta servono senza una lettura con il browser.
- **Qualità:** nei campioni guardati (5 pagine) i titoli sono offerte vere della pagina; su artribune entrambi i modelli
  prendono articoli che raccolgono più opportunità («Lavorare nell'arte…»), non annunci singoli. Nessun annuncio
  inventato è passato: tutto ciò che resta compare nella pagina (verifica di fedeltà).
- **Tetto per giro:** con 10 pagine di serie e ~40 s per pagina con annunci, un giro occupa la GPU per ~7 minuti in media,
  fino a ~18 con dieci pagine lunghe (stima della spec: ~1 minuto a pagina).

## Confronto con il cloud (05/12/2026)
Completa il confronto che mancava sopra (richiesta del capo, 05/12/2026). Nessuna impostazione predefinita è cambiata.
- **Come:** stesso script e stesse 20 pagine HTML di E4 (salvate il 04/12, non riscaricate), percorso vero
  `extract_postings`, SQLite temporaneo, profilo finto vuoto, Estrattore fissato sul modello con riserva «fermati».
  NuExtract rifatto oggi sulle stesse pagine. Claude letto con l'abbonamento (`claude_abbonamento`, `claude -p`) con
  i nomi `claude-haiku-5-5` e `claude-sonnet-5-5`, perché le chiavi DeepSeek e OpenRouter nell'ambiente sono state
  rifiutate (401). **DeepSeek (`deepseek-flash`): non provato, chiave revocata.**
- **Privacy verificata:** per i modelli cloud passa un solo testo per pagina (12.000 caratteri, `MAX_TEXT`), e i
  passaggi da `privacy.pseudonymize()` (contati su `runner._mask`) sono 20 su 20 per Haiku e 20 su 20 per Sonnet.
  Nel codice: `runner.run_role`, `masked = policy.pseudonymize or not provider.is_local`. NuExtract resta sul PC.
- **Costo:** con l'abbonamento la spesa reale è 0 € (si consumano i limiti del piano). Prezzo equivalente con l'API
  (`catalog/models.yaml`): 0,03 € Haiku, 0,26 € Sonnet per le 20 pagine.

| Sito | NuExtract trovati | scartati | s | Haiku trovati | scartati | s | Sonnet trovati | scartati | s |
|---|---|---|---|---|---|---|---|---|---|
| trovolavoro | 8 | 0 | 201,5 | 3 | 0 | 6,3 | 3 | 0 | 6,8 |
| cercolavoro | 20 | 1 | 103,3 | 19 | 1 | 24,7 | 20 | 0 | 16,2 |
| repubblica_degli_stagisti | 0 | 0 | 2,6 | 0 | 0 | 5,2 | 0 | 0 | 6,1 |
| politiche_giovanili | 2 | 1 | 3,2 | 2 | 1 | 10,2 | 0 | 0 | 3,4 |
| happyangel | 0 | 0 | 0,8 | 0 | 0 | 4,4 | 0 | 0 | 1,9 |
| volabo | 0 | 0 | 0,9 | 8 | 1 | 16,2 | 0 | 0 | 2,5 |
| scambieuropei | 0 | 1 | 2,0 | 7 | 2 | 12,2 | 1 | 0 | 3,1 |
| adecco | 0 | 0 | 0,5 | 0 | 0 | 4,3 | 0 | 0 | 1,8 |
| manpower | 0 | 0 | 0,5 | 0 | 0 | 4,2 | 0 | 0 | 1,8 |
| synergie | 0 | 0 | 0,5 | 0 | 0 | 4,6 | 0 | 0 | 2,0 |
| maw | 20 | 3 | 106,1 | 0 | 2 | 7,7 | 2 | 0 | 4,2 |
| orienta | 10 | 0 | 14,6 | 10 | 0 | 12,4 | 10 | 0 | 8,9 |
| michael_page | 0 | 0 | 0,8 | 0 | 0 | 4,5 | 0 | 0 | 1,7 |
| gazzetta_ufficiale | 0 | 0 | 0,4 | 0 | 0 | 2,6 | 0 | 0 | 1,8 |
| concorsi_it | 2 | 0 | 4,2 | 1 | 1 | 6,2 | 1 | 1 | 3,7 |
| concorsando | 0 | 0 | 4,2 | 0 | 0 | 4,7 | 0 | 0 | 1,9 |
| job_in_tourism | 1 | 18 | 25,2 | 19 | 1 | 17,8 | 20 | 0 | 15,3 |
| artribune | 13 | 4 | 26,4 | 16 | 1 | 21,6 | 0 | 0 | 2,6 |
| exibart | 9 | 1 | 13,7 | 8 | 1 | 17,5 | 0 | 0 | 2,7 |
| cronoshare | 9 | 0 | 7,0 | 10 | 0 | 20,1 | 10 | 0 | 8,1 |

| Misura | NuExtract | Haiku | Sonnet | DeepSeek |
|---|---|---|---|---|
| Annunci trovati | **94** | **103** | **67** | non provato |
| Voci restituite dal modello | 166 | 115 | 69 | |
| Scartate dalla verifica di fedeltà | 29 (17%) | 11 (10%) | 1 (1%) | |
| Pagine con almeno un annuncio | 10 su 20 | 11 su 20 | 8 su 20 | |
| Secondi per pagina, media su 20 | 25,9 | 10,4 | 4,8 | |
| Secondi per pagina con annunci, media | 50,5 | 15,0 | 8,3 | |
| Pagina più lenta | 201,5 s (2 finestre) | 24,7 s | 16,2 s | |
| Chiamate (finestre) | 26 (25) | 20 (20) | 20 (20) | |
| Token in ingresso / in uscita | 87.982 / 28.976 | 93.736 / 42.783 | 93.285 / 10.643 | |
| Costo equivalente API | 0 € | 0,03 € | 0,26 € | |

**Regola «meno della metà»: non scatta contro nessun modello cloud provato.** NuExtract trova 94 annunci, cioè il
91% di Haiku (103) e il 140% di Sonnet (67); la metà sarebbe 52 e 34. Contro DeepSeek resta da verificare.

**Cosa dicono i numeri**
- **NuExtract di oggi è uguale a E4** sulle stesse pagine (94 contro 95). La prima pagina è più lenta (201 s contro
  108): probabilmente perché il modello si è caricato dopo l'aggiornamento di Ollama.
- **Il numero di annunci non dice la qualità.** Sonnet è il più severo: su artribune, exibart e volabo restituisce 0,
  perché sono articoli, bandi per artisti o bandi per enti, non offerte di lavoro (vedi le note di E4). Haiku e
  NuExtract le prendono. Tolte queste tre pagine restano NuExtract 72, Haiku 71 e Sonnet 67: sulle pagine di offerte
  vere i tre si equivalgono.
- **Dove vince NuExtract:** le pagine lunghe, grazie alle finestre oltre i primi 12.000 caratteri: maw 20 contro 0 e 2,
  trovolavoro 8 contro 3 e 3.
- **Dove perde NuExtract:** job_in_tourism (1 contro 19 e 20: 18 voci su 19 scartate dalla verifica) e scambieuropei
  (0 contro 7 e 1, offerte scritte in paragrafi). Il cloud è 2–5 volte più veloce per pagina.

**Raccomandazione: NuExtract predefinito per l'Estrattore, sì.** Il motivo: trova quanto il cloud sulle pagine di
offerte vere, legge meglio le pagine lunghe, costa 0 €, non consuma l'abbonamento e nessun testo esce dal PC. Il
prezzo è il tempo di GPU, circa 50 s per pagina con annunci contro 8–15 s. Restano da fare due cose:
(1) i siti come job_in_tourism, dove la verifica di fedeltà scarta quasi tutto, vanno letti con il cloud o con una
ricetta; (2) chi ha una chiave cloud ha in Haiku la riserva migliore: circa 0,0014 € a pagina e il numero di annunci più
alto, con poche voci scartate, ma sulle pagine lunghe perde annunci (maw 0). La scelta finale resta all'utente, come dice lo spec (§5).
