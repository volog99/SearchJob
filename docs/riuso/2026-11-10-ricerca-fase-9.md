# Ricerca riuso — Fase 9 e Fase 10

Verifiche del 2026-11-10 (licenze e versioni lette da npm, PyPI e GitHub).

## Ricerca di riuso (fatta il 10/11; da salvare in `docs/riuso/2026-11-10-ricerca-fase-9.md`)
- **Dipendenze nuove: nessuna.**
  - Per il DOCX si usa il testo già estratto (`python-docx`, presente).
  - `mammoth` (BSD-2, Python) solo se un giorno servirà l'impaginazione.
- **Anteprima:** il blob si scarica come oggi (`Archive.tsx`).
  - PDF in `<iframe src=blob>` **senza** `sandbox`, perché Chrome, Edge e Firefox bloccano i PDF negli iframe con
    sandbox.
  - Immagini in `<img>`.
  - TXT e DOCX come testo in `<pre>`.
  - `revokeObjectURL` alla chiusura del pannello.
  - `react-pdf` e `docx-preview` non servono.
- **Fasi:**
  - polling, non SSE: `useQuery(getTask)` con `refetchInterval` finché il task non è finito, come `SearchSummary.tsx`;
  - `Task.progress` c'è già; si aggiungono `detail` e `steps` e il setter `tasks.report`.
- **Stepper:**
  - componente in sola lettura di circa 40 righe (`<ol>`, icone lucide, `Badge`);
  - idea dallo stepper di `origin-space/originui` (MIT, solo quel repo: il monorepo coss è AGPL);
  - barra con il `Progress` di shadcn (`radix-ui` già installato).
- **Avanzamento dell'upload:** il client generato è axios, quindi basta passare `onUploadProgress` a
  `DocumentsService.uploadDocuments`, un file per richiesta, senza toccare il client.
- **Proposte automatiche:** `profiles/sheet.py` ha già `Patch` con provenienza, `apply_patch()` e `conflicts()`.
  «Entrano da soli» = applicare le patch con `conflicts() == []`. Nessuna libreria JSON-patch.
- **Lettera generale:**
  - nuove skill `roles/copywriter/skills/generica.md` e `riadatta.md`;
  - adattate da `third_party/Resume-Matcher/.../prompts/templates.py:406` (`COVER_LETTER_PROMPT`, Apache-2.0) e dalle
    regole di stile di `third_party/career-ops/modes/cover.md:246,277` (MIT);
  - `riadatta` riceve `lettera_base` + `annuncio` + `profilo`, riscrive solo l'apertura e il «perché voi», e ogni
    fatto nuovo deve passare la verifica di fedeltà.
- **Anteprima del CV:**
  - il PDF già generato si mostra in un iframe del blob, senza sandbox: è la verifica fedele (pagine, margini);
  - niente anteprima HTML in questa fase (pagine e font diversi dal PDF).

**Riuso per la Fase 10** (ricerca del 10/11, da aggiungere a `docs/riuso/2026-11-10-ricerca-fase-9.md`). Nessuna
dipendenza nuova: `radix-ui` 1.8.1 (Collapsible, AlertDialog), `cmdk` 1.1.1 e `sonner` 2.0.8 ci sono già.
- **Menu a gruppi:** blocco shadcn `sidebar-02` (MIT), file `registry/new-york-v4/blocks/sidebar-02/components/app-sidebar.tsx`
  più `ui/collapsible.tsx`, con `SidebarGroupLabel asChild` e `CollapsibleTrigger`.
- **Componenti shadcn new-york-v4 (MIT):**
  - `ui/empty.tsx` (EmptyState);
  - `ui/alert-dialog.tsx`, con l'aiuto `useConfirm()` che sostituisce i `window.confirm`;
  - `ui/field.tsx`, `ui/input-group.tsx` (unità «km», «€»), `ui/item.tsx` (righe dei collegamenti);
  - `ui/progress.tsx`, `ui/spinner.tsx`.
- **Già nel repo:**
  - `CatalogPicker` è già la tendina con «scrivi a mano»: si estende, non si sostituisce;
  - `numberInput.ts` per «Altro…»: tendina con i valori consigliati; un valore salvato che non è tra quelli si apre
    già su «Altro…»;
  - `Notifications/Bell.tsx` e `sonner` per il pannello «Attività»: una sola query con `refetchInterval` solo mentre
    un lavoro è in corso, e un toast con `id` fisso per lavoro aggiornato sul posto;
  - `ConnectorSetupCard.tsx` (Verifica + Salva) si fonde in «Collega».
- **Solo idee:**
  - Activepieces (MIT, fuori da `packages/ee`), `create-edit-connection-dialog.tsx`: un solo «Salva» che verifica sul
    server ed errori dentro il dialogo;
  - Home Assistant (Apache-2.0, Lit): catalogo con ricerca ed errori accanto al campo.
- **Da non usare:**
  - n8n (Sustainable Use License), Nango e Airbyte (Elastic License);
  - librerie di combobox o toast in più: duplicano quello che c'è già.
