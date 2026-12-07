# Errori I2: fedeltà con la provenienza

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| I2-1 | Prima versione di `provenance`: libera era la frase che cominciava con una cortesia, e il `ref` bastava che ogni parola stesse in una voce qualsiasi. Bocciata in revisione: «Sono entusiasta di candidarmi dopo dieci anni come saldatore in Fincantieri» passava (cortesia in apertura, numero in lettere), numeri e ruoli di voci diverse davano un `ref`, e su una lettera vera di 12 righe 7 frasi vere si bloccavano (data, oggetto, «Egregio Dott. Rossi,» spezzato dopo «Dott.») | Grave | Invio I2 | Un riconoscitore di fatti si scrive sugli appigli (numero anche in lettere, nome, ruolo, competenza, titolo) in qualunque punto della frase, con tutti gli appigli di lavoro e studio nella stessa voce; si prova su una lettera vera intera e sugli esempi inventati. Controllo: `backend/tests/cv/test_provenance_facts.py` e le guardie I2 di `scripts/mutazioni.py` |
