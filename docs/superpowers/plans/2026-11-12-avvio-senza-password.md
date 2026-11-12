# Avvio senza password — piano

Spec: `docs/superpowers/specs/2026-11-12-avvio-senza-password-design.md`. Due tappe, una PR ciascuna, unite a `main`
con `quick.sh` e l'E2E verdi.

## T1. Accesso automatico e pagine nascoste
1. Impostazione `multi_user` (spenta) con migrazione; `get_current_user` senza token → utente unico se spenta.
2. `POST /login/auto` (token dell'utente unico, 404 se l'interruttore è acceso); registrazione, recupero e utenti 404
   da spenti.
3. Frontend: token automatico all'avvio, niente redirect a `/login`; rotte di accesso → Pannello; «Utenti», cambio
   password, «Elimina account» nascosti; interruttore in Impostazioni → Sicurezza.
4. Avviso più esplicito in `avvia.ps1` con `ACCESSO_RETE=true`.
5. Test backend ed E2E (avvio pulito → Pannello).

## T2. Cassaforte senza password e backup con la chiave
1. `core/keyguard.py`: protezione della chiave (DPAPI su Windows con `ctypes`, file 600 altrove) con un finto nei test.
2. Avvio: cassaforte aperta da sola con la chiave protetta; installazione nuova con chiave casuale.
3. Migrazione: master password chiesta una volta, poi chiave protetta; schermata della cassaforte aggiornata.
4. Backup con la chiave cifrata dalla password del backup; ripristino che la salva protetta.
5. Test backend (chiave, migrazione, backup su cartella nuova) ed E2E (avvio senza cassaforte).

## Fine
`check.sh`, documenti, errori nuovi in `errori.md`, skill se nasce una procedura.

## Registro
| Tappa | PR | Esito |
|---|---|---|
| T1 | #129 | unita; E2E 212 |
| T2 | #130 | unita; E2E 213, mypy 644 (base) |
| Fine | #131 | `check.sh` verde (backend 1925, E2E 213); errori 277–284: `e2e.sh` con `VITE_API_URL` di serie, falso salvataggio degli appunti corretto |
