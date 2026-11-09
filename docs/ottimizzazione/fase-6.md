# Fase 6 — Contatti e Appunti: consumo e ottimizzazioni

Piano: `docs/superpowers/plans/2026-11-09-fase-6-appunti-contatti.md`. 13 task in 5 milestone, esecuzione
diretta e una revisione finale indipendente. PR #45–#48 e la PR finale.

## Consumo
- Finestra misurata con `scripts/token_audit.py`: circa 250k token e 350 chiamate dalla ripresa della
  sessione. Comprende anche la chiusura della Fase 5; nessun subagente durante le task.
- Revisione finale: 1 revisore opus, circa 209k token e 41 chiamate, 8,5 minuti.
- Esito: 1 Critical, 6 Important e 8 Minor. Critical e Important sono corretti in un solo passaggio,
  RED→GREEN; i Minor sono rinviati.
- Dove sono andati i token:
  - letture di codice: circa 53k in 140 letture (379 token l'una);
  - codice nuovo scritto con heredoc: circa 39k;
  - notifiche delle PR: circa 25k.

## Sprechi trovati
- **Notifiche delle PR (circa 25k).** Ogni PR unita subito produce 3 notifiche da circa 4k token
  l'una, che vanno lette ma non richiedono lavoro.
  - Rimedio: meno PR intermedie quando le milestone sono piccole.
  - Possibile regola futura: unire due milestone piccole in una PR.
- **`check.sh` senza `quick.sh` prima.** Si è fermato sul lint degli import, perdendo un giro.
  - Rimedio: `ruff check --fix` prima del commit.
- **Sostituzioni Python fallite** perché il formatter aveva già cambiato il file (`assert old in s`):
  due giri persi. La regola esiste già («rileggi solo le righe da cambiare dopo ruff/biome»): applicarla.
- **E2E verdi ma non affidabili.** Lo stato «Salvato» compariva prima del vero salvataggio (regole 62–64).
  - Diagnosi fatta con il log del backend E2E (`/tmp/searchjob-e2e-api.log`): nessun PUT registrato.

- **E2E dei contatti fallito nel controllo finale.** Cercava «Mario Finto», ma le esecuzioni precedenti
  avevano lasciato molti contatti con lo stesso nome nel database di sviluppo. In più il blocco esteso al
  dominio avrebbe bloccato `ditta-finta.it` per le esecuzioni successive.
  - Rimedio: nome e dominio unici per ogni esecuzione, e a fine test il contatto si riattiva e si cancella
    (regola già nota: gli E2E rimuovono i dati che creano).

## Ottimizzazioni applicate
- Regole 62–64 in `errori.md`.
- Revisione finale con un solo revisore: il diff utile era di 194 KB, cioè il pacchetto di 618 KB senza
  client generato e lockfile.
- Mutazioni (`scripts/mutate.sh`) su ogni protezione:
  - proprietà;
  - blocco;
  - giorno italiano;
  - conflitto;
  - doppio clic;
  - salvataggio in corso.
