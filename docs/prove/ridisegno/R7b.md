# Prove R7b: primo avvio in 4 passi, lettura animata, attestati, «inserito a mano»

## Come sono fatte
Schermate 1366×768 a scala 1:1, tema scuro, movimento ridotto (le animazioni finiscono subito: la lettura è già tutta
accesa), Ollama spento (06/12/2026, da riaccendere), solo dati finti («Marco Gualandi»). **Dopo** = questo ramo
(interfaccia compilata servita dal suo backend, DB nuovo, porta 8041). **Prima** = `main` (Vite di sviluppo sul suo
`frontend`, stesso backend). **Prototipo** = `docs/design/prototipo/index.html` costruito con `build.py`, aperto con
`gDemo("onb")` / `gOnb(n)` (primo avvio) e `upOpen("cert")` (lettura del documento). Il prototipo ha i suoi dati: si
confronta la disposizione, non i valori. Immagini in `R7b/`. Il «prima» del primo avvio è la schermata «dopo» di R7
(`R7/primo-avvio-dopo.png`): è `main` così com'era, e il giro iniziale non si ripete su un database già usato.

## Tabella
| Parte | Prima | Dopo | Prototipo | Differenze corrette o motivate |
| --- | --- | --- | --- | --- |
| Primo avvio, passo 1 (CV) | ![](R7b/primo-avvio-prima.png) (si cominciava dall'AI) | ![](R7b/primo-avvio-cv-dopo.png) poi ![](R7b/primo-avvio-cv-letto-dopo.png) | ![](R7b/primo-avvio-1-proto.png) | **Corrette:** il CV è il primo passo e si legge sul PC, senza AI («Letto sul tuo PC, senza AI: nome, email, telefono, patente B»). **Motivate:** il prototipo ha un testo introduttivo e una zona di rilascio più grandi, qui c'è la zona che l'app usa già nel Profilo; senza AI si leggono solo nome, contatti e patenti (il prototipo promette anche «4 esperienze, 1 attestato»: non si promette ciò che non si legge) |
| Primo avvio, passo 2 (AI) | – | ![](R7b/primo-avvio-ai-dopo.png) | ![](R7b/primo-avvio-2-proto.png) | Il consiglio dalla memoria del PC c'era già (R7); il pulsante «Salta» diventa «Continua senza AI». **Motivata:** le tre schede (chiave a consumo, Ollama, abbonamento) del prototipo sono di un'altra tappa; qui resta il modulo delle chiavi |
| Primo avvio, passo 3 (dati letti) | – | ![](R7b/primo-avvio-dati-dopo.png) | ![](R7b/primo-avvio-3-proto.png) | **Corrette:** i dati letti compaiono nel modulo, si correggono sul posto, «Giusto, continua» salva (nome del profilo e scheda). **Motivate:** il prototipo mostra per ogni voce «Giusto / Correggi» e anche esperienze e attestato; qui i tre campi sono già correggibili, esperienze e attestato non si leggono senza AI |
| Primo avvio, passo 4 (cosa cerchi) | invariato | invariato (ultimo passo, «Fine») | ![](R7b/primo-avvio-4-proto.png) | – |
| Primo avvio senza CV | – | provato nell'E2E `onboarding.spec.ts` («Lo faccio dopo»: modulo con i campi vuoti, niente si rompe) | – | nessuna schermata a parte: sono gli stessi campi, vuoti |
| Attestato, modulo | ![](R7b/attestato-modulo-prima.png) | ![](R7b/attestato-modulo-dopo.png) | (nel pannello «Certificazioni» di ![](R7b/lettura-animata-proto.png)) | **Corrette:** Durata, Esito e Numero accanto a Nome, Ente, Data e Scadenza, tutti facoltativi |
| Profilo, attestati e segno | ![](R7b/attestati-prima.png) | ![](R7b/attestati-inserito-a-mano-dopo.png) | – | **Corrette:** la riga dell'attestato porta durata, esito e numero; sotto, «inserito a mano: Ente» (solo il campo cambiato) con la matita. La riga mostra la data come scritta nella scheda (ISO): è il comportamento di sempre di quella riga, non toccato |
| Dati trovati, «Dove li metto?» | – | ![](R7b/dati-trovati-dopo.png) | (colonna «Dove li metto?» in `upOpen("gen")`) | **Motivata:** il titolo compare solo per i documenti che non sono CV, attestati, diplomi, patenti o corsi (e solo con proposte); qui l'attestato di prova è «Dati letti» |
| Lettura animata, durante | – | ![](R7b/lettura-durante-dopo.png) | ![](R7b/lettura-animata-proto.png) | **Corrette:** finestra «Dati trovati» già aperta mentre il documento si legge: pagina a sinistra, avanzamento a destra, nessun limite alla lettura dal backend. **Motivata:** la terza colonna («Conferma e aggiungi») compare a fine lettura sotto le proposte, non accanto |
| Lettura animata, fine | – | ![](R7b/lettura-animata-dopo.png) | idem | **Corrette:** pagina alta e leggibile, parole in verde dove il dato si legge davvero, «Verifica» sui dati non trovati scritti sulla pagina, «Accetta» e «Rifiuta» per dato, «Conferma e aggiungi» in fondo. I dati senza posto sulla pagina dicono «Non lo trovo scritto su questa pagina: controllalo sul documento» |

## Numeri
- **JS iniziale** (script e modulepreload di `index.html`, build di produzione): 594,7 KB in 25 file; R7 593,5 KB: +0,2 %,
  sotto il limite del 5 %. Misurato con uno script a parte (`scripts/misure.sh` vuole un `.env` che il worktree non ha).
- **Test** (06/12/2026, Ollama spento): backend `test_sheet.py`, `test_manual.py`, `test_proposals.py`, `test_quick_read.py`,
  `test_layout.py`, `test_documents_manage.py` 61 passati; `tests/profiles`, `tests/cv`, `tests/api` (a metà lavoro) 483 passati;
  `bun test tests/unit` 689 passati; biome e tsc puliti. E2E locali (porta 8031, build di questo ramo): `profile-r7b`,
  `onboarding`, `profile-manual`, `documents`, `profile`, `profile-r7` 25 passati su 25 (con il setup). Dopo il primo invio la CI ha dato rosso su due cose mie (errore R7b-6: il profilo provvisorio
  riusato per nome tra due E2E in parallelo, e la rotta `reading` che risponde 415 al test «nessun GET scrive»), corrette;
  prima ancora, al primo giro `profile-r7b` aveva 2 rossi miei (Annulla senza pulsante e nome del documento rinominato in archivio: errore R7b-1 e
  test corretto).
- **Mutazione:** la guardia sui campi dell'attestato (`scripts/mutate.sh`, ora anche in `scripts/mutazioni.py`) è rilevata.
- **Contrasto** (06/12/2026, `scripts/design/contrasto-pagina.mjs --only=/profilo`, tema scuro): 228 testi, 0 sotto il minimo, il più basso 6,94.
- **Come si fanno le schermate della lettura:** backend di prova con `START_WORKER=false` (il documento resta «caricato» e la finestra mostra la lettura in corso), poi si semina «analizzato» con le proposte e il polling le porta a video. «Prima» del primo avvio: `primo-avvio-prima.png` (R7); le altre schermate del vecchio giro non si riproducono su un database già usato.
