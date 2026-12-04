# Ricerca UX — SearchJob ordinato, denso e «non da AI»

Data: 03/12/2026. Solo PC. Base: `docs/design/guida-stile.md` (Grafite e ambra) e layout approvato
(`anteprima-layout.html`, campi `neu`/`neuP`). Le board del mockup non le ho lette (risparmio token): le proposte
partono dal layout approvato. Fonti di qualità diversa: NN/g, Baymard, Few, documentazione ufficiale (Linear,
Attio, Microsoft, GNOME, VS Code) = solide; blog e wiki sull'«AI slop» = opinione condivisa, non standard.

## A. Regole operative

1. **Una sola domanda per pagina, la risposta in alto.** Ogni pagina apre con ciò che serve per decidere oggi
   (Pannello: «Da fare»; Obblighi: prossime scadenze). Few: un cruscotto si legge in una schermata senza scorrere.
   Fonte: https://www.thedataschool.co.uk/anh-vu/are-you-making-these-13-dashboard-design-mistakes/ —
   Applicazione: Pannello a 1366×768 deve mostrare totali + «Da fare» senza scroll; il resto sotto è ammesso.
2. **Colore forte solo sul numero o sulla riga che chiede attenzione.** Se tutto è evidenziato, niente lo è.
   Fonte: https://www.nngroup.com/articles/dashboards-preattentive/ — Ambra solo su azione primaria e su ciò che
   scade; i totali restano testo primario in mono, non quattro numeri colorati.
3. **Barre e posizione, non torte e aree.** Lunghezza e posizione si confrontano a colpo d'occhio, aree e angoli no
   (stessa fonte NN/g). Imbuto candidature = barre orizzontali con numero in mono a destra; niente ciambelle.
4. **Ogni numero con il suo confronto.** Un totale senza riferimento non dice nulla (Few, «inadequate context»).
   Fonte: https://www.thedataschool.co.uk/anh-vu/are-you-making-these-13-dashboard-design-mistakes-part-2 —
   «Candidature 14 · +3 questa settimana»; «Risposte 2 su 14 (14%)». Precisione minima: niente decimali inutili.
5. **Tabelle progettate per 4 compiti: trovare, confrontare, aprire un record, agire.** Fonte:
   https://www.nngroup.com/articles/data-tables/ — prima colonna = nome leggibile (ruolo · azienda), colonne in
   ordine d'importanza, intestazione fissa, filtri attivi ben visibili, selezione multipla con azioni in blocco.
6. **Dettaglio in pannello non modale, mai in finestra che copre la lista.** NN/g sconsiglia i modali per
   modifiche profonde: coprono i record vicini. Fonti: https://www.nngroup.com/articles/data-tables/,
   https://nngroup.com/articles/modal-nonmodal-dialog/ — Il `DetailSheet` di Candidature/Contatti non oscura lo
   sfondo e lascia scorrere la tabella; ↑/↓ passano al record successivo con il pannello aperto.
7. **Azioni di riga: al massimo due visibili, il resto in un menu; niente azioni solo al passaggio del mouse.**
   Fonte: https://www.nngroup.com/articles/data-tables/ — «Apri» + «Candidati», poi menu «⋯».
8. **Filtri: una barra, chip dei filtri attivi sopra la lista, «Azzera» sempre lì, conteggio risultati.**
   Fonti: https://baymard.com/blog/how-to-design-applied-filters, https://www.nngroup.com/articles/applying-filters/
   — Già nel layout (Annunci: «chip · Azzera»). Aggiungere «128 annunci · 3 filtri» a sinistra dei chip.
9. **Filtri principali aperti, il resto dietro «Altri filtri».** Fonte: https://baymard.com/blog/ecommerce-filter-ui
   — Mansione e Luogo visibili, stipendio/contratto/fonte/data in «Altri filtri» con il numero di quelli attivi.
10. **Viste salvate = filtri + ordinamento + colonne, con un nome.** Fonti: https://attio.com/help/reference/managing-your-data/views,
    https://linear.app/changelog/2020-07-29-filter-improvements — «Nuovi da oggi», «Sopra soglia, Milano»,
    «Da sollecitare»; vista modificata = «Salva modifiche · Ripristina», come Attio.
11. **Command palette (Ctrl K) come scorciatoia, non come sostituto del menu.** La navigazione visibile resta.
    Fonti: https://linear.app/changelog/2019-12-18-new-command-menu, https://blog.superhuman.com/how-to-build-a-remarkable-command-palette/,
    https://code.visualstudio.com/api/ux-guidelines/command-palette — Cerca pagine, record e comandi; ogni
    comando mostra la sua scorciatoia; sinonimi italiani («CV», «curriculum»).
12. **Scorciatoie solo per le azioni frequenti, mostrate nei tooltip e nei menu.** Fonti:
    https://www.nngroup.com/articles/ui-accelerators/, https://developer.gnome.org/hig/guidelines/keyboard.html,
    https://linear.app/changelog/2021-03-25-keyboard-shortcuts-help — Elenco cercabile con `?`; non più di ~15.
13. **Stati vuoti che spiegano cosa, perché, e il passo successivo.** E mai «vuoto» mentre i dati caricano.
    Fonte: https://nngroup.com/articles/empty-state-interface-design — Già in guida §7; aggiungere la regola
    «scheletro, poi vuoto», mai «0 annunci» durante la ricerca.
14. **Visibilità dello stato del sistema (euristica 1 di Nielsen).** Fonte:
    https://www.nngroup.com/articles/ten-usability-heuristics/ — Già forte (barra di stato, «Salvato alle 14:32»,
    pop-up «Dettagli della ricerca»). Tenere un solo posto per le attività lunghe: l'anello «Attività».
15. **Gerarchia per sottrazione: etichette più piccole e mute, il dato in risalto.** Fonte:
    https://www.refactoringui.com/previews/labels-are-a-last-resort — Nei dettagli coppie etichetta/valore:
    etichetta 12 muta, valore 14 primario; dove il valore si spiega da sé («€ 32.000 lordi») niente etichetta.
16. **Riconoscere invece di ricordare (euristica 6).** Fonte: https://www.nngroup.com/articles/ten-usability-heuristics/
    — Nei moduli, valori recenti e suggeriti (mansioni ESCO, città già usate); nella palette, «Recenti» in cima.
17. **Un elenco «Oggi» calcolato, non compilato a mano.** Things fa comparire le cose in «Oggi» dalla data di
    inizio. Fonte: https://apps.apple.com/us/story/id1390028519 — «Da fare» nasce da scadenze (Obblighi),
    solleciti dovuti, colloqui, annunci nuovi sopra soglia; si sposta a domani con un tasto.
18. **Solleciti con data: una settimana dopo l'invio, poi due.** Fonte:
    https://help.tealhq.com/en/articles/14435727-how-to-track-your-job-applications — Ogni candidatura «Inviata»
    genera «Sollecita il 10 dic» in «Da fare»; colonna «Prossimo passo» nella tabella.
19. **Confronto: colonne vicine, prima colonna fissa, differenze evidenziate.** Fonti:
    https://www.nngroup.com/articles/data-tables/, https://www.nngroup.com/topic/tables/ — CompareTable unica
    (già prevista); aggiungere «Mostra solo le differenze».
20. **Decorazione zero: ogni elemento deve portare un dato.** Few («unnecessary decoration») e
    https://www.mintlify.com/pbakaus/impeccable/concepts/anti-patterns — niente icone ornamentali nelle schede,
    niente grafici senza dati veri (stato vuoto testuale al posto di un grafico piatto).
21. **Tastiera completa su desktop: Tab, frecce nelle liste, Invio apre, Esc chiude.** Fonte:
    https://learn.microsoft.com/windows/win32/uxguide/inter-keyboard — j/k o ↑/↓ nelle tabelle, focus visibile
    (guida: anello 2 px), Esc chiude prima il livello più alto.
22. **Coerenza (euristica 4): stesso componente, stesso posto, stessa parola.** Fonte:
    https://www.nngroup.com/articles/ten-usability-heuristics/ — Già nel layout (un DetailSheet, una CompareTable,
    linguette nello stesso posto). Aggiungere un glossario: «Annuncio» (fonte), «Candidatura» (inviata),
    «Offerta» (ricevuta) — mai scambiati.

**Dove le fonti non concordano.**
- *Palette vs menu:* Linear/Superhuman ne fanno il cuore; NN/g e Binary Ninja ricordano che è poco scopribile.
  Scelta: palette + menu laterale sempre visibile.
- *Densità:* Few vuole tutto in una schermata; Refactoring UI e i blog anti-slop chiedono «progressive disclosure».
  Non è contraddizione: una schermata per decidere, il dettaglio su richiesta.
- *Strisce zebrate:* NN/g le cita come aiuto alla lettura; molti design system scuri le evitano. Su sfondo
  `#1B1A17` meglio un hover di riga e bordi sottili; zebra solo nelle tabelle larghe (Confronto).
- *Bordo sinistro colorato:* un articolo anti-slop lo indica come «segno da AI»; la guida lo usa per gli avvisi
  (3 px). Va bene se resta solo sugli avvisi con causa e azione, mai sulle schede normali.
- *Font:* i blog dicono «cambia Inter». IBM Plex lo fa già: nessuna azione.
- Le pagine Huntr/Teal oltre al centro assistenza Teal vengono da siti di recensioni: le uso solo come idee.

## B. Segni da AI da togliere e segni umani da mettere (verificabili su una board)

Da togliere (se una board ne ha uno, si corregge):
1. Riquadri identici in griglia 3×N con icona nel quadratino colorato sopra il titolo.
2. Gradienti, bagliori, vetro smerigliato, `blur`, ombre su schede ferme.
3. Emoji o «✨» come icone; icone senza testo che non hanno un significato univoco.
4. Titoli e testi generici: «Benvenuto», «La tua dashboard», «Gestisci tutto in un unico posto», «Nessun dato».
5. Numeri tondi e finti (100, 1.000, 50%) e nomi tipo «Acme», «John Doe», «Lorem».
6. Tutte le schede alte uguali, stesso raggio, stessa spaziatura, nessuna più importante delle altre.
7. Badge ovunque: più di 2 badge per riga o badge per informazioni che non cambiano.
8. Grafici decorativi (sparkline senza asse né valore, ciambelle con 2 fette).
9. Testi tutti centrati, intestazioni di sezione in pillola, CTA ripetute in ogni riquadro.
10. Ogni sezione con lo stesso pulsante «Vedi tutti» anche dove non c'è altro da vedere.
11. Colori di stato senza testo; viola/indaco qualsiasi (non esiste nella palette).
12. Stati che mancano: board senza vuoto, errore e attesa.

Da introdurre (devono vedersi sulla board):
1. Dati del dominio veri e italiani: «Magazziniere carrellista · Rossi Logistica · Lodi · CCNL Logistica liv. 5 ·
   € 1.650 netti», «Convocazione CPI Milano · 12 dic, 9:30 · porta DID e documento», «Indeed · 42 raccolti · 7 nuovi».
2. Numeri irregolari e plausibili in mono (37, 1.284, 2 h 14 min), date «12 ott», orari «14:32».
3. Gerarchia netta: una cosa grande per pagina (h1 + un numero o un elenco), il resto più piccolo e muto.
4. Asimmetria motivata: colonne 7+5 o 8+4, il lato largo per ciò che si legge, lo stretto per il contesto.
5. Microcopy col passo successivo e la causa: «Indeed non risponde da 3 tentativi · Riprova alle 15:10».
6. Dettagli che solo chi fa questo lavoro conosce: patto di servizio, scadenza DID, settimane di NASpI, invio
   con limite giornaliero (già: «Invii oggi 3/20»), CCNL e livello, distanza in minuti di treno.
7. Righe che differiscono: candidature con 0, 1 o 3 note; un'azienda senza sito; un contatto senza email.
8. Scorciatoie scritte accanto ai comandi (`N` nuova, `/` cerca, `Ctrl K`) in mono piccolo muto.
9. Un solo colore che «parla» per schermata (ambra per l'azione); il verdeacqua solo dove ha lavorato l'AI.
10. Allineamenti da strumento: numeri a destra, colonne con larghezze diverse, testo tagliato con «…» e tooltip.
11. Tracce d'uso: «Ultima modifica 2 giorni fa», «Aperto 3 volte», ordinamento attivo con freccia sulla colonna.
12. Un difetto onesto mostrato: un dato mancante come «—» con «Aggiungi», non nascosto.

## C. Modifiche per pagina (sopra il layout approvato, non al suo posto)

**Cornice**
- «Cerca ovunque» = palette Ctrl K (pagine, record, comandi, Recenti); scorciatoia scritta nel campo.
- Barra laterale: conteggi solo dove chiedono un'azione («Candidature 3» = da sollecitare), non totali.
- Barra di stato: aggiungere a destra «? scorciatoie».
- Gruppi della barra laterale in 3 blocchi fissi: Lavoro (Pannello, Annunci, Candidature, Aziende, Contatti) ·
  Io (Profilo, Crea CV, Obblighi) · Sistema (Collegamenti, Impostazioni…).

**Pannello**
- «Da fare» calcolato (regola 17), ordinato per scadenza, ogni riga con verbo e data: «Sollecita Rossi
  Logistica · inviata 26 nov» con «Fatto» e «Domani».
- Totali con confronto (regola 4); nessun colore sui totali salvo ciò che è in ritardo.
- «Attività recente» e «Mansioni» più basse e mute: sono contesto, non decisioni (asimmetria voluta).

**Annunci**
- Viste salvate come linguette sopra la barra filtri («Tutti · Nuovi da oggi · Sopra soglia · Salvati»).
- Conteggio risultati + chip attivi sulla stessa riga; «Altri filtri (2)».
- Lista: per riga punteggio in mono a sinistra, titolo, azienda · luogo · distanza, fonte e data mute; massimo
  due badge (es. «Nuovo», «AI 82»).
- Tasti: ↑/↓ cambia annuncio nel dettaglio fisso, `S` salva, `X` seleziona per il confronto.

**Confronto**
- Interruttore «Solo differenze»; valore migliore per riga in testo primario, gli altri muti (niente verde/rosso).
- Righe raggruppate: Paga · Luogo e tragitto · Contratto · Requisiti · Valutazione AI.

**Candidature**
- Colonna «Prossimo passo» con data (sollecito, colloquio) e ordinamento predefinito su quella.
- Bacheca: colonne fisse per fase con conteggio; scheda con giorni nella fase («da 9 giorni»).
- Selezione multipla con «Cambia stato» e «Archivia» in barra in basso.

**Risultati**
- Imbuto a barre orizzontali con percentuale di passaggio fra fasi; una frase sopra che lo legge
  («Su 14 invii, 2 risposte: la fonte migliore è Indeed»), testo calcolato, non generato a caso.
- Periodo con confronto al periodo precedente.

**Offerte**
- Stessa CompareTable con righe «Netto mensile stimato», «Tragitto», «Scadenza per rispondere» in cima.
- Scadenza della risposta anche in «Da fare» del Pannello.

**Aziende**
- Colonne: nome, settore, città, annunci aperti, candidature, ultimo contatto; prima colonna fissa.
- «Da inviare · 12»: il contatore di invio («3/20») diventa disabilitato con motivo quando si arriva al limite.

**Contatti**
- Ultimo contatto e «da ricontattare il…» come colonne; ordinamento su quella.
- Nel DetailSheet, storia unica (email, chiamate, note) in ordine di tempo.

**Crea CV**
- Sopra l'anteprima, riga di stato: «Modello Classico · 1 pagina · ATS 86/100 · 2 avvisi» cliccabile verso la linguetta ATS.
- Ogni avviso ATS punta alla sezione dell'editor (clic = scroll e focus).

**Profilo**
- «Da sistemare» con conteggi e ordine fisso (proposte, lacune, aggiunte), ciascuna con «Accetta/Scarta» in riga.
- Campi vuoti mostrati come «—  Aggiungi», non nascosti (nessun campo obbligatorio).

**Preferenze**
- Indice con un puntino accanto alle sezioni modificate e non salvate.
- Sotto ogni sezione una riga di effetto: «Con questi filtri: circa 140 annunci nell'ultima settimana».

**Obblighi**
- Prossime scadenze con giorni mancanti in mono («tra 4 gg») e cosa portare.
- Calendario con le sole date che contano; clic su un giorno filtra Convocazioni e Registro.
- Registro attività esportabile come prova per il CPI (PDF), pulsante secondario.

**Errori**
- Raggruppare errori uguali («Indeed: timeout · 6 volte · ultima 14:02») con espansione.
- Ogni errore con causa in italiano e un'azione («Riprova», «Apri collegamento»).

**Collegamenti**
- Ogni collegamento in riga: stato, ultima sincronizzazione, prossima, «Prova ora»; niente griglia di riquadri con logo.

**Impostazioni**
- La ricerca nel menu filtra anche le singole voci e le evidenzia nella sezione.
- In fondo a ogni sezione, «Ripristina predefiniti di questa sezione».

**Componenti**
- Per ogni componente gli stati affiancati (normale, hover, focus, disabilitato con motivo, attesa, errore):
  serve da controllo anti-slop.

**Utenti**
- Colonne: nome, ruolo, ultimo accesso, stato; azioni in menu «⋯»; conteggio in intestazione.

## D. Funzioni trasversali

| Funzione | Nel layout approvato? | Nota |
|---|---|---|
| Ricerca globale | Sì («Cerca ovunque» nella Cornice) | Farla diventare palette Ctrl K con comandi |
| Command palette Ctrl K | No, solo ricerca | Pagine, record, comandi, Recenti, scorciatoie scritte |
| Elenco scorciatoie `?` | No | Finestra cercabile, ~15 tasti |
| Viste salvate | No | Annunci, Candidature, Contatti, Aziende |
| Barra filtri unica con chip e Azzera | Sì (Annunci, Candidature, Contatti, Errori) | Aggiungere conteggio risultati |
| DetailSheet unico | Sì | Renderlo non modale + ↑/↓ |
| CompareTable unica | Sì | «Solo differenze» |
| Stati vuoti con azione | Sì (guida §7) | Regola «scheletro prima del vuoto» |
| Avvisi in coda «+2 altri» | Sì | — |
| Attività / barra di stato | Sì | Unico posto per i lavori lunghi |
| «Da fare» calcolato con solleciti | Parziale («Da fare» c'è) | Generarlo da scadenze e solleciti |
| Azioni in blocco | No | Candidature, Annunci, Contatti |
| Annulla dopo azione (toast «Annulla») | Parziale (toast con un'azione) | Preferire «Annulla» alla conferma per azioni reversibili |
| Colonne mostrate/nascoste | No | Con conteggio «2 colonne nascoste» (NN/g) |
| Esporta | Sì (Annunci) | Estendere a Candidature e Registro obblighi |

Fonti principali: nngroup.com (data-tables, dashboards-preattentive, applying-filters, empty-state-interface-design,
ui-accelerators, modal-nonmodal-dialog, ten-usability-heuristics), baymard.com, thedataschool.co.uk (riassunti di
Few), refactoringui.com, linear.app/changelog, attio.com/help, help.tealhq.com, blog.superhuman.com,
code.visualstudio.com, learn.microsoft.com, developer.gnome.org, world.hey.com/kostac, github.com/Laith0003/ux-skill.
