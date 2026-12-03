# Retrospettiva — tappe T6–T17 e stabilità (03/12/2026)

Blocco: stabilizzazione S5–S6 (#13–#16, #21, #24, #25, #28), tappe T6–T17 del piano «Otto funzioni»
(#17–#20, #22, #23, #26, #27, #29, #30, #32, #33) e stabilità (#31, #34). Misure di tempo e CI in
[`velocita-sviluppo.md`](velocita-sviluppo.md), colonna «Tappe T6–T17 e stabilità».

## Consumo
- **Regia** (`py -3 -I scripts/token_audit.py <sessione>.jsonl`, sessione `dce8df2c`): ~804k token in 432 chiamate.
  Le voci più grandi: promemoria di sistema 40,2 % (323k), testo dell'utente 18,8 % (151k), testo di sistema
  9,1 % (73k), incarichi ai subagent 6,6 % (53k), ragionamento 5,2 %, messaggi ai subagent 3,9 %.
- **Subagent** (lo script legge un file solo; somma dei campi `usage` dei 46 trascritti in `subagents/`, questo
  compreso fino alla misura): 3812 chiamate, 2,29 M token di uscita, 420 M letti dalla cache, 7,9 M scritti in cache.
- **Per tappa:** non misurato (i trascritti dei subagent non sono legati alla tappa nello script).

## Sprechi principali
1. **Conflitti dopo ogni unione.** Ogni tappa aggiungeva righe in fondo a `errori.md` e al registro del piano:
   dopo ogni unione le altre PR andavano in conflitto, si riallineavano e rifacevano la CI. Numeri: 63 commit di
   unione di `main` nei rami delle 18 PR; 59 degli 85 giri di CI (69 %) sono partiti su uno di questi commit
   (44 verdi, 9 rossi, 6 annullati); 3 commit solo per rinumerare voci di `errori.md` (T6, T9, T12) nonostante
   le fasce riservate. Quanti giri fossero evitabili non è misurato.
2. **Riallineamento non necessario.** Una PR già CLEAN e verde è stata riallineata a `main` e ha rifatto la CI
   (dato della regia; la PR non è ricavabile dai dati di GitHub).

## Cosa ha funzionato
- **Revisione indipendente del diff**, avviata in parallelo alla CI: tre difetti veri fermati prima dell'unione.
  T14: fedeltà debole sui testi per LinkedIn e licenza ESCO mancante; T11: SSRF sul `next` di Manatal ed eccezioni
  non gestite; #34: email e telefono in chiaro nella query del link.
- **Test di guardia provati con `mutate.sh`:** nella #34 16 mutazioni, tutte rilevate.
- **Parallelo per corsie:** 18 PR unite in poco più di 5 ore, 12 tappe comprese; rossi scesi a 16 su 75 giri finiti.

## Cambiato subito
Regole in `processo-di-lavoro.md` §4: revisione avviata appena la PR è aperta; PR CLEAN con 8 su 8 unita senza
riallineare; riallineamento di una PR alla volta. Contro i conflitti (file di errori per tappa) c'è una proposta
in [`../proposte/2026-12-03-dopo-otto-funzioni.md`](../proposte/2026-12-03-dopo-otto-funzioni.md), non ancora approvata.
