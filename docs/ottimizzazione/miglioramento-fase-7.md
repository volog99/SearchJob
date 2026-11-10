# Piano di miglioramento — Fase 7 (verifica finale), 10/11/2026

Prova guidata nel browser (Playwright) su backend e frontend locali, con DB SQLite di prova nella cartella
tmp del job, un profilo finto (Mario Finti) e una chiave API finta. Nessuna chiamata AI reale.

## Pagine
| Pagina | Esito | Problemi trovati | Stato |
|--------|-------|------------------|-------|
| Login, Benvenuto (onboarding) | carica | passo 2: «Conta solo l'uso…» compare prima che esista una chiave | da sistemare (piccolo, testo) |
| Dashboard | carica | «30 giorni» senza effetto visibile con zero dati (atteso) | ok |
| Profilo | carica | avviso «Completa il profilo» con link a /profilo stesso; «Mancano: nome» si riferisce alla scheda personale, non al nome del profilo | link corretto; testo ambiguo da rivedere |
| Preferenze | carica, salva (toast «Preferenze salvate») | «1.400,50» salvato come `null`, campo con `NaN` (avviso React) | corretto (`typedNumber`) |
| Annunci | carica | «Ultima ricerca: raccolti → …» vuoto senza nessuna ricerca; testo vecchio «arriva nella Fase 2» nel dialogo | corretti |
| Risultati | carica | badge «Lunghezza della lettera» attaccato a «dati ancora insufficienti» (manca il separatore) | da sistemare |
| Candidature, Contatti, Appunti, Notifiche, Assistente | caricano, dialoghi funzionanti, CSV vuoto scaricato | — | ok |
| Errori | carica vuota: «Nessun errore registrato.» / «Nessuna regola attiva.» | — | ok |
| Admin | carica | etichetta inglese «Set Password» nel dialogo nuovo utente | corretto + test `italian-text` |
| Impostazioni → Chiavi API | carica | la chiave salvata non compariva (codice gruppo vs titolo); saldo AI mostrato come «Saldo: inserisci il credito caricato» e non «—» (scelta di `balanceText`) | lista corretta; saldo da decidere |
| Impostazioni → AI (ruoli, configurazioni) | carica, configurazione «Economica di prova» salvata, Valutatore su chiave DeepSeek + modello scritto a mano salvato | «Consigliato: nessun modello adatto» per tutti i ruoli con sola chiave DeepSeek (il catalogo non ha modelli deepseek/mistral/openrouter); nome «Deepseek» invece di «DeepSeek» | da sistemare (catalogo, grande) |
| Impostazioni → Ricerca (fonti) | carica, Gazzetta e Adzuna attivate e salvate | Adzuna si attiva senza chiave e senza avviso; nome e descrizione uguali («Annunci aggiunti a mano» due volte) | da sistemare |
| Altre sezioni delle Impostazioni (generale, connettori, notifiche, candidature, sicurezza, avanzate), Aziende, Connettori | caricano | — | ok |

Nessuna pagina bianca, nessun errore JavaScript in console (un `ERR_CONNECTION_REFUSED` passeggero era
dovuto al ricaricamento del dev server durante il lint).

## Costo AI di un giro tipico (stima, nessuna chiamata reale)
Giro = controllo del profilo (Revisore) + valutazione di 20 annunci (Valutatore a lotti, `BATCH_SIZE = 10`)
+ analisi approfondita dei 3 sopra soglia (Valutatore). ~4 caratteri per token, prezzi da `catalog/models.yaml`.

| Chiamata | Input (caratteri) | Token in | Token out | Volte |
|----------|-------------------|----------|-----------|-------|
| Revisore | system 1030 + skill 533 + scheda ~3000 + 2 documenti ~8000 | 3141 | 400 (≤ 8 rilievi) | 1 |
| Valutatore a lotti | system 1819 + profilo e preferenze ~3500 + 10 annunci × ~1800 (descrizione tagliata a 1500) | 5830 | 1500 (10 × fit, 3 pro, 3 lacune, requisiti) | 2 |
| Valutatore approfondito | system 2660 + contesto ~3500 + annuncio ~3000 | 2290 | 400 | 3 |
| **Totale** | | **21 670** | **4 600** | |

| Configurazione | Modelli | Costo stimato del giro |
|----------------|---------|------------------------|
| Economica | gpt-5-mini (0,25 / 1,9 €/M) | **0,014 €** |
| Economica | gemini-2.5-flash (0,3 / 2,4) | 0,018 € |
| Economica | haiku-5-5 (0,9 / 4,5) | 0,040 € |
| Qualità | sonnet-5-5 per tutto (3 / 14) | **0,13 €** |
| Qualità | sonnet-5-5 + opus-5-5 per l'approfondita | 0,27 € |
| Massima | opus-5-5 per tutto (14 / 70) | 0,63 € |

Obiettivo «sotto 1 €» rispettato in tutte le configurazioni, anche con margine 50 % sulla stima dei
caratteri. Calcolo ripetibile: `costo.py` nella cartella tmp del job (non nel repo). Non conteggiati:
tentativi ripetuti per risposta troncata (il lotto si dimezza) e il Correttore, che parte solo con errori.

## Non verificato e perché
- E2E completi con `scripts/check.sh`: non eseguiti, senza `.env` (non letto né creato per regola).
- Suite pytest completa: non eseguita, memoria scarsa (~3 GB liberi) e altri agenti al lavoro.
- Saldo reale delle chiavi e ricerca vera sulle fonti: servono chiavi reali, vietate in questa verifica.
- Flussi CV e invio candidatura: richiedono un modello AI vero (o il provider finto, coperto dai test).

## Consumo di questa verifica
| Task | Chi | Chiamate | Tentativi ripetuti |
|------|-----|----------|--------------------|
| Prova guidata, 6 correzioni con test, stima costi, documento | agente | ~110 | `export` respinto dalla guardia del worktree; comandi con `.env` negati; screenshot fuori dal repo impossibili (finiti nella radice del repo principale, spostati); output del lint troppo lungo |

## Sprechi trovati e ottimizzazioni applicate
- L'output di `bun run lint` (avvisi di fine riga) ha riempito il contesto: si filtra sempre con `| tail`.
- I comandi composti (`cd …; …`, `export X=$(…)`) vengono respinti nel worktree: script in un file e
  comandi semplici.
- Regole nuove 119–124 in `errori.md`.
