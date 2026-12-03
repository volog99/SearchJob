# Prova reale dell'utente: note e pacchetti di modifiche

Iniziata il 03/12/2026. L'utente prova SearchJob sul PC e segnala problemi e idee; la regia le discute,
le scrive qui e, quando ci sono abbastanza voci decise, le fa partire in un pacchetto (una PR per zona
dell'app, in parallelo se i file sono disgiunti). Un errore che blocca la prova si corregge subito.
Le funzioni nuove passano dal flusso in 6 fasi (`docs/ottimizzazione/processo-di-lavoro.md`).

Stati: **decisa** (pronta per il pacchetto), **da discutere**, **in lavoro** (PR #), **fatta** (PR #, da verificare),
**verificata** (l'utente ha controllato).

## Errori

_(nessuno ancora)_

## Modifiche piccole

_(nessuna ancora)_

## Funzioni nuove

### F1. Modello consigliato per ruolo: qualità sufficiente al minor costo — decisa (A, B, C) il 03/12/2026
**Pagina:** Impostazioni → AI. **Segnalazione:** in ogni ruolo il consigliato è `claude-opus-5-5`; l'utente
vuole che, aggiungendo un provider, i suoi modelli siano riconosciuti e che per ogni ruolo venga consigliato
il migliore per qualità e costo.

**Situazione misurata** (provider collegati: Anthropic, DeepSeek, OpenRouter; livello «bilanciato»; nessuna
scelta manuale per ruolo; `ai/recommend.py` con i voti di `catalog/models.yaml`):
- 11 ruoli forzati a «economico» → Haiku (corretto);
- 9 ruoli in «bilanciato» → sempre Opus (pesi 2:1 qualità/prezzo: un punto di qualità batte un prezzo 10× più alto);
- DeepSeek e OpenRouter non vincono mai (es. DeepSeek V4 Pro: ragionamento 8, 1,77 €/Mtok; Opus: 10, 17,87 €/Mtok);
- un solo voto per categoria (estrazione/ragionamento/scrittura), stimato a mano; nessuna soglia per ruolo;
- i modelli dei provider collegati che non sono nel catalogo non hanno voto né prezzo e non entrano nel confronto.

**Decisioni dell'utente:**
- **A. Qualità minima per ruolo.** Ogni ruolo dichiara in `roles/<ruolo>/role.yaml` la qualità che gli basta
  (proposta: valutatore 8, CV/lettere 9, assistente 8; i ruoli di massa restano economici). Consiglio principale =
  il modello più economico che la raggiunge; accanto «il migliore» come alternativa. Opus resta scelta dell'utente.
  Effetto atteso con i provider attuali: valutatore e colloquio → DeepSeek V4 Pro (~10× meno), CV e lettere → Sonnet (½).
- **B. Modelli nuovi segnati.** Collegando un provider, i modelli fuori catalogo compaiono come «non valutato»,
  con il prezzo dal listino del provider quando c'è.
- **C. Voti aggiornabili da fonti pubbliche** (classifiche di qualità e listini prezzi), con data dell'ultimo
  aggiornamento. Scelta dell'utente: si fa anche questa.

**Riuso da verificare (fase 2):** l'API pubblica dei modelli di OpenRouter (`/api/v1/models`) dà prezzi e
contesto di moltissimi modelli: utile per B e per i prezzi di C. Per la qualità: classifiche pubbliche
(LMArena, Artificial Analysis) — licenza e termini da controllare prima di leggerle in automatico.

**Vincoli:** nessun campo obbligatorio (ruolo senza soglia = comportamento attuale); nessuna dipendenza nuova;
test con provider finti; privacy invariata (DeepSeek è cloud: `pseudonymize()` vale già).

## Dubbi

_(nessuno ancora)_
