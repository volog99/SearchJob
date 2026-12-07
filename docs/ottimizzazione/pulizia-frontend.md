# Pulizia 4b: codice morto del frontend (07/12/2026)

Strumento: `bunx knip@latest` lanciato da fuori (nessuna dipendenza in `package.json`). Ogni candidato verificato con
`git grep` (anche test e import dinamici) e sul diff delle PR aperte.

## Tolti
- File: `components/Pending/PendingUsers.tsx`, `components/ui/{accordion,button-group,pagination}.tsx`,
  `tests/utils/mailpit.ts`.
- Pezzi shadcn mai usati: `AvatarImage`; `CardFooter`, `CardAction`, `CardDescription`; `CommandDialog`,
  `CommandShortcut`, `CommandSeparator`; `DropdownMenu{Portal,Group,CheckboxItem,RadioGroup,RadioItem,Shortcut,Sub,SubTrigger,SubContent}`;
  `Popover{Anchor,Header,Title,Description}`; `SelectGroup`, `SelectLabel`, `SelectSeparator`; `SheetClose`,
  `SheetFooter`; `TableFooter`, `TableCaption`; il ri-esporto `buttonVariants` di `loading-button.tsx`.
- `Applications/interview.ts`: `kindLabel`, `isKind`, `isOutcome`.
- `tests/utils`: `randomTeamName`, `slugify`, `randomItemTitle`, `randomItemDescription`, `signUpNewUser`.

## Rimandati
| Candidato | Perché |
|---|---|
| `Profile/documentKind.ts` `PHASES` | componenti del profilo, in uso da un'altra tappa |
| Altri `export` superflui nei file toccati da #206, #211, #212, #217, nel profilo e nelle preferenze | stesse ragioni |

## Non sono codice morto
- `tests/auth.setup.ts`, `tests/classico.*.ts`: li carica `playwright.config.ts`.
- `vendor/leaflet.markercluster/MarkerCluster.Default.css`: copia di riferimento dichiarata in `SOURCE.md`.
- `src/client`: generato, escluso.
- Gli altri «unused exports» (e i tipi) sono simboli usati nel proprio file, spesso esportati per i test: togliere la
  sola parola `export` non toglie codice, resta com'è.
- `@tanstack/router-generator` (import non dichiarato in `scripts/routes.mjs`): arriva con `@tanstack/router-plugin`.

## File della #206 (Candidature), dopo l'unione (82976d0a)
Nulla da togliere ora: i file di runtime della #206 (`Applications/{ApplicationDetail,ApplicationPane,ApplicationsTable,PostingCopy}.tsx`,
`Applications/eventLog.ts`, `Jobs/KnownContacts.tsx`, `lib/queryKeys.ts`, `api/routes/applications.py`,
`applications/quick_apply.py`) sono tutti modificati da PR ancora aperte (#217, #212, #211): si ricontrollano con knip e
vulture dopo la loro unione. `mail/replies.py` escluso per incarico.

5b: nessun intervento. `pulizia-misure.md` non indica colli di bottiglia su Candidature (l'elenco dell'API risponde in
8 ms di mediana; il tempo della pagina è ancora «da misurare»).

## Dopo l'unione della #212 (4b/2, 978b556f)
Tolto `lib/dates.ts` `formatDayMonthLong` (nessun uso). Negli altri file di #212 e #206 liberi da PR aperte knip e
vulture non trovano codice morto (i «metodi inutilizzati» sono validatori di Pydantic).

Rimandati perché fuori dai file di quelle PR: usati solo dai loro test, da decidere se sono funzioni ancora da
collegare o resti: `applications/letter.py` `answer_questions`, `jobs/salary.py` `forfettario`,
`jobs/site_survey.py` `survey` e `apply_outcomes`, `jobs/vote.py` `threshold_from_score`.

5b: nessun intervento, `pulizia-misure.md` non mostra colli di bottiglia su Impostazioni o Candidature.

## Giro finale 4b + 5b, dopo #217 e #211 (07/12/2026)
Tolti `Common/AiCost.tsx` `costOf` e `Profile/documentKind.ts` `PHASES` (nessun uso, nemmeno nel proprio file né nei
test). Nessun file morto. Gli altri «unused exports» sono usati nel proprio file; vulture sui moduli di #217/#211
segnala solo rotte FastAPI, campi Pydantic e la migrazione 0116 (falsi positivi). I file toccati da PR ancora aperte
non sono stati modificati. Client API già allineato (`scripts/client.sh --verifica`).

5b: nessun intervento, `pulizia-misure.md` non indica colli di bottiglia nel frontend (i tempi per pagina sono ancora
«da misurare»).
