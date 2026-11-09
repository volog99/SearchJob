# Fase 4 — Assistente: consumo e ottimizzazioni

Esecuzione «Diretta» (executing-plans) di 16 task in 5 milestone, ognuna unita a `main` con il proprio
`check.sh` verde: PR #24 (chat), #25 (simulazione), #26 (connettori e plugin), #27 (modalità
sviluppatore), più la chiusura.

## Consumo (finestra di contesto della fase, misurato con `scripts/token_audit.py`)
| Voce | Token | Note |
|---|---|---|
| Totale finestra | ~239k | 309 chiamate |
| Codice nuovo scritto via heredoc (input Bash) | ~115k | inevitabile: è il codice della fase (circa 3.500 righe tra backend, frontend e test) |
| Lettura codice (uscite Bash) | ~51k | 133 letture, circa 380 token in media (outline e `sed -n` mirati) |
| Test e lint | ~7k | 101 esecuzioni, circa 72 token in media (`tail -1`, `grep` sugli esiti) |
| Notifiche delle PR | ~26k | il testo standard di `subscription.created` arriva a ogni PR |

## Sprechi trovati e ottimizzazioni
- **Notifiche delle PR (circa 10k token per PR):** 5 PR in questa fase. Per le fasi future: una PR per
  milestone resta (regola dell'utente «ogni task finita va unita»), ma i piani e le correzioni piccole
  vanno nella PR della milestone successiva invece che in una PR propria.
- **Esplorazione di un'API nuova (SDK MCP 2.3, Claude Agent SDK):** sonde mirate (`grep` delle firme,
  uno script di prova) prima di scrivere il codice. Sono costate circa 6 chiamate e hanno evitato
  riscritture: ad esempio `can_use_tool` non viene chiamato con `acceptEdits`, quindi il blocco va
  in un hook `PreToolUse`.
- **Test scritti male** (DB condiviso, mock fragile con regex): 3 tentativi in più. Regole n. 42 e n. 28
  rafforzate.
- **Prova reale via API:** ha trovato un difetto (messaggio d'errore AI senza limite) che nessun test
  copriva. Regola n. 41.
- **Nuovi script:** `scripts/client.sh` (rigenera lo schema e il client) e `scripts/avvio.sh` (avvio da
  sorgente con riavvio dopo «Applica»).

## Minori rinviati: tutti risolti
- **M5:** il risultato MCP si unisce parte per parte fermandosi al limite; gli eventi SSE oltre 2 MB
  vengono rifiutati.
- **M6:** connettori con lo stesso nome normalizzato ricevono un suffisso e non si sovrascrivono.
- **M9:** il riavvio dopo «Applica» aspetta che i task in corso finiscano, al massimo per 120 s.
- **Ripristino automatico:** se la versione applicata non parte, `scripts/avvio.sh` torna da solo al
  punto di ripristino (`devmode/rollback.py`).
- **E2E:** non lasciano più collegamenti duplicati nel DB di sviluppo.
