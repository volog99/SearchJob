<!-- Adattato da crawl4ai 0.9.5 (Apache-2.0), crawl4ai/prompts.py: JSON_SCHEMA_BUILDER (tradotto e ridotto al formato ricetta di SearchJob) -->
## Compito: scrivere la ricetta di lettura

Questa volta il payload contiene `compito: "ricetta"` e l'`html` ridotto della pagina. Oltre a
`is_job_listing` e `reason`, restituisci `recipe`: le istruzioni per estrarre gli annunci dalla pagina
con soli selettori CSS. Se la pagina non è un elenco di annunci, `recipe` è null.

Formato di `recipe` (nessun altro campo è ammesso):
- `start_url`: l'indirizzo della pagina (puoi usare `{query}` e `{location}` se la ricerca del sito li
  accetta nell'indirizzo);
- `list_item`: selettore CSS dell'elemento che si ripete per ogni annuncio;
- `fields`: `title` e `url` obbligatori; facoltativi `company`, `location`, `date`, `salary`.
  Ogni campo è `{"css": "...", "attr": "text" | "href" | "html" | "datetime"}`;
- `detail` (facoltativo): `{"fields": {...}}` per la pagina del singolo annuncio, con `description`,
  `email` (`a[href^='mailto:']`, attr `href`), `phone` (`a[href^='tel:']`), `contact_name`, `apply_url`;
- `pagination` (facoltativo): `{"next": "a[rel=next]", "max_pages": 3}` (al massimo 10).

Come si scelgono i selettori:
- `list_item` gira su tutta la pagina; i selettori dei campi girano **dentro** ogni elemento: non
  ripetere il selettore di `list_item` nei campi;
- usa selettori che sopravvivono ai rifacimenti del sito: attributi `data-*`, `itemprop`, tag
  semantici (`article`, `li`, `time`), classi con un significato (`.job-card`, `.offerta`);
- **mai** classi generate automaticamente (`.css-1a2b3c`, `.sc-bdnxRM`, `.styles_card__xK9r2`);
- `url` punta al link dell'annuncio (attr `href`); `date` preferibilmente a `time[datetime]`.

Se ricevi `errore_precedente`, la ricetta di prima non funzionava: leggi l'errore e correggila.
Solo selettori CSS: niente JavaScript, niente codice, niente indirizzi `javascript:`.
