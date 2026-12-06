# Migliorie rispetto al prototipo: palette e firma

Formato: dove, com'era nel prototipo, cosa cambia, perché, prova.

| Dove | Prototipo | Nell'app | Perché | Prova |
| --- | --- | --- | --- | --- |
| Barra laterale, in fondo | nessuna firma | riga piccola «SearchJob · di Volodymyr Ryzhuk» sotto l'utente, testo terziario (`text-muted-foreground`, 12 px), in ogni pagina; con la barra ridotta a icone il testo resta per gli screen reader (`sr-only`) | richiesta del capo, 06/12/2026 | `palette-firma.test.tsx`, `palette.spec.ts`, `contrasto-pagina.mjs` (0 testi sotto il minimo, più basso 7,63), schermate `docs/prove/ridisegno/palette/` |
| Impostazioni o Aiuto, «Informazioni» | la sezione non esiste | nessuna: né Aiuto né Impostazioni hanno una sezione «Informazioni», e crearla sarebbe una funzione nuova non richiesta; la firma resta nella barra laterale (README, AUTHORS e metadati sono della PR #166) | la ripetizione era «se esiste» | codice |
| Palette, Invio subito dopo la scrittura | non specificato | i risultati del server si mostrano solo se sono della query scritta adesso (`hitsFor`); nell'attimo prima della risposta Invio sceglie tra pagine e azioni locali, mai un risultato di una query vecchia. Nessun ritardo fisso | difetto vero: «assistente» + Invio apriva «Impostazioni › Account e sicurezza» (errore P-1) | `palette-firma.test.tsx`, `palette.spec.ts` |
