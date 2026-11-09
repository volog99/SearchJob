# Avviare SearchJob

## Con Docker (consigliato)

1. Installa Docker Desktop (Windows/Mac) oppure Docker Engine (Linux).
2. Nella cartella del progetto copia `.env.example` in `.env` e cambia i valori `changethis`:
   - `SECRET_KEY`: una stringa lunga e casuale;
   - `FIRST_SUPERUSER` e `FIRST_SUPERUSER_PASSWORD`: il tuo account amministratore.
   Togli la riga `FASTAPI_ENV=development` per l'uso normale.
3. Avvia: `docker compose up -d --build`
4. Apri **http://localhost:8000**. Dagli altri dispositivi di casa usa `http://<IP-del-PC>:8000`.

L'immagine include Tesseract (OCR in italiano) e Chromium (PDF dei CV). I dati restano nella cartella
`data/` (database, documenti cifrati): **fai backup regolari** da ⚙ Impostazioni o con `POST /api/v1/backup`.

## Primo avvio

1. Entra con l'account amministratore.
2. La procedura guidata chiede:
   - **master password**: protegge documenti, chiavi e password. Non si recupera: conservala;
   - **provider AI**: chiave API (es. Anthropic) oppure un modello locale (Ollama). Si può saltare;
   - **profilo**: basta un nome;
   - **CV**: trascinalo; puoi saltare e caricarlo dopo.
3. Dopo ogni riavvio SearchJob chiede di **sbloccare la cassaforte** con la master password.

## Email per le candidature

⚙ Impostazioni → **Email candidature**: indirizzo e **password per le app** (non la password normale):
- Gmail: Account Google → Sicurezza → Verifica in due passaggi → Password per le app;
- Outlook/Hotmail: account Microsoft → Sicurezza → Password per le app.
Usa "Invia prova" per controllare.

## Ricerca automatica (pagina Annunci)
SearchJob cerca da solo una volta al giorno; con **Avvia ricerca** parte subito. Le fonti sono nel
riquadro **Fonti**: spunta quelle da usare.
- **Avvisi email** (LinkedIn, Indeed, InfoJobs…): i portali non si leggono direttamente, ma i loro avvisi sì.
  1. Sui portali crea gli avvisi di lavoro, cioè le ricerche salvate con notifica via email.
  2. Nella tua email crea un filtro che sposta quegli avvisi nella cartella o etichetta **Annunci**.
  3. In ⚙ Impostazioni → **Email candidature** controlla il nome della cartella. Il server IMAP si ricava
     da quello SMTP.
  4. In Annunci → Fonti attiva **Avvisi email**. SearchJob legge la cartella senza segnare niente come
     letto e non conserva il testo delle email.
- **Adzuna** e **Jooble**: chiavi gratuite (developer.adzuna.com, jooble.org/api/about) da inserire in
  Fonti → *Chiavi API delle fonti*, poi spunta la fonte.
- **Trova nuove fonti**: cerca sul web pagine "lavora con noi", agenzie e siti di selezione della tua zona.
  - Quelle trovate compaiono come **Proposta nuova**: le attivi tu.
  - Per la ricerca web basta il motore gratuito; con una chiave **Tavily** i risultati sono più completi
    (facoltativa).
- **Scarta**: scegli il motivo (troppo lontano, stipendio, ruolo, azienda, altro). SearchJob abbassa il
  punteggio degli annunci simili e, dopo qualche scarto, nel Profilo propone di aggiornare le preferenze.
  Non cambia mai niente da solo.
- Una fonte con un problema (chiave mancante, sito irraggiungibile) mostra l'errore e non blocca le altre.

## Sinonimi dei mestieri (ESCO, facoltativo)
Con la classificazione europea ESCO in italiano la ricerca riconosce i sinonimi dei mestieri (es.
"carrellista" ↔ "mulettista") e raggruppa le competenze per suggerire i corsi. Senza ESCO tutto funziona
lo stesso.
1. Su https://esco.ec.europa.eu/it/use-esco/download scegli l'ultima versione, formato **CSV**, lingua
   **italiano**, e scarica lo zip.
2. `python3 scripts/esco_download.py <percorso dello zip>`: copia `occupations_it.csv` e `skills_it.csv`
   in `data/esco/`.
3. Riavvia SearchJob.

## Altri utenti (famiglia)

Come amministratore: menu **Utenti** → aggiungi utente. Ogni utente vede solo i propri profili.

## Sviluppo

```bash
cd backend && uv sync && uv run alembic upgrade head && uv run python searchjob/initial_data.py
uv run fastapi dev searchjob/main.py          # API su :8000
cd frontend && bun install && bun run dev     # interfaccia su :5173
scripts/check.sh                              # test backend, lint, build e E2E (backend avviato su :8000)
```

- Gli E2E creano o sbloccano la cassaforte del database di sviluppo con `E2E_VAULT_PASSWORD`
  (predefinita `password-e2e-123`).
- Le GitHub Actions non si usano: la verifica è sempre locale con `scripts/check.sh`.
- Dopo una modifica ai modelli: `uv run alembic revision --autogenerate -m <nome>`.
