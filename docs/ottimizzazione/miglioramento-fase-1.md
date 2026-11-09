# Piano di miglioramento — Fase 1 (selezione rapida), 9/11/2026

## Consumo per task
| Task | Chi | Token subagente | Chiamate | Tentativi ripetuti |
|------|-----|-----------------|----------|--------------------|
| Registro dei cataloghi, API, «Cerca con il sistema», CatalogPicker in preferenze, provider, email e portali | agente | 153k | 234 | suite instabile per un secondo pytest nello stesso worktree; profili finti rimasti nel DB |
| Revisione indipendente del diff | revisore | 107k | 23 | — |
| Correzioni della revisione (6 difetti), integrazione, test | sessione principale | — | ~45 | comandi composti (heredoc, pipe con redirezione) respinti dalla guardia del worktree |

## Sprechi trovati e ottimizzazioni applicate
- Due pytest in parallelo sullo stesso DB di test (agente e sessione principale) producono fallimenti
  finti in test non toccati: la suite completa la lancia uno solo, in background, a lavoro fermo.
- `bun run lint` ha di nuovo riscritto 160 file solo nei fine riga: si aggiungono all'indice i file con
  modifiche reali (`git diff --numstat`) e poi `git restore frontend` riporta gli altri dall'indice, senza
  riscrivere nulla a mano.
- La revisione ha trovato 6 difetti reali (settore del catalogo mai riconosciuto negli annunci, corsa sul
  tetto mensile, YAML salvato a metà, registro letto vuoto all'avvio, server email perso se l'indirizzo
  arriva prima dei preset, inizio mese in UTC): tutti corretti con test.
