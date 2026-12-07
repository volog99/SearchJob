# Errori I1c: aziende preferite

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| I1c-1 | I1c era partita dal cancello vecchio (`gate.final` segnaposto che non clicca mai, migrazione sopra `0116`): `test_form_is_never_compiled` pretendeva un blocco anche per il clic del capo, vero solo con il segnaposto; con il `final` vero di I1b il clic del capo senza campi passa. La guardia di mutazione puntava a `_preferred_app`, sparita con il `final` di I1b | Medio | Invio I1c (allineamento) | Un test scritto contro un segnaposto di un'altra tappa afferma solo ciò che la tappa possiede (qui: «non è fermato dalle preferite»), non il comportamento del segnaposto; una tappa che dipende da un'altra in bozza si allinea alla sua punta prima di chiedere la revisione. Controllo: `test_preferred_never_alone.py::test_form_is_never_compiled` e la guardia I1c su `gate.final` in `scripts/mutazioni.py` |
