# Siti caricati con JavaScript, formati e download dei dati — piano

Spec: [`../specs/2026-12-04-js-formati-design.md`](../specs/2026-12-04-js-formati-design.md) (approvato il
04/12/2026). Ricerca: [`../../riuso/2026-12-04-ricerca-js-formati.md`](../../riuso/2026-12-04-ricerca-js-formati.md)
(progetto) e [`../../riuso/2026-12-04-riuso-online-js.md`](../../riuso/2026-12-04-riuso-online-js.md) (online, licenze).

**Stato:** approvato (04/12/2026), completato (05/12/2026): J0–J7 e J7-bis unite; seguiti aperti in `docs/roadmap.md`.

## Regole del piano
- Ogni tappa: subagent nuovo in un worktree da `main` aggiornato, incarico chiuso, TDD, una PR (AGENTS.md, fase 5).
- Prima della PR, autorevisione con le domande della skill `searchjob-dev` «Fine milestone» (dati salvati davvero,
  ogni stato della fonte, errore che resta sul suo elemento, niente cloud nel ripiego locale, deviazioni scritte) e
  lettura delle voci `docs/ottimizzazione/errori-<tappa>.md` delle tappe già unite di questo blocco.
- Revisione indipendente del diff se la tappa tocca il codice dell'app (tutte tranne J7), in parallelo alla CI.
- Unione solo con 8 controlli verdi su 8 (`gh pr checks <n> --watch`), poi branch e worktree cancellati.
- Bozza della PR in `pr-<tappa>.md` nella cartella temporanea (mai `pr.md` condiviso), `--body-file`, controllo con
  `gh pr view`. Errori nuovi in `docs/ottimizzazione/errori-<tappa>.md`, riuniti in J7.
- Nessuna dipendenza nuova. Pezzi esterni copiati con `# Adattato da <progetto>/<percorso>` e licenza; GPL/AGPL solo
  (a) o (b) come da tabella §12 dello spec (copia solo con ok esplicito per pezzo).
- In locale solo il file di test della tappa e il lint dei file toccati; suite ed E2E li fa la CI.
- Migrazioni Alembic: una tappa alla volta (J2 e J5 ne aggiungono una), mai due in volo insieme.
- Client del frontend rigenerato con `scripts/client.sh` da una tappa alla volta (J1, J5, J6).

## Tappe (una PR ciascuna)
Percorsi del backend relativi a `backend/searchjob/`, verificati con grep il 04/12/2026.

| Tappa | Contenuto | File principali | Dipende da |
|---|---|---|---|
| J0 | Pagina sicura del browser (spec §2b): `core/browser.new_page(browser)` con `service_workers="block"` e `accept_downloads=False`, usata nei 4 punti che oggi chiamano `browser.new_page()`; test rosso senza le opzioni e controllo che nessuno chiami `new_page()` direttamente | `core/browser.py`, `jobs/sources/recipe_page.py`, `jobs/endpoint_probe.py`, `applications/forms/run.py`, `cv/render.py`, `backend/tests/core/` | — |
| J1 | Classificazione (spec §3): esito `adattatore` e campo `adattatore` (prima di `layout`), `serve_js` con segnali strutturali nostri, `jobs/antibot.py` (firme Crawl4AI livello 1/2, `cf-mitigated`, 403/429/503 con HTML, iframe di Crawlee); «Attiva selezionati» con l'adattatore; colonna nel filtro «Dal tuo elenco»; giro vero e nuova misura di E4 sulle pagine giuste | `jobs/site_survey.py`, `jobs/antibot.py`, `catalog/user_sites.py`, `catalog/user_sites.yaml`, `scripts/classifica_fonti.py`, `api/routes/find_sources.py`, `frontend/src/components/Sources/UserSitesCard.tsx`, `docs/fonti/`, `docs/prove/` | — |
| J2 | Lettura col browser (spec §4): `jobs/render.py` (`render_page`, robots e ritmo sulle navigazioni, tetto di byte per risposta e totale, media bloccati in `guard_requests`, timeout, `antibot`, user agent; GET e POST intercettate lette dentro la sessione, `content-length` e tipo prima di `body()`; `page.evaluate` dello stato JS); `jobs/embedded_json.py` (`__NEXT_DATA__`, `ng-state`, port njsparser e devalue); uso nei lettori; flag `serve_js` nella `Source.config` (nessuna migrazione); tetto `rendered_pages_per_run` con migrazione 0099 | `jobs/render.py`, `jobs/embedded_json.py`, `jobs/webpolicy.py`, `jobs/sources/recipe_page.py`, `jobs/endpoint_probe.py`, `jobs/recipe_learn.py`, `jobs/sources/jsonld.py`, `jobs/find_sources.py`, `jobs/limits.py`, `settings/models.py`, `settings/sections.py`, `api/routes/sources_limits.py`, `alembic/versions/0099_*` | J0, J1 |
| J3 | Formati (spec §5): `manual.fetch_document` per `content-type`/estensione; tabella delle firme `documents/readers/filetype.py` (condivisa con J5); `readers/sheets.py` (xlsx2csv, ODS con tetto sulle ripetizioni); locandine (immagini grandi, OCR o visione locale) quando il testo è scarso | `jobs/manual.py`, `documents/readers/__init__.py`, `documents/readers/filetype.py`, `documents/readers/sheets.py`, `documents/vision.py`, `jobs/sources/extract_ai.py` | — |
| J4 | Widget e formati del sito (spec §5): `iframe[src]`/`script[src]` in `detect_ats`, impronte ATS riscritte, adattatori `factorial` e `join` da `third_party/career-ops/providers`; RSS/Atom (`jobs/feeds.py`) e sitemap generiche (`jobs/sitemap.py`, da Crawlee); «carica altri» e scorrimento in `render_page` con tetto di passi | `jobs/classify.py`, `jobs/sources/ats/detect.py`, `jobs/sources/ats/{factorial,join}.py`, `jobs/sources/ats/__init__.py`, `jobs/sources/__init__.py`, `jobs/feeds.py`, `jobs/sitemap.py`, `jobs/render.py` | J2 |
| J5 | Allegati (spec §6): link agli allegati nel dettaglio dell'annuncio, «Salva nei documenti», `Document.job_id` (migrazione 0100), `documents/filecheck.py` (oletools `ftguess`/`oleobj`, pdfid, ODF, RTF, zip-bomb), firme di J3, salvataggio con `ingest.ingest_upload`; client rigenerato | `documents/models.py`, `documents/filecheck.py`, `documents/ingest.py`, `alembic/versions/0100_*`, `api/routes/job_attachments.py` (nuovo), `frontend/src/components/Jobs/JobDetail.tsx` | J2 (migrazione), J3 |
| J6 | Dati grezzi ed esportazione (spec §6): `jobs/rawdata.py` (JSON nostro in `data/grezzi/<fonte>/`, ultimo giro, 7 giorni, `strip_people`, HAR facoltativo) chiamato dai lettori; rotta di download solo per il proprietario; «Letto con» e «Allegati» in `jobs/export.py`; tetto delle pagine rese nei Limiti; client rigenerato | `jobs/rawdata.py`, `jobs/sources/recipe_page.py`, `jobs/sources/jsonld.py`, `jobs/export.py`, `api/routes/sources_raw.py` (nuovo), `frontend/src/components/Common/Technical.tsx`, `frontend/src/components/Sources/LimitsSection.tsx` | J2, J5 (client e allegati) |
| J7 | Prova di accettazione (spec §9), roadmap, architettura, `errori.md` riunito (`scripts/riunisci_errori.py`), retrospettiva `docs/ottimizzazione/js-formati.md` | `docs/` | J4, J6 |

**Gruppi in parallelo (file disgiunti, verificati):**
1. **J0, J1, J3** insieme; J0 si unisce per prima (correzione di sicurezza). J1 tocca classificazione, catalogo e una
   scheda delle Fonti; J3 tocca `manual`, documenti ed `extract_ai`; J0 i quattro punti del browser.
2. **J2** da sola (riscrive `recipe_page` ed `endpoint_probe` dopo J0, usa `antibot` e `serve_js` di J1).
3. **J4 e J5** insieme: J4 resta in `jobs/` (classificazione, ATS, feed, sitemap, `render.py`); J5 in `documents/`,
   una rotta nuova e il dettaglio dell'annuncio. Solo J5 ha una migrazione e rigenera il client.
4. **J6** dopo J5 (client, colonna «Allegati»), poi **J7**.

## Note per chi esegue
- **Repo esterni:** prima di copiare, rileggere il file alla fonte (righe, nomi, licenza): la ricerca online non è
  verificabile dal PC senza rete. In cima al file portato `# Adattato da <progetto>/<percorso>` con licenza e commit.
  Niente da webappanalyzer, ultimate-sitemap-parser o ClamAV oltre a idee e fatti riscritti (GPL).
- **Prove reali:** solo pagine pubbliche, robots.txt rispettato e 1 richiesta ogni 2 s per dominio; mai stealth né
  captcha; un sito protetto si segna e si salta. Pagine e risposte salvate fuori dal repo, nessun titolo o dato di
  terzi nei documenti.
- **RAM:** un solo Chromium alla volta, chiuso prima di NuExtract; mai prova col browser e con Ollama insieme.
- **Misure da riportare** (J1, J7): annunci per pagina, siti `serve_js` e protetti, secondi per pagina, RAM massima
  di Chromium, annunci da JSON contro DOM, 3 ripetizioni.
- **Soglia:** se il browser supera 15 s o 600 MB per pagina, la regia lo chiede all'utente prima di attivarlo per
  tutti i siti `serve_js` (spec §9). Nessuna impostazione predefinita cambia senza l'ok.
- **J1:** il giro vero della classificazione (114 siti) in background con `timeout`; verificare che
  `activate_selected` sappia creare la fonte con l'adattatore, altrimenti scriverlo nella PR.
- **J2:** se la `Source.config` non basta per `serve_js`, dirlo nella PR prima di aggiungere una migrazione.

## Registro
| Tappa | PR | Esito |
|---|---|---|
| J0 | #47 | pagine del browser con Service Worker bloccati e download spenti, nei 4 punti che aprivano pagine (04/12/2026) |
| J1 | #48 | esito `adattatore`, `serve_js`, `jobs/antibot.py`; giro vero: 6 adattatore, 7 protetti, 1 `serve_js`; Adecco/Manpower/Synergie 33 annunci senza AI; misura in `docs/prove/2026-12-04-j1-misura.md` (04/12/2026) |
| J3 | #51 | `fetch_document` per firma e tipo, `readers/filetype.py`, `readers/sheets.py` (xlsx2csv), locandine con l'AI solo sul PC; `fetch_page` legge anche i PDF; seguito per J2: saltare le locandine di pagine con hash invariato (04/12/2026) |
| J2 | #55 | `render_page` con robots e ritmo su ogni passo (redirect seguiti uno alla volta: `page.route` non li vede), media bloccati, tetti di byte prima di `body()` (gzip stimato 100× e ricontrollato dopo la lettura), tempo massimo reale per pagina, anti-bot, GET e POST lette nella sessione, stato JS; `embedded_json` (Next.js, Angular, flight data, Nuxt 3); `serve_js` nella `Source.config` (nessuna migrazione); tetto `rendered_pages_per_run` (0099, 10 di serie); locandine non rilette a pagina e mansioni invariate; nessuna misura su siti reali; aperti: buco J2-1 nei moduli, «carica altri» e scorrimento (J4) (04/12/2026) |
| J2-bis | #60 | Redirect sicuri: ogni passo di ogni redirect ripassa dal filtro del browser (sottorisorse scaricate un passo alla volta in `webpolicy._follow`, moduli con `on_redirect` e `goto` in `forms.run.open_and_fill`, 307/308 rifatti nel filtro, WebSocket con `route_web_socket`, finestre aperte dalla pagina sempre ferme, 30 s per richiesta, credenziali mai su un altro sito); strada B scartata con una prova su Chromium; download dei plugin con redirect a mano (https, niente rete di casa); `unisci-tappa.sh` toglie il worktree del branch ovunque sia (J2-8); controllo di Ollama nell'esecutore (J2-9); limiti: sottorisorse scaricate da Playwright (memoria e velocità non misurate), WebSocket dei Worker non provati (04/12/2026) |
| J5 | #67 | Allegati: «Cerca allegati» e «Salva nei documenti» nel dettaglio, link tenuti in Job.data, letture con robots e ritmo; documents/filecheck.py (oletools ftguess/oleobj, pdfid fuori dai flussi più pypdf con /ObjStm, ODF, RTF, Word 97, zip-bomb per file, XML senza DTD); Document.job_id (0100), categoria annuncio mai analizzata né mandata all'AI, annunci con allegati non puliti; client rigenerato; limiti: /OpenAction sempre rifiutato, solo link nell'HTML, elenco perso se la fonte riscrive Job.data, nessuna prova reale (05/12/2026) |
| J4 | #68 | widget e iframe ATS in classify (Greenhouse for=, Workable whr_embed, SmartRecruiters company_code, iframe delle bacheche note); adattatori factorial e join (GraphQL di sola lettura di join.com, 5 pagine); sitemap.py da Crawlee (XML/testo/gzip con tetti, entità rifiutate, sitemap di robots.txt) dentro jsonld e agenzie; feeds.py RSS/Atom nelle fonti jsonld (serve_js: dalla pagina resa, browser sempre); «carica altri» e scorrimento in render_page (10 passi, ritmo a ogni passo, passo che cambia pagina scartato); non fatti: iframe inrecruiting.intervieweb.it, ATS senza adattatore (05/12/2026) |
| J6 | #72 | Dati grezzi: `jobs/rawdata.py` (JSON nostro in `data/grezzi/<id fonte>/`, ultimo giro, 7 giorni, contatti tolti con `strip_contacts` anche nei valori JSON, solo risposte pubbliche, tetti 1 MB/8 MB/20 pagine), HAR dal nostro JSON, rotte solo per il proprietario; «Letto con» in `Job.data` e «Allegati» nell'esportazione; tetto delle pagine col browser nei Limiti (05/12/2026) |
| J7 | #73 | Prova di accettazione senza AI su 12 siti `layout` (solo 1 `serve_js` nell'elenco, vietato da robots.txt), 3 giri: 36 letture riuscite, mediana 4,8 s e 324 MB (massimo 16,9 s e 798 MB su maw.it, oltre la soglia dello spec); 0 annunci veri dai dati delle pagine, **717 annunci falsi** da un banner dei cookie (errore Grave 635, da correggere prima dei giri col browser); 3 PDF letti, tetti e robots.txt rispettati su altri 5; scansioni e locandine da provare con l'utente (`docs/prove/2026-12-05-j7-scansioni-locandine.md`); errori riuniti in `errori.md`, retrospettiva `docs/ottimizzazione/js-formati.md` (05/12/2026) |
| J7-bis | #75 | Annunci dai JSON solo con titolo plausibile, link o id e un indizio d'annuncio (campo da annuncio, link con parole del lavoro o di un ATS, `JobPosting`), da risposte dello stesso sito, di un ATS noto o di un servizio di ricerca noto con la chiave della pagina (errore 635, lista di fornitori finta di un CMP nei test, 20 mutazioni rilevate); `jobs/domains.py` (dominio registrabile, hosting condiviso, ATS condivisi con `detect.py`) e `jobs/json_jobs.py` come moduli foglia, `webpolicy` senza `dedup` al caricamento: ogni modulo di `jobs/` si importa da solo (errore 636, `test_import_alone.py`); prova reale rifatta in P5 del piano provider: artribune.com 0 annunci in 3 letture (prima 717 falsi), 0 anche su Job in Tourism, Michael Page e Talent Garden (05/12/2026) |
