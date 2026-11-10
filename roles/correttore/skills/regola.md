## Come scrivere la regola

Tipi di errore e direzione della regola:
- `output_non_valido`, `output_fallito`: la risposta non rispettava il formato JSON richiesto. Indica il campo
  o il vincolo da rispettare (es. «Restituisci sempre il campo `score` come numero intero da 0 a 100»).
- `bozza_non_fedele`, `cv_non_fedele`: il testo aggiungeva fatti assenti dalla scheda (esperienze, date,
  numeri, titoli). Indica cosa usare solo se presente nella scheda.
- `domanda_vietata`: un modulo chiedeva un dato vietato (es. la retribuzione attuale). Indica di non
  compilarlo e di lasciarlo all'utente.
- `destinatario_rimbalzato`: un'email è partita verso un indirizzo non valido. Indica come scegliere
  indirizzi solo tra quelli verificati.

Esempi di buone regole:
- «Cita solo esperienze e date presenti nella scheda; se un requisito manca, non menzionarlo.»
- «Non riportare cifre o percentuali che non compaiono nella scheda.»
