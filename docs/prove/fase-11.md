# Prove a mano — Fase 11

1. **Foto storta dal telefono:** carica la foto (anche HEIC) di un attestato fatta di traverso. Il testo deve
   essere letto e il nome dell'archivio deve contenere tipo e scadenza.
2. **AI locale per le foto:** con Ollama e `qwen3-vl:8b`, carica una foto sfocata. Nella finestra «Dati trovati»
   la qualità dice «Foto letta con l'AI locale».
3. **PDF misto e ZIP:** carica un PDF con una pagina scansionata e uno ZIP con tre documenti. La finestra mostra un
   riquadro per documento; «Annulla» e «Accetta» funzionano sul posto.
4. **Fronte e retro:** carica le due foto della carta d'identità a poca distanza. Nell'archivio risultano unite.
5. **Dati sanitari:** carica un verbale di invalidità finto. Categoria «Salute», nessuna chiamata AI cloud (nel
   registro AI non compare).
6. **Studio «Crea CV»:**
   - cambia titolo e profilo: l'anteprima si aggiorna;
   - trascina «Profilo» sotto «Competenze» e nascondi «Lingue»;
   - «Genera PDF e DOCX»: il controllo finale deve essere 100/100 con «ATS essenziale».
7. **Controllo ATS reale:** incolla il PDF generato in un controllo ATS online gratuito e confronta parole e
   sezioni lette.
8. **Rafforza il CV:** rispondi a 2 domande con numeri veri. I punti proposti usano solo quei numeri.
9. **«Lo so fare»:** su una parola mancante, poi prepara un colloquio: il coach propone una domanda per
   dimostrarla.
10. **PDF scansionato lungo:** con Ollama e `qwen3-vl:8b`, carica un PDF scansionato di 10 pagine. L'avanzamento
    dice «pagina n di 10» e la finestra «Dati trovati» mostra «Pagine scansionate lette con l'AI locale».
11. **Stime:** i pulsanti AI («Rafforza il CV», «Indaga», lettera, colloquio, corsi) mostrano il costo. Con un
    modello locale scelto dicono «gratis, sul PC».
12. **Lingue e patenti:** nel Profilo aggiungi «English» (diventa «Inglese») e una patente D1E.
13. **Preferenze senza «Salva»:** cambia un valore, aspetta «Salvato ✓» e ricarica. Il Supporto Formazione e
    Lavoro si imposta in Obblighi.
