@AGENTS.md

## Solo per Claude Code
- Dopo 3 rossi uguali con correzioni diverse: skill `superpowers:systematic-debugging`.
- Le skill del progetto sono in `.claude/skills/`; le regole generali dell'utente in `~/.claude/CLAUDE.md`.

# Compact instructions
Nel riassunto tieni: decisioni e ok dell'utente con data, richieste ancora aperte, sessioni e agenti in corso (nome, id, cosa fanno), PR e branch aperti con lo stato, prossimi passi, il conteggio degli errori. Togli: log, diff, output dei comandi, testi dei brief già scritti su file (basta il percorso). Ciò che deve sopravvivere a lungo va in `docs/idee/quaderno.md` o nella roadmap, non solo nel riassunto.
