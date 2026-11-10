# Ricerca di riuso — lavori rimandati (10/11/2026)

| Bisogno | Scelta | Licenza | Come |
|---|---|---|---|
| Nomi italiani delle lingue | CLDR `cldr-localenames-full` (`it/languages.json`) | Unicode-3.0 | Solo i nomi, copiati in `catalog/lingue.yaml` con la citazione; niente dipendenza a runtime |
| Categorie di patente | Art. 116 Codice della Strada (Normattiva) | testo di legge | Elenco e descrizioni brevi in `catalog/patenti.yaml` |
| Salvataggio automatico | `use-debounce` (`useDebouncedCallback`, con `flush`) | MIT, nessuna dipendenza | `bun add use-debounce@10.0.3` |
| Stima del costo | Prezzi già nel catalogo dei modelli (`catalog/models.yaml`) e storico `AiCall` | interno | Nessuna libreria nuova (LiteLLM e simili non servono) |
| Pagine dei PDF in immagine | pypdfium2 (già usato in D1) | Apache/BSD | Stessa funzione di disegno di `readers/pdf.py` a 200 DPI |
| Lettura delle immagini | `documents/vision.py` + qwen3-vl su Ollama (Fase 11) | Apache | Riuso diretto |

Fonti:
- [cldr-localenames-full (npm)](https://npmjs.com/package/cldr-localenames-full)
- [use-debounce (jsDocs)](https://jsdocs.io/package/use-debounce)
- [Categorie di patente (SicurAuto)](https://www.sicurauto.it/guide-utili/patenti-di-guida-quali-sono-e-quando-servono/)

Il testo ufficiale da verificare è l'art. 116 del Codice della Strada.
