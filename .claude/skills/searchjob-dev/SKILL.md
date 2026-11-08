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

## Chiusura task
1. Test del modulo toccato verdi; poi la suite completa.
2. Verifica i casi limite: profilo vuoto, preferenze vuote, dati mancanti nell'annuncio.
3. Fai il commit, il push e apri la PR.
4. Fai il merge su `main` quando è verde e cancella il branch.
5. Se hai ripetuto a mano una procedura, aggiungila a questa skill o creane una nuova.
