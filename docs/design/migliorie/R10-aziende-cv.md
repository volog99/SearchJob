# R10(a) Aziende e CV: voci chiuse (07/12/2026)

Branch `r10-aziende-cv`, sopra `r10-aziende`, `r10-candidature` e `r9d-pr3`. Migrazione `0116` (una sola head, sopra la `0115`).
Le voci chiuse sono tolte da `rifinitura.md`. Niente immagini: le fa R10(b).

## Voce 22: panoramica per azienda
- Rotta `GET /profiles/{id}/companies/overview`: raggruppa per `normalize_name` annunci aperti (`JobMatch` non scartato,
  `Job.active`), candidature, contatti (`Contact.company_id` o `company_name`), ultimo contatto (massimo tra eventi dei
  contatti, `Outreach.sent_at` e candidature inviate) ed «Esclusa» (`CompanyBlock`). Un'azienda trovata e mai toccata
  non compare. Ogni riga porta anche le grafie viste (`aliases`): i link da Candidature e Contatti la cercano così.
- `POST /profiles/{id}/companies/ensure` (crea la riga di un'azienda che era solo un nome), `PUT /companies/{id}/notes`
  (colonna `Company.notes`), `DELETE /companies/{id}/block` («Riporta nelle ricerche»; già libera = va bene).
- Interfaccia: linguette Tutte, Con annunci aperti, Con candidature, Agenzie (poi Trova, Da inviare, A mano come prima),
  elenco a sinistra con «Ordine: ultimo contatto», scheda a destra (annunci, candidature, contatti, moduli online, note,
  «Escludi dalle ricerche»). `?c=` (id, nome normalizzato o grafia dell'annuncio) apre l'azienda giusta: dalle
  Candidature («Azienda»), dai Contatti («Azienda»), dalla lista «Da fare» (agenzie).
- Onestà: «Esclusa» vale per le candidature spontanee (è lì che `CompanyBlock` conta); la scheda lo dice.

## Voce 23: agenzie e mappe ATS
- Grep prima: la fonte `agency` (`jobs/sources/agency_jsonld.py`, `jobs/data/agencies.yaml`) e il canale «agenzia»
  (`applications/outside.py`) riguardano gli annunci e le candidature fatte fuori, non l'iscrizione: nessun riuso possibile.
- Tabella `agency_enrollment` (iscritto il, come, referente = `Contact`, ultima chiamata, richiamo ogni N giorni
  [14], missioni, note). `POST /profiles/{id}/agencies` (409 se già iscritto), `PATCH`, `DELETE`, `POST .../called`
  («Ho chiamato oggi»: sposta il richiamo e scrive una chiamata nella cronologia del referente).
- Il richiamo scaduto compare in «Da fare» e nel centro Avvisi (`kind="agenzia"`, giornata italiana).
- Mappe ATS: la scheda mostra il sistema riconosciuto dai link degli annunci (`detect_ats`), senza tabella nuova.
  Restano fuori l'elenco dei campi per sistema e Zucchetti (vedi `rifinitura.md`).

## CV inviato e copia congelata
- Colonne `Application.cv_snapshot` (percorso del file cifrato `cv_inviati/<id>/CV.pdf`) e `job_snapshot` (JSON).
  Salvate all'invio (email e modulo web), prima del commit; un secondo invio non le riscrive. Cancellate con il
  profilo e con l'utente (`cv_inviati` è tra le cartelle per candidatura di `profiles/delete.py` e della pulizia).
- `GET /applications/{id}/cv` (PDF, 404 se non salvato, 409 a cassaforte chiusa) e «Apri il CV inviato» solo se
  `has_cv`. `GET .../posting` legge la copia congelata (`frozen`) e la pagina lo dice.

## Contatti
- Pulsante «Modifica»: i 7 campi si aprono solo da lì («Annulla le modifiche» li richiude). Il riepilogo resta sopra.
- La scheda con campi non salvati resta quella mostrata anche se un filtro toglie il contatto dall'elenco; un'altra
  riga chiede «Esci senza salvare».

## Agenda e candidature
- Campo «Durata (minuti)» nel modulo del colloquio (5-600, vuota = non nota). `prep_ready` in `AgendaItem`:
  «Rileggi la scheda del colloquio» e «scheda pronta» al posto di «Prepara il colloquio».
- La bozza del sollecito sta sotto «Gestisci la candidatura»; prova a 1366x768 con bozza e sollecito fermato.

## Impara un sito
- Voce 20: una voce per fonte nella campanella («Fonti e chiavi»), sparisce alla risposta.
- Colonna «Contratto»: non prevista (motivo nello spec, F56).
- `fullAddress` toglie la punteggiatura finale; «Correggi a mano» ha l'avviso «Da esperto».

## Giro 1 delle correzioni (07/12/2026)
- Aziende sotto 1360 px: la scheda si apre in un pannello (come in Contatti). Le righe di annunci, candidature e
  contatti sono link interi con freccia; le candidature mostrano lo stato a parole (`eventLog.ts`) in un badge.
- Tolta la frase «li compilo da solo»: dice solo che il modulo si legge pagina per pagina.
- «Reputazione»: tre link (Indeed, Glassdoor, Google Maps) alla ricerca «azienda recensioni»; nessun backend, il nome
  esce solo al clic.
- Agenzia: referente con il `Select` del progetto, pulsante «Scrivi a <referente>» (con l'email del contatto). Le date
  restano il campo `Input type="date"` del progetto (lo usano Contatti, Promemoria, Colloquio): non c'è un altro
  componente data. Manca l'annulla di «Ho chiamato oggi».
- «Copia» dei contatti: toast di esito, anche in errore. «Azienda» è sempre un link; se la pagina non trova l'azienda
  lo dice, senza mostrarne un'altra. «Durata» spiega il limite 5-600.
- Invio: la copia del CV si salva dopo il commit di «inviata»; se fallisce l'invio resta valido (un solo invio).

## Non fatto
Vedi `rifinitura.md`: elenco campi per sistema ATS e Zucchetti, «Candidatura spontanea» dalla scheda azienda, import del
CSV LinkedIn. Restano anche l'annulla di «Ho chiamato oggi», il punto «live» dell'Agenda e l'ordine condiviso tra
linguette. Immagini e misura a pixel: R10(b).
