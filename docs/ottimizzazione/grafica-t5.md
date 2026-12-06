# Grafica dal vivo T5 — voci fatte e rimandate (11/11/2026)

Voci da l'analisi del 11/11/2026 §G (file tolto nella pulizia, vedi la storia di git). Verifica con `SCRIPT=scatti.mjs scripts/misure.sh` (schermate e conteggio degli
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

## Voci rimandate, chiuse il 12/11/2026
Verificate con `frontend/tests/grafica-rimandate.spec.ts` (ogni test rosso prima della correzione, salvo dove detto).

| Voce | Correzione |
|---|---|
| G6 | Contatti del Profilo: scheletro finché i dati non arrivano, niente avviso e «Salva» a vuoto |
| G8 | Già a posto (scheletri di Pannello e Annunci): resta un test di guardia |
| G10 | Scheda contatto: Esc o clic fuori con modifiche non salvate chiedono conferma |
| G15 | Il fuoco torna a chi ha aperto la finestra (`hooks/useFocusReturn.ts`): aggiungi contatto, scheda contatto, palette |
| G18 | Già a posto nell'app reale: con il server irraggiungibile la barra dice «Senza connessione»; test di guardia |
| G19 | Un solo primario per pagina (Profilo, CV, Obblighi); `data-variant` sui pulsanti per contarli nei test |
| G21 | Anteprima del CV larga a 1366 px (pannello ATS sotto fino a 1536) e avviso per il CV quasi vuoto |
| G23 | Filtri segmentati uguali (Annunci, Contatti, Pannello: «pillola su superficie 3» come dice lo spec); viste con linguette sottolineate (Aziende, Collegamenti) |
| G25 | Email controllata sul campo all'uscita, «Salva» bloccato finché non è valida |
| G28 | Non riprodotta (select e campi hanno la stessa misura); test di guardia |
| G30 | Sostegni degli Obblighi con salvataggio automatico e indicatore |
| G31 | «Salva account» largo quanto il testo |
| G32 | Niente «0 inviate» in caricamento; «Nessun risultato per …» nella ricerca dei contatti |
| G33 | Tre numeri del Pannello compatti sul telefono (e l'Andamento non allarga più la pagina) |
| G34 | Contatti: titolo della finestra uguale al pulsante, avviso anche alla creazione |
