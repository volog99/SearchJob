# Ricerca di riuso — profilo a mano, gestione profili, bozza offerta, scartati (10/11/2026)

Spec: `docs/superpowers/specs/2026-11-10-profilo-a-mano-e-gestione.md`.
Ricerca fatta in tre posti: la mappa `docs/riuso/2026-11-08-progetti-open-source.md`, `third_party/` e il codice
SearchJob (`main` e PR #92). Più una ricerca online breve.

## Da usare: codice già nel repo (nessuna dipendenza nuova)

| Cosa | Dove | Per |
|---|---|---|
| `Patch`, `apply_patch`, `Source(manual=True)`, `conflicts()` | `backend/searchjob/profiles/sheet.py` | aggiunta e modifica delle voci; i conflitti con i dati a mano vanno in «Da controllare» |
| `PUT /profiles/{id}/sheet/{section}` e `_mark_manual` | `api/routes/cv_studio.py` (PR #92) | Dati personali e Disponibilità; la logica si sposta in `profiles/manual.py` |
| `StudioEditor.tsx`: punti delle esperienze con «+» e cestino | `frontend/src/components/CvStudio/` (PR #92) | il campo «Cosa facevi» del modulo Esperienza |
| `Origin` («inserito da te») | `components/Profile/SheetDetails.tsx` | etichetta della provenienza, già pronta |
| `_clean_sheet` | `documents/manage.py` | con l'eliminazione di un documento resta una voce modificata (non ha più `document_id`) |
| `delete_file`, `_safe_path` | `core/files.py` | cancellare i file del profilo eliminato senza uscire da `data/files` |
| `useConfirm()` / `ConfirmProvider` | `components/Common/ConfirmProvider.tsx` | «Eliminare questa voce?», «Sostituire il tuo testo?» |
| `react-hook-form` + `zod` + `@hookform/resolvers`, `ui/form.tsx`, `ui/dialog.tsx` | `frontend/package.json` | moduli con validazione; `useFieldArray` per gli elenchi dentro una voce |
| `sonner` (`toast(..., { action })`) | `components/ui/sonner.tsx` | «Annuncio scartato · Annulla» |
| `learning.revert_discard` | `jobs/learning.py` | il ripristino toglie lo scarto da `learned`, già chiamato dalla route di stato |
| `update_offer` / `EDITABLE` / `prefill` | `offers/service.py` | salvare la bozza con il `PUT` che esiste già |
| `useNoteSync` (salvataggio con attesa e nuovo tentativo) | `components/Notes/useNoteSync.ts` (regole 62–63): se ne prende lo schema in un piccolo `useAutosave` | salvataggio della bozza: uno alla volta, «Salvato» dopo la risposta |
| `useCopyToClipboard` | `hooks/` | «Copia» della bozza |

## Da adattare da `third_party/` (indicato dalla mappa, Fase 1 «frontend»)
- **`Resume-Matcher/apps/frontend/components/builder/forms/`** (Apache-2.0)
  - Da qui viene la **struttura** di un modulo per ogni sezione:
    - `experience-form.tsx`, `education-form.tsx` e `personal-info-form.tsx`;
    - `description-points-editor.tsx`, con i punti aggiunti o tolti uno per uno;
    - `generic-item-form.tsx`, che costruisce un modulo da una configurazione dei campi.
  - L'idea da portare è un solo `SectionItemForm` guidato da una tabella `FIELDS[section]`, con tipo del campo,
    etichetta italiana e limite. Così non servono sette file quasi uguali.
  - Non si copia:
    - Next.js (`'use client'`, `next/dynamic`);
    - l'editor rich-text;
    - `@phosphor-icons` (si usa `lucide-react`);
    - l'i18n (i testi sono direttamente in italiano);
    - `ToggleSwitch` (si usa `Switch`);
    - il trascinamento dell'ordine, che c'è già nello studio CV della PR #92.
  - Nei file portati va il commento `// Adattato da Resume-Matcher/apps/frontend/components/builder/forms/<file>`.
- **`full-stack-fastapi-template/frontend/src/components/UserSettings/DeleteConfirmation.tsx`**
  - Solo come forma del dialogo di eliminazione: la nostra versione è `components/Admin/DeleteUser.tsx`.
  - Non ha la conferma con il nome scritto, che si aggiunge.

## Online (ricerca breve): solo idee, nessun codice copiato
- **Conferma «scrivi il nome per eliminare»:**
  - è il controllo in stile GitHub: il pulsante distruttivo resta spento finché il testo non coincide;
  - esempi con AlertDialog di shadcn: il «Text Confirm Dialog» del design system di Supabase e i blocchi
    «delete project dialog» su 21st.dev;
  - cosa si prende:
    - il campo sotto il testo, con il nome da copiare mostrato in grassetto;
    - il pulsante rosso spento;
    - Invio che non conferma finché il nome non coincide.
- **Moduli ripetibili:**
  - il modello comune è `useFieldArray` di react-hook-form con `zodResolver` e uno schema `z.array(z.object(...))`
    (blocchi «form-repeatable-group» e «form-array-fields» su shadcn.io);
  - `useFieldArray` vuole oggetti, non stringhe: i `highlights` si gestiscono come `{ text }` nel modulo e tornano
    `string[]` al salvataggio;
  - per i tipi con zod v4 si usa `z.infer`.
- **Fonti:**
  - https://supabase.com/design-system/docs/fragments/text-confirm-dialog
  - https://21st.dev/community/components/originui/dialog/delete-project-dialog
  - https://www.shadcn.io/blocks/form-repeatable-group
  - https://www.shadcn.io/blocks/form-array-fields

## Da non usare
- **Una libreria di moduli dinamici** (JSON Schema forms, `@rjsf/*`): troppo pesante per sette sezioni, con testi
  in inglese e uno stile lontano dalla guida.
- **L'editor rich-text di Resume-Matcher:** la scheda è testo semplice, e il CV ATS vuole testo semplice.
- **Copiare la scheda intera a ogni salvataggio dal client** (come fa `PUT …/sheet/{section}` per gli elenchi):
  per le voci singole serve il controllo `before` (409), perché `auto_accept` può scrivere nello stesso momento.

## Risparmio stimato
- Tutto il backend riusa `apply_patch`, la route della PR #92 e `revert_discard`.
- Il frontend riusa kit, sonner, react-hook-form e la struttura di Resume-Matcher.
- Nessuna dipendenza nuova. Si evitano circa 400 righe tra moduli e dialoghi scritti da zero.
