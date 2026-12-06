# Migliorie e scostamenti dalla spec: finestra del collaudo

Ogni voce: cosa, com'era (spec), cosa è stato cambiato, perché e la prova.

## Tappa F4: script della sessione e pagina pubblica

### 1. Dove lo script trova il registro
- **Cosa:** `scripts/collaudo.py` legge il registro da `--registro` o da `SEARCHJOB_COLLAUDO_DIR`; senza nessuno dei due
  dice «Registro non indicato».
- **Com'era:** la spec non lo dice (solo «la chiave sta in `<registro>/.chiave-carlo`»).
- **Perché:** lo script non importa `searchjob`, quindi non può calcolare il percorso di serie `<dati>/collaudo`.
- **Prova:** `test_missing_key_and_registry`.

### 2. `copia` non chiama il server
- **Cosa:** `copia` fa lo zip del giro con il numero più alto trovato su disco in `<registro>/giri/`, senza chiave né
  server (nome `<giro>-<data>.zip`); il file `.chiave-carlo*` non entra mai nello zip.
- **Com'era:** «zip del giro in `<registro>/copie/`», senza dire come si sceglie il giro.
- **Perché:** funziona anche a copia spenta (è il momento in cui serve) e non espone nulla di nuovo.
- **Prova:** `test_copia_zip_without_key`.

### 3. Schema di `pubblica`: `saltata` e `pr`
- **Cosa:** `stato` e `capo` usano ✅ ❌ ⏸ (attesa e bloccata) come oggi, «saltata» e «tolta» in lettere e «da fare»;
  `pr` è l'elenco ordinato dei numeri di PR del difetto e di «dopo la PR», di tutte e due le colonne.
- **Com'era:** «stessi valori di oggi» e «`pr` (numeri)»; `saltata` e `bloccata` non esistevano nella checklist
  vecchia.
- **Perché:** la pagina li deve distinguere da «da fare» (`saltata` conta come fatta, `bloccata` no, come in spec).
- **Prova:** `test_pubblica_schema_and_no_spy` (insieme chiuso di campi, stringa-spia assente dal file).

### 4. Pagina di claude.ai
- **Cosa:** due colonne «Carlo» e «Capo» e una colonna «PR» (`#134 #140`); nelle cifre in alto «provate dal capo»;
  «saltata» e «tolta» contano come provate.
- **Com'era:** una colonna «Esito» sola.
- **Perché:** la spec chiedeva la colonna del capo e i numeri di PR.
- **Prova:** il JavaScript della pagina passa `node --check`; la prova a occhio è nella prova reale della regia.

### 5. Nomi copiati dal backend
- **Cosa:** intestazione, nome del file della chiave, esiti, gravità, cause, motivi e percorso delle rotte sono
  costanti nello script; un test le confronta con quelle del backend.
- **Com'era:** (richiesta dell'incarico, non della spec).
- **Prova:** `test_names_match_backend`.
