# R9d PR1 (F58 + F57): lista del critico, scritta prima del lavoro (06/12/2026)

Fonti: ricerca R9d §1 e §2, prototipo `index.src.html` righe 1862, 1953-1964 (`srcRow`, `srcTable`), spec variante F (F57, F58), CRITICA-AGENTI C39, C117, scelta 7 e 12.
Tocca R9c/R9b? Legenda: **R9c** = Fonti/Collegamenti/`api/routes/sources.py`; **R9b** = Impostazioni.

## F58 Fonti remote spiegate
- Riga «Lavoro da remoto» (esiste): sotto il nome, testo esatto del prototipo con i numeri veri:
  «Negli ultimi 7 giorni N annunci letti, M adatti: A lavori al computer (c1, c2, c3) lontani dalle tue mansioni di <mansione>, B solo per chi vive negli USA, C con 6 ore di fuso o più. Restano accese: poche richieste, e se cambi mansioni non perdi niente.»
- Una voce per motivo, **solo se il numero è > 0**; zero scartati: niente frase dei motivi. Nessun annuncio letto: «Negli ultimi 7 giorni nessun annuncio letto.» Nessuna mansione nel profilo: «lontani dalle tue mansioni» senza «di …» (profilo vuoto non rompe nulla).
- Motivi: ruolo (`wanted`), zona (`europe_ok`, testo «solo per chi vive negli USA» generalizzato in «solo per chi vive fuori dall'Europa» se il luogo non è gli USA), lingua (`mostly_german`).
- **Fuso: è nel prototipo, quindi entra, ma solo dove l'API dà un fuso** (verificare per ogni adattatore con la risposta registrata: oggi nessun adattatore lo legge). Dove il dato manca, quel motivo non si conta e non compare. Niente stima inventata dal testo. Se nessuna delle 7 fonti lo espone, il motivo resta fuori dal codice e dal testo e si scrive il perché nella PR (decisione di Carlo: niente a metà).
- Categorie del ruolo: le 3 più frequenti da ESCO (`occupation.py`), senza AI.
- Conteggio: in `Source.config["discards"]`, un dizionario per giorno (ruolo/zona/lingua/fuso/letti/adatti), ritagliato a 7 giorni; variabili locali nel giro, assegnate all'oggetto a fine giro (regola 10); niente migrazione.
- Clic: «Mostra / Nascondi» già presente (`aria-expanded`); nessun pulsante nuovo.
- API: campo `discards` (somma a 7 giorni) nella risposta delle fonti; client OpenAPI rigenerato.

## F57 Indeed, eccezione dichiarata (decisione di Carlo: A+B)
- Riga Indeed, se l'eccezione è accesa: badge «Eccezione» (arancio) accanto al nome; riga sotto, testo esatto: «I suoi termini vietano la lettura automatica: eccezione accettata da te il <data>. Rischio: il sito può bloccare le letture. La candidatura rapida è un'altra eccezione, in Candidature.» + pulsante «Spegni». «Spegni» = fonte disattiva, la data resta.
- Onestà: l'etichetta dice rischio di blocco, mai «permesso».
- Accettare: finestra di conferma che nomina il rischio e la data; la data va in `Source.config["exception"]={accepted_at,text_version}` (+ audit già esistente). **Può accettare anche un utente non admin**, se la chiave c'è.
- Strada predefinita A: guida in 3 passi per gli avvisi email (testo e riga del prototipo, «Come si attiva / Nascondi») letti da `email_alert`; ripiego B: «Aggiungi annuncio» incollando testo o link a mano. Test: un link a un portale vietato incollato a mano non scarica la pagina (`never_read`).
- **Difetto, test rosso prima:** spegnendo `blocked_list` si sbloccano TUTTI i portali (`webpolicy.never_read` riga 67, `limits.blocked_domains`). Il test dimostra che LinkedIn resta vietato con l'eccezione solo di Indeed; poi lo sblocco vale per i domini delle fonti con eccezione accettata.
- **La fonte JobSpy non si tocca** (logica, chiave, richieste). Unico punto di contatto: il controllo `blocked_list` a `indeed.py:149`; va tolto/sostituito dall'eccezione solo se Carlo conferma, altrimenti resta e l'eccezione si somma. Da decidere prima di partire.

## Criteri di unione
1. Almeno 9/10 su grafica rispetto al prototipo (screenshot affiancati, stessi token di `preciso.css`), profondità (stati vuoto/zero/errore, utente non admin, profilo vuoto) e comodità (zero clic in più del prototipo).
2. Nessun commento o docstring nuovo oltre il minimo.
3. Nessun pulsante morto: ogni pulsante fa qualcosa, con test.
4. Test di contratto delle fonti senza nessuna chiamata vera (risposte registrate, rete bloccata); `mypy.sh` e `e2e-schemi.sh` non peggiorano.

## File previsti
| File | R9c | R9b |
|---|---|---|
| `jobs/sources/remote_common.py` e i 7 adattatori remoti (conteggio motivi) | no | no |
| `jobs/search.py` (salvataggio a fine giro) | no | no |
| `jobs/webpolicy.py`, `jobs/limits.py` (sblocco per fonte) | no | no |
| `catalog/connector_setup.py` (data dell'accettazione) | no | no |
| `api/routes/sources.py` (campo `discards`, `exception`) | **SÌ** | no |
| `frontend/src/components/Sources/SourcesTab.tsx` o riga fonte (riga remoti, riga Indeed) | **SÌ** | no |
| `LimitsSection.tsx` (rapporto con «lista dei portali») | probabile | **sì** (Limiti sta in Impostazioni) |
| client OpenAPI rigenerato, test, `docs/roadmap.md` | conflitto banale | conflitto banale |

Avviso: R9c è in lavorazione sugli stessi file. Mitigazione: partire da `origin/main` aggiornato, `sources.py` solo con campi aggiunti, nessuna riga di R9c spostata; unire dopo R9c o rifare il merge di main prima della PR.

## Decisione del capo (06/12/2026, tramite Carlo) — prevale sulle voci sopra
Indeed: A + B + D. SearchJob deve poter leggere qualsiasi sito senza blocchi automatici; gli accordi con i siti li prende il capo.
1. JobSpy/Indeed (D) resta disponibile. Etichetta solo informativa: «contro i termini di Indeed, rischio di blocco». Si attiva con una scelta sola (interruttore), nessuna conferma a ogni uso.
2. robots.txt e termini del sito: informazione mostrata nella scheda della fonte, mai un blocco. `blocked_list` parte vuota e resta modificabile. «Spenta sblocca tutto» è il comportamento voluto: un test lo documenta (niente test rosso di correzione).
3. Ritmo delle richieste per sito, regolabile, con default prudente (protegge da blocchi di IP). CAPTCHA risolto dal capo nella finestra visibile. Nessuno strumento per aggirare sistemi anti-bot.
4. Restano intatte: `privacy.pseudonymize()` verso il cloud, documenti d'identità con conferma, invii veri solo con conferma.
5. La decisione va registrata in `docs/idee/quaderno.md` dentro questa PR.
