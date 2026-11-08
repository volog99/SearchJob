---
name: searchjob-dev
description: Use when starting, implementing or finishing any development task in the SearchJob repository (new feature, bugfix, new AI role, new job source adapter, new AI provider) to follow the project workflow and checklists.
---

# Sviluppo SearchJob

## Avvio task (sempre)
1. `git fetch origin main && git checkout -b <tipo>/<breve-nome> origin/main`
2. Trova la sezione dello spec che serve:
   `grep -n "^## \|^### " docs/superpowers/specs/2026-11-08-searchjob-design.md`
   e leggi solo quella.
3. Se esiste un piano della fase in `docs/superpowers/plans/`, segui il passo corrispondente.
4. Cerca il modulo nella mappa del riuso:
   `grep -n "<modulo>" docs/riuso/2026-11-08-progetti-open-source.md`.
   Parti dal file in `third_party/` indicato, invece di scrivere da zero.

## Checklist: portare un pezzo da third_party
- [ ] Leggi solo il file o la funzione indicata nella mappa.
- [ ] Portalo nel modulo SearchJob giusto, tradotto in Python o adattato all'italiano e allo
      schema JSON Resume esteso.
- [ ] Aggiungi in testa al file `# Adattato da <progetto>/<percorso>`.
- [ ] Togli tutto ciò che è legato a USA o Danimarca e tutto ciò che "sceglie la risposta più
      plausibile": l'AI non inventa mai.
- [ ] Scrivi i test con dati finti; nessuna dipendenza nuova senza motivo fondamentale.

## Checklist: nuovo ruolo AI
- [ ] `roles/<ruolo>/role.yaml`: nome, descrizione, requisiti (vision, tool_use, web_search,
      min_context), strumenti consentiti, schema di output, livello di qualità per categoria.
- [ ] `roles/<ruolo>/system.md`: compito, regola di fedeltà, formato di output.
- [ ] `roles/<ruolo>/skills/*.md`: procedure lunghe, caricate solo quando servono.
- [ ] Eval in `backend/tests/evals/<ruolo>/` con casi attesi su dati finti.
- [ ] Test con il provider finto: niente token consumati.

## Checklist: nuova fonte annunci
- [ ] Adattatore in `backend/searchjob/jobs/sources/<nome>.py` che implementa l'interfaccia comune
      (`fetch(query) -> list[RawJob]`).
- [ ] Rispetto di robots.txt e dei termini d'uso (annotato nel docstring); ritmo moderato.
- [ ] Normalizzazione sullo schema annuncio standard (spec, sezione 7.3).
- [ ] Test con fixture HTML/JSON salvate e una prova reale documentata nella PR.
- [ ] Un errore della fonte la marca "in errore" e non blocca la ricerca.

## Checklist: nuovo provider AI
- [ ] Adattatore in `backend/searchjob/ai/providers/` che implementa
      `complete(messages, tools?, schema?)` e restituisce l'uso dei token.
- [ ] Voci in `catalog/models.yaml`: capacità, punteggi, prezzi.
- [ ] Verifica della connessione ("Verifica") ed elenco modelli.
- [ ] Gestione errori e limiti, che attiva il fallback.

## Durante la task (risparmio token)
- Dopo ogni modifica esegui `scripts/quick.sh`; mai la suite E2E completa a metà task.
- Prima di patchare un file già formattato, rileggi solo le righe da cambiare (dopo ruff/biome).
- Il comando di verifica del registro va senza pipe, perché il codice di uscita deve essere quello vero.

## Chiusura task
1. Test del modulo toccato verdi; poi la suite completa con `scripts/check.sh`. Le GitHub Actions
   sono disattivate: la verifica è sempre locale.
2. Verifica i casi limite: profilo vuoto, preferenze vuote, dati mancanti nell'annuncio.
3. Fai il commit, il push e apri la PR.
4. Fai il merge su `main` quando è verde e cancella il branch.
5. Se hai ripetuto a mano una procedura, aggiungila a questa skill o creane una nuova.
