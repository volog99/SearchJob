# Avvio senza password — spec (12/11/2026)

**Stato:** completato il 12/11/2026 (PR #129 accesso automatico, #130 cassaforte senza password).

SearchJob è usato da una persona sola: all'avvio si apre direttamente il Pannello, pronto all'uso. Niente pagina di
accesso, niente registrazione, niente master password della cassaforte.

## 1. Scelte dell'utente (12/11/2026)
| Domanda | Scelta |
|---|---|
| Da dove vale l'ingresso automatico | **Da qualunque dispositivo** che raggiunga il server |
| Protezione della cassaforte | **Chiave legata all'account Windows** (DPAPI); su Linux/Mac file con permessi solo per l'utente |
| Pagine degli account (Utenti, cambio e recupero password, registrazione) | **Nascoste con un interruttore** («Più utenti e accesso con password», spento di serie) |
| Password del backup esportato | **Resta**: è l'unica password, protegge il file che esce dal PC |

Nota sul rischio: il server ascolta solo su `127.0.0.1` finché `ACCESSO_RETE` non è `true` in `.env`. Con
`ACCESSO_RETE=true` chiunque nella rete di casa vede tutti i dati senza password: l'avvio lo segnala già con un
avviso, che diventa più esplicito («chiunque nella rete vede i tuoi dati: nessuna password»).

## 2. Comportamento
- **Accesso.** Con l'interruttore spento ogni richiesta senza token vale come l'utente unico (il primo
  amministratore, `FIRST_SUPERUSER`). Il frontend non va mai su `/login`: all'avvio chiede un token automatico
  (`POST /login/auto`) e lo usa come oggi. Con l'interruttore acceso tutto torna come prima (login, registrazione
  secondo `allow_signup`, utenti).
- **Rotte nascoste.** `/login`, `/signup`, `/recover-password`, `/reset-password` portano al Pannello; «Utenti» sparisce
  dal menu; nelle Impostazioni spariscono cambio password ed «Elimina account»; il menu utente in basso mostra solo il
  nome. Le API restano ma rispondono 404 con l'interruttore spento (registrazione, recupero, utenti).
- **Cassaforte.**
  - Installazione nuova: la chiave nasce casuale (32 byte) e si salva protetta da DPAPI in `data/vault.key`
    (Windows) o in un file con permessi `600` (altri sistemi). All'avvio la cassaforte si apre da sola.
  - Installazione esistente (cassaforte con master password): al primo avvio dopo l'aggiornamento la schermata della
    cassaforte chiede la master password **una sola volta** («Ultima volta: poi non serve più»), salva la chiave
    protetta e da lì in poi si apre da sola. I dati già cifrati non cambiano (stessa chiave).
  - Se la chiave protetta non si legge (altro PC, altro account Windows): si torna alla schermata con la master
    password o il ripristino da backup. Nessun dato si perde.
- **Backup.** Il file esportato contiene anche la chiave della cassaforte, cifrata con la password del backup: si
  ripristina su un altro PC con quella password sola; al ripristino la chiave si salva protetta sul nuovo PC.
- **Campi vuoti.** Profilo senza nome, utente senza nome completo: nessun errore (regola del progetto).

## 3. Riuso (fase 2)
- DPAPI (`CryptProtectData`/`CryptUnprotectData` di `crypt32.dll`) con `ctypes` della libreria standard: schema noto e
  pubblico (es. documentazione Microsoft, esempi `ctypes` di Python); nessuna dipendenza nuova.
- Cifratura e derivazione della chiave: quelle di oggi (`core/vault.py`, `core/backup.py`).
- Rotte e guardie del frontend: `isLoggedIn`, `beforeLoad` del layout, `useAuth`.

## 4. Fuori ambito
- Cifrare il database intero; più utenti contemporanei; accesso da Internet.

## 5. Test
- Backend: richiesta senza token → utente unico (interruttore spento) e 401 (acceso); rotte di registrazione e
  recupero 404 da spente; chiave protetta scritta e riletta (DPAPI finto nei test, su Linux il file 600); migrazione
  della cassaforte esistente; backup con chiave e ripristino su «altro PC» (cartella nuova).
- E2E: avvio pulito senza token → Pannello senza schermate di accesso né cassaforte; `/login` porta al Pannello;
  «Utenti» assente dal menu; con l'interruttore acceso il login torna.

## 6. Livello delle chiavi (R9, decisione D, 06/12/2026)
- Le chiavi di fonti e AI (`key:*`, `api:*`, tranne i campi `password` e il vecchio `_json`, che contiene la password di
  Reddit) sono cifrate con `data/keys.key`, protetta come `vault.key`; il blocco della cassaforte non le chiude. Le
  password dei portali, della posta e dei documenti restano nella cassaforte vera.
- **Rischio residuo, dichiarato:** DPAPI senza entropia aggiuntiva lega `keys.key` all'utente Windows, non al
  programma: qualunque programma che gira come lo stesso utente la può leggere. Fuori da Windows vale solo il permesso 600.
  Il modello di minaccia è il PC personale; non protegge da un altro programma dello stesso utente.
- **Recupero:** se `keys.key` esiste ma non si legge (altro account o PC, password Windows reimpostata, file rovinato)
  l'app non crea una chiave nuova da sola (sovrascriverebbe la buona). Impostazioni › Intelligenza artificiale mostra
  il messaggio con «Reimposta le chiavi»: il file illeggibile resta da parte (`keys.key.illeggibile-<data>`), le
  chiavi si tolgono e si riaggiungono. `/vault/unlock` e `/vault/setup` non rispondono mai 500 per questo. Per cambiare PC
  si usa il backup (porta la chiave dentro l'archivio cifrato).
- **Ritorno alla versione precedente (R9b):** `python -m searchjob ritorno-chiavi` (da `backend/`, app spenta) riporta le
  chiavi al formato che la versione precedente legge, cifrate con la chiave della cassaforte. Serve la cassaforte aperta
  con la chiave protetta di questo account; altrimenti dice di aprirla dall'app e non tocca nulla. Prima si fa un backup.
- Il ripristino di un backup mette da parte le chiavi (`*.restore`) e le applica insieme al database, copiando le
  attuali in `data/backup/<data>_prima-del-ripristino`.
