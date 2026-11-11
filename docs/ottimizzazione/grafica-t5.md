# Grafica dal vivo T5 — voci fatte e rimandate (11/11/2026)

Voci da `analisi-2026-11-11.md` §G. Verifica con `SCRIPT=scatti.mjs scripts/misure.sh` (schermate e conteggio degli
scorrimenti orizzontali a 390, 768, 1024, 1366 px) e con `frontend/tests/grafica-t5.spec.ts`.

## Fatte
| Voce | Correzione |
|---|---|
| G1, G5 | Preferenze e Aziende in errore: riquadro con causa e «Riprova» |
| G2, G11, G12 | Riga dell'annuncio: sotto xl importo e stato nella seconda riga; badge di stato comune (`StatusBadge`) |
| G3, G4, G22 | `DataTable` con `listBelow` e clic sulla riga; Contatti e Candidature come elenco sotto 1280 px; Obblighi e Aziende a blocchi sotto md con intestazioni comuni |
| G7 | Un solo nuovo tentativo: l'errore compare in circa 1 s, non dopo 8 |
| G9 | Contatto già presente: «Esiste già: nome» con «Apri» |
| G13 | Filtro e annuncio aperto nell'URL (`filtro`, `annuncio`) |
| G14, G35 | «Salta al contenuto» come primo Tab; un solo `<main>` |
| G16 | Appunti chiusi con Esc |
| G17 | Dettaglio della candidatura con titolo, azienda e stato visibili |
| G20 | Date del profilo in italiano («apr 2018 – giu 2026») |
| G24 | «Scaduta da N giorni» nelle scadenze; avviso per la convocazione nel passato |
| G26, G27 | Già risolte in T4 (`staleTime`, riletture solo durante le attività, grafico SVG) |
| G29 | Preferenze allineate a sinistra come le altre pagine |
| Rifinitura | Scheletri dopo 200 ms per almeno 400; passaggi di pagina; regole nella guida di stile |

## Rimandate (motivo)
| Voce | Motivo |
|---|---|
| G6, G8 | Gli scheletri esistono già (`PageLoading`, `LoadingRows`); il falso stato vuoto del Profilo con API lente va rivisto pagina per pagina: tappa a parte |
| G10 | Il cassetto dei contatti va portato al salvataggio automatico come le Preferenze (`usePrefsDraft`): cambio di flusso, non di stile |
| G15 | La restituzione del fuoco va verificata finestra per finestra con un test di tastiera dedicato |
| G18 | Nell'app reale (stessa origine) il server spento dà un errore di rete e la barra passa a «Senza connessione»; il caso del rapporto nasceva dal proxy dell'ambiente di prova |
| G19, G21, G23, G28, G30–G34 | Ritocchi di gerarchia e coerenza visiva senza difetti funzionali: si fanno con un giro di schermate dedicato |
