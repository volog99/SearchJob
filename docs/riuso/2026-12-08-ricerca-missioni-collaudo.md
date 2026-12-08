# Riuso per le «missioni» della finestra Collaudo (ricerca dell'08/12/2026)

Completa `2026-12-05-ricerca-finestra-collaudo.md`. Nel progetto ci sono già voci, giri, esiti e due colonne
(`backend/searchjob/collaudo/{schemas,store}.py`), il flusso dal vivo (`useCollaudoStream.ts`) e l'avanzamento
`progress()` (`frontend/src/components/Collaudo/model.ts`): la missione è solo una lista ordinata di id di voce.
«Uso»: (a) processo esterno, (b) idea riscritta, copia = codice portato nel progetto.

| Pezzo | Fonte (URL, percorso) | Licenza | Uso | Cosa fa risparmiare | Adattamento | Rischi |
|---|---|---|---|---|---|---|
| Stato di uno scenario = il peggiore dei suoi passi (ordinamento per gravità, si prende l'ultimo) | https://github.com/cucumber/query `javascript/src/Query.ts`, `findMostSevereTestStepResultBy`; enum in https://github.com/cucumber/messages | MIT (query, API GitHub); messages non verificata | (b), sono poche righe | La regola di aggregazione | Tabella di gravità sui nostri esiti | Da solo non dice «a metà»: serve anche n/m |
| Precedenza: un fallito vince, poi bloccato, poi «in corso»; passato solo se tutti passati | https://www.browserstack.com/docs/test-management/test-runs/add-a-result (letto) | proprietaria | (b) | Conferma dell'ordine | difetto > bloccata > attesa > in corso > ok; `saltata`/`tolta` fuori dal giudizio (scelta nostra) | Altri prodotti (QMetry, da risultati di ricerca) mettono bloccato prima di fallito |
| Il run ricorda quale testo del caso ha provato (percorso + commit al momento della scelta) | https://github.com/gitoza-io/gitoza ; https://dev.to/weiwen-weng/yaml-test-cases-in-git-what-rqualityassurance-actually-said-1kc5 | Apache-2.0 (API GitHub) | (b) | Prodotto più vicino: casi e run come file in git | Abbiamo già `hash_voci` sul giro; le missioni nuove compaiono senza cambiare gli esiti | Progetto piccolo (4 stelle); assegnazione dei tester non verificata |
| Scenario che richiama altri flussi per file (`runFlow`) | https://docs.maestro.dev/api-reference/commands/runflow ; https://github.com/mobile-dev-inc/Maestro | Apache-2.0 | (b) | Composizione per riferimento, senza ricopiare passi | `voci: [AVV-01, ...]`; niente missioni annidate | L'annidamento complica il calcolo: non serve |
| Struttura Feature/Scenario con tag | https://github.com/cucumber/gherkin | MIT | (b), solo i nomi | Campi: titolo, descrizione, passi, risultato atteso | Non usare il formato: duplicherebbe i passi di `voci.json` e chiederebbe un parser | - |
| Scheda checklist richiudibile con anello di avanzamento | https://21st.dev/@ephraimduncan/components/onboarding-01.md | MIT (dichiarata nella pagina; nessun repo indicato) | copia possibile, meglio (b) | Disposizione della scheda missione | shadcn già presente; togliere `@tabler/icons-react`, usare le icone del progetto | Codice non letto; provenienza da confermare prima di copiarlo |
| Stepper senza stile | https://github.com/damianricobelli/stepperize | MIT | scartato | Poco: la nostra lista non è un percorso obbligato | - | Sarebbe una dipendenza |
| Tour guidato | https://github.com/uixmat/onborda | nessuna licenza (API GitHub) | non usare | - | È un tour sull'interfaccia, non una checklist | Senza licenza non si copia |

## Proposta di file e calcolo
`docs/collaudo/missioni.yaml` (nuove missioni = nuove righe, lette con lo stesso schema chiuso delle voci):
`id`, `titolo`, `descrizione`, `atteso` (finale), `chi` (`carlo` | `capo` | `entrambi`), `voci` (id in ordine).
Stato per tester, dal peggiore: difetto, bloccata, attesa, in corso (almeno una fatta), da fare, ok.
Avanzamento = voci fatte (`isDone`) / voci; con `entrambi` due barre. Difetti e PR = quelli degli esiti delle sue voci.
Test di contratto: ogni id citato esiste in `voci.json`.
Limite: il risultato atteso **finale** non è provato dalla somma delle voci. Se deve contare, la missione ha
un'ultima voce di verifica in `voci.json` (non serve un secondo tipo di esito).

## Conclusioni
1. Il concetto esiste: scenari e suite con run e assegnatari sono nei gestori di test (Kiwi, TestLink, Qase); casi e run in git in Gitoza.
2. Non ho trovato un prodotto con «missioni» per due tester, legate a difetti e PR di un'app e dal vivo (ricerca breve, non esaustiva).
3. Conviene farlo dentro la finestra esistente: un file, una funzione di aggregazione, una scheda. Per uso personale basta.
4. Prendere solo idee: gravità massima (Cucumber), riferimento per id (Maestro), scheda con anello (shadcn). Nessuna dipendenza.
5. Non verificati: regole di Squash TM e Zephyr, TestPlanIt (licenza doppia secondo un indice, LICENSE non letto), Allure TestOps.
