# Monitor in tempo reale: retrospettiva (05/12/2026)

Quattro tappe, quattro PR (#110, #116, #117 e M4) in un giorno. Voci negli `errori-monitor-*.md`: M1 10, M2 7, M3 6,
M4 3.

## Che cosa è costato
- **M2 e M3 in parallelo con un contratto a due lati** (i nomi dei lavori): il test di confronto stava in M2, le
  etichette nuove in M3. Ognuna era verde da sola; insieme il test è rosso. Lo ha chiuso M4.
- **Prova reale non eseguibile come scritta:** il piano chiedeva finestra nel browser e lettura con Ollama nella
  stessa sessione, ma sul PC non girano insieme (J2-9). Le schermate sono arrivate in un secondo giro, dopo la
  decisione di Carlo: basta che Ollama non abbia modelli caricati.

## Da applicare
- Due tappe parallele che toccano i due lati di un test di contratto: la seconda a unirsi fa il merge di `main` e
  rilancia la CI prima di unire.
- Nei piani la prova reale si scrive in due passi separati: prima i modelli sul PC, poi (Ollama chiuso) il browser.

Token per tappa non misurati qui (`scripts/token_audit.py` sulla sessione di regia).
