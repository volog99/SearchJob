# Prove R9b: Impostazioni a dieci sezioni, Valutazione, Registro, invii al cloud, testo grande, mini-barre

## Come sono fatte
Schermate 1366×768 a scala 1:1, tema scuro, movimento ridotto, Ollama spento durante le prove (06/12/2026; era acceso e non
generava: `ollama ps` vuoto; alla fine riacceso e `ollama list` controllato). **Prima** = `main` (interfaccia dalla
cartella principale, porta 5175, con un secondo backend di prova sulla 8011 perché il CORS ammette un'origine sola),
**dopo** = questo ramo (porta 5174, backend 8010), **prototipo** = `docs/design/prototipo/index.html` costruito con
`build.py`. DB nuovo, profilo finto «Marco Gualandi» con 14 annunci su 7 giorni e 3 invii al cloud finti. Il prototipo ha
dati diversi: si confronta la disposizione. Immagini in `R9b/`.

## Tabella
| Parte | Prima | Dopo | Prototipo | Differenze corrette o motivate |
| --- | --- | --- | --- | --- |
| Pannello: mini-barre | ![](R9b/pannello-prima.png) | ![](R9b/pannello-dopo.png) | ![](R9b/pannello-proto.png) | **Corrette:** tre riquadri con le barre degli ultimi 7 giorni (6 px, ultima in risalto). **Motivate:** il prototipo ha le barre in «Annunci nuovi oggi» e «Candidature inviate» (gradini settimanali); qui anche in «con voto 7 o più», con i giorni |
| Valutazione degli annunci | ![](R9b/valutazione-prima.png) | ![](R9b/valutazione-dopo.png) · [con il toast](R9b/valutazione-toast-dopo.png) | ![](R9b/valutazione-proto.png) | **Corrette:** riquadro «Ultima modifica» con Annulla e Registro, soglia con dieci voti e «lo raggiungono N», criteri a quattro livelli con i punti, gruppi «A favore / Contro / Tetto», affidabilità, filtro anti-truffa, prefiltro sul PC. **Motivate:** il menu delle sezioni è ora una colonna a sinistra come nel prototipo (immagini rifatte il 06/12/2026); il tondino con il numero c è solo per le chiavi AI rifiutate, perché per le fonti in errore non c è ancora un dato |
| Registro delle modifiche | — | ![](R9b/registro-dopo.png) | ![](R9b/registro-proto.png) | **Corrette:** filtro per sezione, tabella Quando · Voce · Prima → dopo · Chi · Azioni, Annulla / Bloccata, esporta e importa. **Motivate:** la voce porta il nome della sezione sotto, non in una colonna |
| Sicurezza e privacy | ![](R9b/sicurezza-prima.png) | ![](R9b/sicurezza-dopo.png) | ![](R9b/sicurezza-proto.png) | **Corrette:** «Cosa esce dal PC» con il registro degli invii. **Non fatte:** Accessi, Documenti d'identità, zona pericolosa, «Chiudi da sola dopo» |
| Generale: leggibilità | ![](R9b/generale-prima.png) | ![](R9b/generale-dopo.png) · [Grande](R9b/generale-testo-grande-dopo.png) | ![](R9b/generale-proto.png) | **Corrette:** «Dimensione del testo» a tre scelte e interruttore delle scorciatoie. **Motivate:** ingrandisce la pagina, non la ridispone |

## Sicurezza: che cosa si è provato
- Traceback di uvicorn su stderr senza chiavi (nemmeno senza prefisso): `test_logs.py::test_console_handlers_of_uvicorn_never_print_a_key`; mutazione provata con `scripts/mutate.sh` (tolta la chiamata a `scrub_console_handlers`): il test fallisce.
- Secondo canarino senza prefisso (tipo Brave o Mistral), mai letto dal processo fino alla prima lettura: `test_keytier.py` (2 test nuovi): assente da registro, `AiCall`, `AllModelsFailed`.
- Registro degli invii: mai il testo, mai profili di altri utenti (`test_cloud_log.py`).
- Importazione delle impostazioni: nessun campo interno, ogni valore con i controlli del salvataggio (`test_changes.py`).
- Password nel livello chiuso: invariato (`test_passwords_stay_in_the_closed_tier`).
