# Lezioni: script
- Git Bash e Windows: argomenti che iniziano con `/` con `MSYS_NO_PATHCONV=1` e script in forma `C:/…`; percorsi dentro URL o JSON con `cygpath -m` (221, 223, 380).
- Database di prova in un percorso relativo, mai `/tmp` dentro un URL; up, down, up con variabili finte e percorso Windows (89, 400).
- Lo script imposta da sé le variabili di prova; se nasconde l'uscita stampa almeno l'errore (81, 229).
- Un passo si salta solo guardando il risultato vero; ogni passo con impronta passa da una sola funzione (490, 491).
- Un rapporto lanciato con un filtro va in un file a parte (547).
- Server di prova: `127.0.0.1`, porta controllata libera, log salvati tra gli artefatti quando fallisce (629, 654).
- Misure e schermate: origine ammessa dal backend, cassaforte sbloccata, e la misura deve vedere il problema noto sul «prima» (224, 246, 249, 253).
- PowerShell provato anche su Linux: `-Force` sui file che iniziano con il punto (471).
- File scritto da Python per un altro programma: `newline="\n"`, e chi legge divide con `\r?\n` (795).
