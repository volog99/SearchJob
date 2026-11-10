# Piano di miglioramento — Fase 5 (robustezza dell'interfaccia), 9/11/2026

## Consumo per task
| Task | Chi | Token subagente | Chiamate | Tentativi ripetuti |
|------|-----|-----------------|----------|--------------------|
| Stati di caricamento e «nessun profilo», 401/403, errori senza toast doppi, E2E di robustezza | agente | 142k | 113 | — |
| Revisione indipendente del diff | revisore | 94k | 24 | — |
| Correzioni della revisione (utente disattivato → 401, sottotitolo Utenti), rebase su Fase 1, Preferenze | sessione principale | — | ~15 | — |

## Sprechi trovati e ottimizzazioni applicate
- La Fase 5 è stata sviluppata in parallelo alla Fase 1 su file diversi: rebase senza conflitti. Prima del
  rebase basta `comm -12` tra i file cambiati dalle due fasi per sapere se ci saranno conflitti.
- La revisione ha trovato un utente disattivato che restava dentro con 403 invece di uscire (corretto con test)
  e un sottotitolo diverso da quello atteso dall'E2E.
- Le pagine nate in un'altra fase (Preferenze, Fase 1) vanno allineate alle regole della fase che arriva dopo
  (regola 94) al momento del rebase.
