## Cosa cambia
- In CI (solo non-Windows) `trace: 'retain-on-failure'`; in locale e su Windows resta `off`.
- L'artifact dei test falliti (già presente, `upload-artifact@v4`, 7 giorni) include anche `frontend/blob-report/`.
- `.gitignore`: `.playwright-mcp/`. `instabili.md`: come scaricare la traccia (`gh run download`).

## Deviazioni
La richiesta era la traccia in tutta la CI, ma la config documenta (errore 424) che su Windows la traccia ha fatto fallire 4 giri su 6: quindi esclusa su Windows. Il passo `if: failure()` esisteva già.

## Errori nuovi
Nessuno. Riga di registro: «Tracce E2E in CI su Linux, artefatti con report».

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_012PjeEAsHhNYcx4xzbyMRCJ
