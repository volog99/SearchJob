# Trasloco in `SearchJob-sviluppo`: checklist

Passo della tappa 7 del piano di pulizia (`docs/superpowers/plans/2026-12-06-pulizia.md`, spec
`docs/superpowers/specs/2026-12-06-pulizia-versione-personale.md` §2 «Due cartelle»). Lo fa **Carlo, a sessioni
ferme**; qui sta tutto ciò che serve, preparato prima. Il repo git attuale (`Desktop\SearchJob`) diventa
`Desktop\SearchJob-sviluppo`; `Desktop\SearchJob` torna a essere la copia generata da `scripts/versione-personale.sh`.

## Prima (sessioni attive, niente ancora spostato)
- [ ] Tappe 4b–5b del piano unite, nessuna PR aperta che tocchi `scripts/`, `.claude/` o `AGENTS.md` (`gh pr list`).
- [ ] `scripts/check.sh` ha `MAPPA_OPZIONI="--blocca"` (dopo R10 la mappa blocca) e `py -3 -I scripts/controlla_mappa.py --blocca` è verde.
- [ ] `main` locale = GitHub, nessun lavoro non salvato: `git status` pulito, `git stash list` vuoto.
- [ ] `scripts/trasloco-controllo.sh` lanciato **prima**: l'elenco dei percorsi assoluti da sistemare (hook, `.claude/`,
      script, `AGENTS.md`). Con `--tutto` anche `docs/` (piani e spec che citano percorsi: quasi sempre storia, si
      leggono e si lasciano). Si correggono in una PR a parte, con percorsi **relativi** o `$CLAUDE_PROJECT_DIR`,
      così valgono in entrambe le cartelle.
- [ ] Backup: copia di `Desktop\SearchJob\data\` (database, cassaforte `vault.key`, documenti) e di `.env` in una
      cartella fuori dal progetto. La copia generata non li tocca mai, ma il trasloco sì li sposta.
- [ ] Annotare i worktree aperti: `git worktree list` (ognuno ha un branch da ritrovare o da chiudere).

## A sessioni ferme
Nessun Claude Code, Codex, terminale, editor, `Avvia SearchJob.bat` o app aperti nella cartella (`Ferma SearchJob.bat`
prima di tutto; poi `tasklist | findstr -i "python bun ollama claude"` vuoto).
- [ ] Chiudere i worktree: `git worktree remove <percorso>` per ciascuno (branch già uniti o salvati con un push).
- [ ] Spostare la cartella: da `Desktop\SearchJob` a `Desktop\SearchJob-sviluppo` (rinomina in Esplora risorse o
      `Move-Item`). Se Windows dice «in uso», qualcosa è ancora aperto: trovarlo, non forzare.
- [ ] Dentro la cartella nuova: `git worktree repair` (e, se serve, `git worktree prune`) per riallineare i
      collegamenti dei worktree rimasti.
- [ ] Migrare la memoria di Claude, che è legata al percorso:
      `~/.claude/projects/C--Users-volob-Desktop-SearchJob` → `~/.claude/projects/C--Users-volob-Desktop-SearchJob-sviluppo`
      (copiare la cartella con tutto il contenuto, `memory/` compresa, **non** cancellare la vecchia finché le prove
      finali non passano). Il nome è il percorso con `\`, `:` e `/` sostituiti da `-`.
- [ ] Altri riferimenti al vecchio percorso fuori dal repo: `~/.claude/settings.json` e `settings.local.json`
      (permessi con percorsi), collegamenti sul desktop, attività pianificate di Windows, voci di avvio, cartelle
      recenti dell'editor.
- [ ] Aggiornare i percorsi assoluti rimasti (elenco di `scripts/trasloco-controllo.sh --nuovo SearchJob-sviluppo`):
      deve finire con «Nessun percorso assoluto rimasto.».
- [ ] Riscrivere `data\porta.txt` e simili solo se un file di stato cita il percorso (di norma no: sono relativi).

## Prove finali (tutte, nell'ordine)
- [ ] `git status` pulito e `git log -1` giusto nella cartella nuova.
- [ ] `gh pr list` e `gh auth status` rispondono (il repo remoto non cambia).
- [ ] `git worktree list` mostra solo percorsi che esistono.
- [ ] Un hook parte: aprire Claude Code nella cartella nuova ed eseguire un comando che `bash_guard.py` deve fermare
      (per esempio uno script Python con barre rovesciate nel comando) e uno che lascia passare.
- [ ] La memoria si vede: in una sessione nuova `MEMORY.md` compare nel contesto.
- [ ] `py -3 -I scripts/controlla_mappa.py` e `scripts/trasloco-controllo.sh --nuovo SearchJob-sviluppo` verdi.
- [ ] Un branch di prova in un worktree nuovo (`git worktree add`), un commit vuoto, poi `git worktree remove` e
      cancellazione del branch.
- [ ] Solo dopo, generare la copia: `scripts/versione-personale.sh` crea la nuova `Desktop\SearchJob` (la vecchia
      cartella non esiste più con quel nome, quindi non c'è nulla da sostituire al primo giro). Poi `data\` e `.env`
      salvati nel backup tornano al loro posto, e la copia parte con `Avvia SearchJob.bat` (prova di avvio e `/health`).
- [ ] Se tutto passa: cancellare la vecchia cartella di memoria; se qualcosa non va, **tornare indietro**: rinominare
      la cartella com'era, rimettere la memoria vecchia, riaprire.

## Dopo
- [ ] `AGENTS.md`, `CLAUDE.md`, skill e documenti che nominano `Desktop\SearchJob` come cartella di lavoro dicono
      `Desktop\SearchJob-sviluppo` (e la copia personale come `Desktop\SearchJob`).
- [ ] Registro del piano e roadmap: data, ora e durata del trasloco, cosa è andato storto.
