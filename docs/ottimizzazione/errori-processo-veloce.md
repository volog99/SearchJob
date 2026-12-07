# Errori processo-veloce: git senza identità

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| PV-1 | Un test lanciava `git merge` con `subprocess.run` senza l'identità di prova: in locale (Windows, git con identità globale) passava, in CI (Linux senza identità) l'unione non si faceva e il commit dopo falliva (#228, job «Documenti» rosso) | Banale | Processo veloce | Ogni comando git di un test passa dall'helper `tests.updates.gitrepo.git` o da `IDENTITY`; la prova locale dei test con git si fa con `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null`. [scritta: nessun controllo automatico, serve l'attenzione di chi scrive il test] |
