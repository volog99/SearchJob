# Rifacimento grafico di SearchJob — spec (2026-11-10)

Stato: **approvata dal proprietario il 10/11/2026** — direzione A «Grafite e ambra», IBM Plex e le nove decisioni
di §11. Il codice si scrive seguendo il piano `docs/superpowers/plans/2026-11-10-rifacimento-grafica.md`.
Mockup (Anteprima UI): https://claude.ai/artifact/DUav8gvnioRtboeQ89ztnE (15 tavole: Pannello nelle tre direzioni
con la A segnata come scelta, pagine a 1366 px, telefono a 390 px, componenti e stati di attesa; l'artefatto
precedente, https://claude.ai/artifact/Wuuuofy6MsRDQ1S9Byktgn, resta lo storico del design chiaro). Riferimento
breve: `docs/design/guida-stile.md`. Ricerca di riuso: `docs/riuso/2026-11-10-rifacimento-grafica.md`.
Screenshot «prima»: `tmp/audit/design-prima/` (47 schermate, 1366×768 e 390×844).

## 1. Obiettivi, decisioni del proprietario e difetti attuali

### 1.1 Obiettivi
- Un'interfaccia **scura con tonalità colorate**, professionale, ordinata, comoda per l'uso quotidiano.
- Di alto livello e accattivante, che **non sembri fatta da un'AI**: la gerarchia la fanno tipografia e allineamenti,
  non gradienti e bagliori.
- Animazioni misurate (150–300 ms) e dettagli che la rendano riconoscibile.
- **Il proprietario sa sempre cosa sta succedendo**: ogni attesa ha un segnale visibile (barra, testo di stato,
  avanzamento), in ogni situazione.

### 1.2 Decisioni già prese (non si rimettono in discussione)
1. In questa fase solo spec e mockup. Codice e piano dopo l'approvazione.
2. Tre direzioni di tema scuro, disegnate sullo stesso Pannello, una accanto all'altra (§2.1 e mockup).
3. Solo tema scuro: il tema chiaro sparisce (§9.2).
4. Animazioni curate e misurate; tutto spento con `prefers-reduced-motion`; niente sfondi animati né effetti
   scenografici (§5).

### 1.3 Difetti visivi trovati negli screenshot «prima»
Elenco per pagina (riferimenti: `tmp/audit/design-prima/<pagina>-desktop.png` e `-phone.png`).

| # | Pagina | Difetto |
|---|---|---|
| 1 | Pannello | I tre riquadri numerici («Annunci rilevati 10») sono alti 180 px per tre righe di testo: il numero sta a metà con 60 px di vuoto sopra e sotto. Sul telefono tre schede = mezzo schermo vuoto |
| 2 | Pannello | La bolla dell'Assistente fluttua sopra i numeri dell'Imbuto («1 (17%» è coperto); sul telefono copre «Candidature inviate» |
| 3 | Pannello | Grafico «Andamento»: date all'americana («10-12», «11-01»), linea verde a picco verticale con tre serie su una scala sola, serie «Pertinenti» blu elettrico quasi invisibile sul nero |
| 4 | Pannello | «Da fare oggi» e «Migliori annunci nuovi» hanno altezze diverse affiancate; «Mansioni» e «Chiavi API» occupano tutta la larghezza con due righe di contenuto |
| 5 | Pannello | Le azioni principali sono link sottolineati nel testo («Avvia la ricerca», «aggiungine una nelle Impostazioni»), non pulsanti |
| 6 | Globale | Intestazione: «Profilo» + select nativo centrati, quattro icone a destra senza etichetta, badge «2» e «8» verde/rosso con numero bianco da 9 px illeggibile; il pulsante del menu laterale è grigio appena visibile |
| 7 | Globale | Barra laterale: etichette di gruppo («Oggi», «Io») in grigio da 11 px quasi uguali alle voci; «Aspetto» e «Utenti» mescolati con la navigazione; «Collegamenti» e «Impostazioni» senza gruppo; voce attiva solo con un fondo grigio |
| 8 | Globale | Due identità in conflitto: la guida di stile prescrive blu notte `#1F3A68` e Inter, l'app usa un primario verde-acqua e **nessun carattere caricato** (si vede il carattere di sistema: Segoe UI su Windows). Il tema scuro è il grigio neutro di shadcn senza tinta |
| 9 | Annunci | Il riquadro «La ricerca parte anche da sola…» e il modulo «Aggiungi annuncio» (link, textarea da 200 px) stanno **sopra** l'elenco: 500 px di scorrimento prima del primo annuncio |
| 10 | Annunci | Ogni annuncio è una scheda da 170 px con punteggio in cerchio colorato, quattro controlli impilati a destra e lo stato («✓ Candidatura inviata») disegnato come pulsante verde: 8 annunci = 1 700 px, sul telefono 5 633 px. Spunta e triangolo sono caratteri testuali (✓ ⚠) in verde e arancione accesi |
| 11 | Annunci | Sulla riga di «Annunci proposti» convivono «Scarica Excel/CSV» a sinistra e i filtri a linguette a destra: tre cose allineate a caso |
| 12 | Candidature | Le linguette «Candidature · Risultati · Offerte» stanno sopra il titolo h1 (gerarchia invertita); «Elenco/Bacheca» e «Vedi l'offerta» agli estremi opposti; avviso rosso a tutta larghezza con «Serve il tuo intervento:» in rosso acceso |
| 13 | Candidature | Tabella: date «06/11/2026, 14:48» a capo su due righe, colonna «Allegati» tutta «—», «Dettagli» in grassetto bianco come un'intestazione, badge di stato tutti grigi uguali («Ritirata», «Rifiutata», «Offerta», «Colloquio») |
| 14 | Profilo | h1 chilometrico («Mario Finti — Magazzino e logistica (profilo completo di prova)»); sotto, la riga delle azioni del CV e l'avviso arancione «CV non aggiornato» **prima** dei documenti; zona di trascinamento con bordo tratteggiato verde-acqua |
| 15 | Profilo | «Competenze richieste spesso» e «Storie per i colloqui» (modulo con cinque textarea) vengono prima della scheda personale: «Il tuo profilo» compare dopo 1 400 px |
| 16 | Profilo | Nelle sezioni della scheda le voci sono testo continuo con «· inserito da te» e una matita da 28 px su una riga a sé: nessuna separazione tra le voci; «Dati personali» è una tabella etichetta/valore allineata diversamente dal resto |
| 17 | Profilo | Archivio documenti: nomi tagliati («CV_Mario_Finti_magazziniere_ve…», «Atte…») senza `title`; tre icone per riga (occhio, download, cestino rosso); barra «caricato…» in miniatura sotto il nome |
| 18 | Crea CV | **Scorrimento orizzontale a 1366 px** (pagina larga 2 221 px): il pannello «Filtri online (ATS)» esce dallo schermo, l'anteprima si riduce a una colonna da 60 px con una parola per riga, «Calcola la corrispondenza» è un pulsante verde spento largo 1 200 px |
| 19 | Crea CV | «Salvato» è un pulsante grigio disabilitato accanto a «Genera PDF e DOCX»: lo stato di salvataggio sembra un'azione non disponibile; l'interruttore «Foto nel CV» ha l'etichetta sotto, non accanto |
| 20 | Impostazioni | Menu delle sezioni senza voce attiva evidenziata; scheda «Aspetto» con 90 px vuoti tra titolo e pulsanti; «Choose File / No file chosen» in inglese (input nativo); badge «consigliato» uguale ai badge di stato |
| 21 | Login | Metà schermo vuota con «SearchJob» da 16 px al centro; pulsante del tema in alto a destra; modulo da 320 px senza una riga di benvenuto; footer con riga sopra anche qui |
| 22 | Aziende | Tabella senza bordo né separazione tra righe, intestazioni in grassetto bianco, «n.d.» ripetuto, checkbox del primo rigo disabilitato senza spiegazione, «© OpenStreetMap contributors» in inglese, «Prepara selezionate» verde spento con nota da 11 px |
| 23 | Preferenze | 40 px tra il titolo della scheda e il primo campo; campi di larghezza casuale (Minimo 120 px, Unità 160 px, Raggio 400 px); checkbox a riquadro («Tempo indeterminato») e checkbox nudi («Mostra anche annunci senza stipendio») nella stessa pagina; «Togli» come testo in grassetto |
| 24 | Telefono | Barra laterale aperta senza pulsante «Chiudi» visibile e con il contenuto dietro poco oscurato; nell'intestazione il profilo è un select nativo troncato («Mario Finti — M…») |
| 25 | Globale | Footer «SearchJob - 2026» con trattino semplice e riga sopra su ogni pagina; angoli tutti ugualmente arrotondati (schede, pulsanti, campi, badge: stesso raggio 10 px) |

## 2. Fondamenta

### 2.1 Colore: direzione A «Grafite e ambra» (scelta dal proprietario il 10/11/2026)

Metodo delle scale Radix (12 gradini con ruoli fissi), ridotto ai ruoli che servono:
- **Fondo** (pagina) e **tre superfici** (1 = schede e barra laterale, 2 = righe in evidenza e campi, 3 = popover,
  hover, chip); ogni superficie è più chiara della precedente di ~3 % di luminosità, mai con ombra.
- **Due bordi**: sottile (separatori, schede) e forte (campi, pulsanti secondari: ≥ 3:1 sulla superficie).
- **Tre testi**: primario (≥ 12:1), secondario (≥ 7:1), muto (≥ 4,5:1 anche sul fondo).
- **Primario** (ambra) = l'azione principale e la voce attiva, con `hover`, `attivo` e `tenue` (sfondo di chip e
  selezioni). Un solo primario per vista.
- **Secondario** = pulsanti e controlli non principali (superficie + bordo forte).
- **Colore dell'AI** (verdeacqua) = tutto ciò che è stato scritto o proposto dall'AI (badge «Proposta AI»,
  avanzamento dell'analisi, costo stimato): distinto dal primario e dai colori di stato.
- **Stati**: successo, attenzione, errore, info, ognuno con `tenue` per sfondi di badge e avvisi. Il colore di stato
  è sempre accompagnato da un'icona o da un testo (mai solo colore).
- Il grafico usa tre serie fisse (`--chart-1/2/3`), mai i colori di stato, mai cinque colori accesi.

Carattere: grafite caldo, quasi carta nera; ambra come unico accento. Sembra un quaderno di lavoro, non un
cruscotto. Il fondo caldo stanca meno nelle sessioni lunghe; l'ambra rende inequivocabile l'azione principale;
il verdeacqua passa dal ruolo di primario a quello di «voce dell'AI».

| Ruolo | Valore | Token in `index.css` |
|---|---|---|
| Fondo | `#141311` | `--background` |
| Superficie 1 / 2 / 3 | `#1B1A17` / `#222120` / `#2A2927` | `--card`, `--sidebar` / `--surface-2`, `--muted` / `--surface-3`, `--popover` |
| Bordo sottile / forte | `#383631` / `#6B675E` | `--border` / `--border-strong`, `--input` |
| Testo primario / secondario / muto | `#F2EEE6` / `#B8B2A6` / `#8F8A7E` | `--foreground` / `--foreground-secondary` / `--muted-foreground` |
| Primario (hover / attivo / tenue) | `#E9A83B` (`#F2B856` / `#D9962A` / `#3A2C14`) | `--primary` (`--primary-hover` / `--primary-active` / `--primary-soft`); `--accent` = tenue; `--ring` = primario |
| Testo su primario | `#1A1206` | `--primary-foreground` |
| Secondario (hover) | `#2E2C28` (`#383530`) | `--secondary` (`--secondary-hover`); testo `--foreground` |
| AI (tenue) | `#5CC9BE` (`#163431`) | `--ai` (`--ai-soft`) |
| Successo (tenue) | `#7FD3A4` (`#16301F`) | `--success` (`--success-soft`) |
| Attenzione (tenue) | `#F0CF5E` (`#3A3110`) | `--warning` (`--warning-soft`) |
| Errore (tenue) | `#F28B82` (`#3D1A17`) | `--destructive` (`--destructive-soft`) |
| Info (tenue) | `#8AB4F8` (`#16243A`) | `--info` (`--info-soft`) |
| Grafici (serie 1 / 2 / 3, ordine fisso) | `#BE861C` / `#22A094` / `#9B78D8` | `--chart-1` / `--chart-2` / `--chart-3` |
| Separatore tra righe | `oklch(1 0 0 / 8%)` | `--row-divider` |
| Velo sotto finestre e cassetti | `rgb(0 0 0 / 60%)` | `--overlay` |
| Anello di focus | primario, 2 px, offset 2 px | `--ring` |

I valori restano in esadecimale, come in questa tabella: sono la fonte di verità dei contrasti qui sotto e una
conversione a mano in `oklch()` introdurrebbe scarti. I nomi di shadcn (`--background`, `--card`, `--popover`,
`--primary`, `--secondary`, `--muted`, `--accent`, `--destructive`, `--input`, `--ring`, `--sidebar-*`) restano,
così i componenti `ui/*` continuano a funzionare. I token scuri stanno in `:root`, non più in `.dark`: il tema
chiaro sparisce (§9.2).

#### Rapporti di contrasto (WCAG 2.1, calcolati con `contrasti.mjs`)
Soglie: testo normale ≥ 4,5:1; testo grande, icone, bordi dei campi ≥ 3:1; chip (testo colorato su tenue) ≥ 3:1
perché il testo dei chip è in peso 500 e accompagnato da icona, ma superano comunque 4,5:1.

| Coppia | Colori | Rapporto | Esito |
|---|---|---|---|
| Testo primario su fondo | `#F2EEE6` su `#141311` | 16.05:1 | ok |
| Testo primario su superficie 3 | `#F2EEE6` su `#2A2927` | 12.56:1 | ok |
| Testo secondario su fondo | `#B8B2A6` su `#141311` | 8.80:1 | ok |
| Testo secondario su superficie 3 | `#B8B2A6` su `#2A2927` | 6.89:1 | ok |
| Testo muto su fondo | `#8F8A7E` su `#141311` | 5.40:1 | ok |
| Testo muto su superficie 2 | `#8F8A7E` su `#222120` | 4.67:1 | ok |
| Primario (link, testo) su fondo | `#E9A83B` su `#141311` | 8.96:1 | ok |
| Primario su superficie 2 | `#E9A83B` su `#222120` | 7.75:1 | ok |
| Testo su pulsante primario | `#1A1206` su `#E9A83B` | 8.94:1 | ok |
| Testo su primario hover | `#1A1206` su `#F2B856` | 10.38:1 | ok |
| Primario su tenue (chip) | `#E9A83B` su `#3A2C14` | 6.53:1 | ok |
| Testo su secondario | `#F2EEE6` su `#2E2C28` | 12.04:1 | ok |
| AI su fondo | `#5CC9BE` su `#141311` | 9.33:1 | ok |
| AI su tenue (chip) | `#5CC9BE` su `#163431` | 6.72:1 | ok |
| Successo su fondo | `#7FD3A4` su `#141311` | 10.39:1 | ok |
| Successo su tenue | `#7FD3A4` su `#16301F` | 7.96:1 | ok |
| Attenzione su fondo | `#F0CF5E` su `#141311` | 12.19:1 | ok |
| Attenzione su tenue | `#F0CF5E` su `#3A3110` | 8.48:1 | ok |
| Errore su fondo | `#F28B82` su `#141311` | 7.77:1 | ok |
| Errore su tenue | `#F28B82` su `#3D1A17` | 6.47:1 | ok |
| Info su fondo | `#8AB4F8` su `#141311` | 8.81:1 | ok |
| Info su tenue | `#8AB4F8` su `#16243A` | 7.39:1 | ok |
| Bordo su fondo (≥ 1,5 basta) | `#383631` su `#141311` | 1.54:1 | ok |
| Bordo forte su superficie 1 (icone/campi ≥ 3) | `#6B675E` su `#1B1A17` | 3.09:1 | ok |

Colori dei grafici: validati con `scripts/validate_palette.js` della skill dataviz in modalità scura (luminosità
OKLCH 0,48–0,67, ΔE ≥ 15 a visione normale, ≥ 8 per daltonismo, contrasto sul fondo `#141311`). I colori di stato
non si usano mai come serie.

#### Direzioni scartate (10/11/2026)
**B «Blu notte e ghiaccio»** (fondo `#0C111B`, primario azzurro `#8CC2FF`, AI rame `#E0A080`: aspetto classico da
strumento d'ufficio, più freddo) e **C «Ardesia e verdeacqua»** (fondo `#0E1515`, primario `#5CC9BE`, AI albicocca
`#F2B08A`: calma, ma azione e AI si distinguono meno). Scartate dal proprietario: non si implementano, nessun token
le riguarda. Le tavole 2 e 3 del mockup e la versione di questa spec nel commit `62d7190` le conservano con i loro
contrasti, se mai servissero.
### 2.2 Tipografia
Caratteri: **IBM Plex Sans** (variabile, `@fontsource-variable/ibm-plex-sans`) per tutto, **IBM Plex Mono**
(`@fontsource/ibm-plex-mono`, 500) per orari, importi, codici e stati tecnici. Inclusi nel bundle, mai da CDN.

| Stile | Dimensione / interlinea | Peso | Note |
|---|---|---|---|
| Numero grande (Pannello) | 32 / 36 px (36 / 40 da `lg`) | 600 | `tabular-nums`, `letter-spacing: -0.02em`, scorre al caricamento |
| h1 titolo di pagina | 24 / 30 px | 600 | `-0.02em`, `text-wrap: balance`; sotto, una riga di `small` muto |
| h2 titolo di sezione o scheda | 17 / 24 px | 600 | `-0.01em` |
| h3 titolo di riquadro, riga principale di tabella | 15 / 20 px | 600 | |
| Testo | 14 / 20 px | 400 | |
| Testo in evidenza | 14 / 20 px | 500 | nomi, valori |
| Secondario e aiuti | 13 / 18 px | 400 | colore secondario o muto |
| Etichette (tabella, gruppi della barra laterale, campi) | 12 / 16 px | 500 | maiuscolo solo per intestazioni di tabella e gruppi, `letter-spacing: 0.04em` |
| Mono | 13 / 18 px | 500 | Plex Mono: «14:32», «0,012 €», «ATS-7», stati tecnici |

- Cifre tabulari (`font-variant-numeric: tabular-nums`) in tabelle, riquadri numerici, orari, percentuali, costi.
- Date in italiano: «12 ott», «14 nov, 10:30», «06/11/2026» solo nelle tabelle.
- Nessun testo sotto i 12 px. Nessun grassetto 700: i pesi sono 400, 500, 600.

### 2.3 Spaziature (griglia di 4 px)
Scala: 4, 8, 12, 16, 20, 24, 32, 40, 48, 64. Regole:
- Margine di pagina 24 px (`p-6`) da `md`, 16 px sul telefono; tra una sezione e l'altra 32 px; tra schede 16 px.
- Interno delle schede 20 px (16 sul telefono); tra titolo di scheda e contenuto 12 px (oggi 40–90 px).
- Moduli: etichetta → campo 6 px, campo → aiuto 6 px, tra campi 16 px, tra gruppi di campi 24 px.
- Righe di tabella 44 px (48 con `touch`); celle con 12 px orizzontali.
- Barra laterale: voci alte 36 px, gruppo con 8 px sopra l'etichetta e 24 px tra i gruppi.

### 2.4 Raggi, bordi, profondità
- Raggi **diversi per ruolo**: chip e badge 4 px; pulsanti, campi e linguette 6 px; schede, finestre e popover
  10 px; avatar e puntini di stato rotondi. (Oggi tutto a 10 px.)
- Nel tema scuro la profondità la danno le superfici (fondo → superficie 1 → 2 → 3) e un bordo sottile, **non le
  ombre**. Solo i livelli sovrapposti (finestre, popover, pannelli laterali, menu) hanno
  `0 12px 32px rgba(0,0,0,.45)` più bordo forte.
- Schede: superficie 1 + bordo sottile. Campi: superficie 2 + bordo forte; in focus bordo primario + anello.
- Separatori tra righe: bordo sottile a trasparenza (`oklch(1 0 0 / 8%)`), mai zebra.

### 2.5 Griglia e larghezze
- Contenuto principale `max-width: 1280px` centrato; moduli lunghi (Preferenze, Impostazioni) `max-width: 760px`;
  testo di lettura 65ch.
- Pannello: 12 colonne con `gap` 16; riquadri numerici 4 colonne ciascuno (3 per riga da `lg`), schede 6 colonne.
- Pagine elenco + dettaglio (Annunci, Candidature, Contatti): elenco 7 colonne, pannello di dettaglio 5 (da `lg`);
  sotto `lg` il dettaglio è un pannello laterale a tutto schermo.
- Barra laterale 240 px (56 px ridotta a icone da `md` a `lg`), cassetto a 300 px sul telefono.

### 2.6 Punti di rottura
`sm` 640, `md` 768 (barra laterale a icone, intestazione compatta), `lg` 1024 (due colonne, dettaglio
affiancato), `xl` 1280. Riferimenti di verifica: **1366×768** (tre colonne nel Pannello, elenco + dettaglio) e
**390×844** (una colonna, nessuno scorrimento orizzontale, cassetto laterale).

### 2.7 Aree tattili
Sul telefono ogni controllo è alto almeno 40 px (`touch:size-10`, `touch:min-h-10`, già nel progetto); i pulsanti
icona da 32 px sul desktop diventano 40 con `touch:`; le righe cliccabili sono alte 48 px.

## 3. Componenti

| Componente | Varianti e stati | Regole |
|---|---|---|
| **Pulsanti** | `primario` (fondo primario, testo scuro), `secondario` (superficie 2 + bordo forte), `fantasma` (solo testo, hover superficie 2), `distruttivo` (testo errore, fondo tenue; conferma sempre), `link` (testo primario, sottolineato solo al passaggio). Misure: `sm` 32, `md` 36, `lg` 40 px; icona 32/40 | Stati: hover (−1 gradino), attivo (scala 0,98 per 100 ms), focus (anello 2 px), disabilitato (opacità 50 % + `DisabledHint` col motivo), **in attesa** (spinner 14 px a sinistra, testo al gerundio, larghezza bloccata). Un solo primario per vista |
| **Campi e moduli** | `Input`, `Textarea`, `Select`, `Combobox` (comuni, ruoli), `Checkbox`, `Radio`, `Switch`, `Chip` di scelta | Etichetta sopra (12 px, 500), aiuto sotto in muto 13 px, errore sotto in colore errore con icona e `aria-describedby`; campi larghi quanto il dato (anni 96 px, importi 128 px, comune 320 px, testo libero pieno); gruppi con titolo h3 e 24 px; **nessun campo obbligatorio**, il vuoto è un valore valido; salvataggio automatico con indicatore (§4) |
| **Schede** | `base`, `riquadro numerico` (etichetta 12, numero 32, variazione 13 con freccia), `elenco` (titolo + azione a destra + righe) | Titolo h2 e azione sulla stessa riga; contenuto subito sotto; mai una scheda vuota: se non c'è nulla, stato vuoto (§3 «Stati vuoti») |
| **Tabelle ed elenchi densi** | `DataTable` con intestazioni 12 px maiuscole in muto, righe 44 px, colonne numeriche allineate a destra in `tabular-nums`, riga attiva superficie 2, riga selezionata primario tenue | Azioni di riga in un menu «⋯» o in un pulsante icona 32 px (`touch:` 40); nomi lunghi con `title` e a capo sul telefono; sotto `md` le tabelle diventano elenchi a due righe (titolo + meta) |
| **Finestre e pannelli laterali** | `Dialog` (max 560 px, 10 px, ombra forte), `Sheet` laterale (480 px desktop, tutto schermo sotto `lg`), `AlertDialog` per le conferme | Titolo h2, corpo, piede con secondario a sinistra e primario a destra; Esc e clic fuori chiudono; focus intrappolato; primo campo a fuoco |
| **Avvisi** | `inline` (riquadro con bordo sinistro 3 px del colore di stato, icona, titolo 14/500, testo 13, azione), `toast` (sonner, in basso a destra, 4 s, un'azione) | Gli errori che la pagina può mostrare stanno inline con «Riprova»; i toast confermano azioni («Salvato», «Candidatura inviata · Apri») |
| **Barra laterale** | Marchio in alto (quadrato primario con «S» + «SearchJob» 15/600); gruppi con etichetta 12 px maiuscola muta; voce 36 px con icona 18 px, attiva = primario tenue + testo primario + barra di 2 px a sinistra; in fondo profilo attivo e menu utente | «Impostazioni» e «Utenti» nel gruppo «Sistema»; «Aspetto» sparisce; stato ridotto a icone con tooltip; sul telefono cassetto con velo scuro al 60 %, pulsante «Chiudi» in alto a destra, Esc |
| **Intestazione di pagina** | Riga 1: selettore del profilo (combobox con avatar e ruolo, non select nativo) a sinistra; a destra «Attività» (anello di avanzamento + conteggio), «Appunti», «Assistente», «Notifiche» con etichette da `lg` e tooltip sotto. Riga 2 (per pagina): h1, riga muta, azioni a destra (un primario, al massimo due secondari) | Badge numerici 16 px, 11/600, colore di stato tenue con testo del colore (non bianco su rosso) |
| **Linguette** | `sottolineate` (navigazione dentro la pagina: indicatore 2 px primario che scorre in 200 ms), `segmentate` (filtri: pillola su superficie 3) | Conteggi in mono accanto all'etichetta («Scartati 2»); mai linguette sopra l'h1 |
| **Badge e chip** | `stato` (tenue + testo colorato + puntino o icona 12 px), `neutro` (superficie 3), `AI` (colore AI tenue + icona scintilla), `conteggio` (mono) | Raggio 4 px, altezza 22 px, 12/500. Gli stati di candidatura hanno colori fissi: in preparazione = neutro, inviata = info, colloquio = primario, offerta = successo, rifiutata/ritirata = neutro barrato, serve intervento = attenzione |
| **Stati vuoti** | Icona 24 px in muto, titolo 15/600, una riga 13 muta, **un'azione** (primario se è il passo successivo) | Testi concreti: «Nessun annuncio ancora. Avvia la prima ricerca: ci vogliono 2–3 minuti.» mai «Niente da mostrare» |
| **Skeleton** | Forma del contenuto (riga 14 px, titolo 20 px, numero 32 px, avatar), animazione `shimmer` | Compare dopo 150 ms di attesa (sotto non si vede nulla, per non far lampeggiare) e resta almeno 300 ms |
| **Avanzamento** | `Progress` lineare 4 px (noto) o a scorrimento (ignoto), `Anello` 16/20 px per intestazione e pulsanti, `Fasi` (elenco con spunta, in corso, in attesa) | Sempre con un testo: cosa sta facendo e, se nota, la percentuale in mono |

## 4. Sistema «sai sempre cosa succede»

Principio: **ogni attesa ha tre cose** — un segnale nel posto dove l'utente guarda, un testo in italiano che dice
cosa succede, e uno stato finale (fatto, errore con «Riprova»). Per le attese lunghe anche la stima di tempo.

| Attesa | Segnale | Dove | Testi |
|---|---|---|---|
| Navigazione tra pagine | Barra globale 2 px in primario sotto l'intestazione (0 → 80 % in 600 ms, 100 % all'arrivo), più dissolvenza di 150 ms del contenuto | Sotto l'intestazione, a tutta larghezza | nessun testo; se supera 3 s compare «Caricamento di *Annunci*…» nella barra di stato in basso |
| Caricamento dei dati | Skeleton con la forma del contenuto; la barra globale si accende anche per le query (`useIsFetching`) | Nel posto del contenuto | «Carico gli annunci…» solo come `aria-live`; a schermo lo skeleton |
| Salvataggio automatico | Indicatore accanto al titolo della sezione: puntino pulsante + «Salvataggio…» → spunta + «Salvato alle 14:32» (mono) → dopo 5 s solo «Salvato alle 14:32» in muto | Intestazione della scheda o del modulo; nel CV accanto al titolo «Crea CV» | «Salvataggio…», «Salvato alle 14:32», «Non salvato · Riprova» (errore, in colore errore, resta finché non riesce) |
| Ricerca degli annunci | Scheda «Ricerca in corso» in cima all'elenco con barra e **conteggi che crescono**: fonti 3/7, raccolti 42, nuovi 12, valutati 8; la stessa è nel Centro attività e nell'anello dell'intestazione | Pagina Annunci (scheda in cima), intestazione (anello), Centro attività | «Ricerca in corso · Indeed, 3 di 7 fonti», «Raccolti 42 · Nuovi 12 · Valutati 8», «Circa 2 minuti», fine: «Ricerca finita: 12 nuovi, 3 sopra soglia» (toast con «Vedi») |
| Analisi AI di documenti e annunci | Elenco di fasi con spunta/in corso/in attesa: «Lettura del file», «Estrazione dei dati», «Confronto con la scheda», «Proposte»; colore AI; costo stimato in mono | Nella scheda del documento o dell'annuncio; nel Centro attività | «Leggo il documento…» → «Estraggo i dati (2 di 4)» → «Fatto: 6 proposte da confermare»; «AI non collegata: aggiungi una chiave» se manca |
| Generazione del CV | Pulsante in attesa («Genero…») + fasi sotto l'anteprima: «Impagino», «Controllo di fedeltà», «PDF», «DOCX» | Pagina Crea CV, sopra l'anteprima | «Genero il CV…», «Controllo che non ci siano dati inventati…», «Pronto: CV_Moderno_Finti_v2.pdf · Scarica» |
| Invio delle email | Riga della candidatura con badge «Invio…» e anello; toast finale con «Apri» | Tabella Candidature, dettaglio, Centro attività | «Invio a lavora-con-noi@…», «Inviata alle 10:42», errore: «Non inviata: account email non configurato · Configura» |
| Attività in background | Pulsante «Attività» nell'intestazione con anello e conteggio; pannello con un rigo per attività (nome, fase, barra, tempo, «Annulla» se possibile); al termine badge «3 finite» finché non si apre | Intestazione, pannello | «2 attività in corso», «Ricerca annunci · 60 % · circa 1 min», «Analisi di Attestato_HACCP.pdf · fase 2 di 4» |
| Cassaforte chiusa | Schermo di blocco al posto del contenuto (non un errore): icona lucchetto, «Cassaforte chiusa», campo password, pulsante «Apri»; la barra laterale resta visibile ma attenuata | Al posto del contenuto della pagina | «La cassaforte è chiusa. Inserisci la password per vedere i tuoi dati.»; in attesa «Apro…»; errore «Password non corretta» |
| Errori di rete | Striscia in alto (sotto l'intestazione) in colore attenzione: «Senza connessione al server · Riprovo tra 5 s» con conto alla rovescia; i dati già caricati restano visibili; le azioni di scrittura si disabilitano con motivo | Striscia globale + inline nel punto dell'azione fallita | «Senza connessione al server. Riprovo tra 5 s…», «Riprova ora», tornata: «Connessione ripristinata» (toast) |
| Operazione lunga con avanzamento noto | Barra lineare con percentuale in mono e stima | Dove è partita + Centro attività | «Importo 120 annunci · 45 % · circa 40 s» |
| Operazione lunga con avanzamento ignoto | Barra a scorrimento (indeterminata) + testo della fase + tempo trascorso | Dove è partita + Centro attività | «Cerco nuove fonti… 0:42», oltre 60 s: «Ci vuole più del solito: puoi continuare a usare l'app» |
| Pulsante in attesa | Spinner + gerundio, pulsante disabilitato, larghezza fissa | Nel pulsante | «Salvo…», «Invio…», «Genero…», «Analizzo…» |
| Stato vuoto | Icona, titolo, riga, azione | Al posto dell'elenco | «Nessuna candidatura ancora. Scegli un annuncio sopra soglia e premi *Candidatura veloce*.» |
| Errore di pagina | Riquadro inline con titolo, causa in italiano, «Riprova», «Dettagli» (solo con dettagli tecnici accesi) | Al posto del contenuto | «Non riesco a caricare gli annunci», «Il server ha risposto con un errore (500)», «Riprova» |

La **barra di stato in basso** (24 px, superficie 1, testo muto 12 px) sostituisce il footer «SearchJob - 2026»:
a sinistra «Pronto» oppure l'attività corrente («Ricerca in corso · 60 %»), a destra ultimo salvataggio e stato
della connessione (puntino verde «Collegato»). Sul telefono è nascosta e resta solo l'anello nell'intestazione.

## 5. Animazioni (catalogo)

| Nome | Durata / curva | Quando | Con «riduci movimento» |
|---|---|---|---|
| `fade-in` | 150 ms, ease-out | Tooltip, popover, menu, toast | compare e basta |
| `rise` (opacità + 4 px dal basso) | 200 ms, `cubic-bezier(.2,.8,.2,1)` | Contenuto di pagina al montaggio, finestre, pannelli | stato finale immediato |
| `list-in` | 200 ms + 30 ms per riga, al massimo 8 righe | Righe di annunci, candidature, documenti quando arrivano | nessun ritardo, nessuna animazione |
| `count-up` | 600 ms, ease-out | Numeri del Pannello al caricamento e al cambio periodo | valore finale subito |
| `bar-fill` | 400 ms, ease-out su `width`/`transform` | Barre di avanzamento, imbuto, completezza del profilo | salto al valore |
| `press` | 100 ms, scala 0,98 | Pulsanti al clic | nessuna |
| `check-pop` | 250 ms, scala 0,6 → 1 con rimbalzo breve | Spunta di «Salvato», conferma di una scelta | spunta senza scala |
| `shimmer` | 1,6 s lineare, continua | Skeleton | fermo, superficie 2 |
| `global-bar` | 600 ms fino all'80 %, 200 ms al 100 %, 200 ms dissolvenza | Barra globale | compare al 100 % e sparisce |
| `pulse-dot` | 1,2 s, continua | Puntino «in corso» (salvataggio, attività) | fermo, colore primario |
| `drawer` | 250 ms, `ease-out` su `transform` | Cassetto laterale sul telefono, pannelli | apre senza scorrere |
| `tab-indicator` | 200 ms | Sottolineatura che scorre tra le linguette | salta |
| `view-transition` | 150 ms dissolvenza | Cambio di pagina (`document.startViewTransition`) | disattivata |

Regola globale in `index.css`: con `prefers-reduced-motion: reduce` ogni `animation-duration` e
`transition-duration` va a 0,01 ms e `scroll-behavior` ad `auto`. Niente sfondi animati, particelle, parallasse,
gradienti in movimento.

## 6. Disposizione di ogni pagina (com'è → come diventa)

Gerarchia comune a tutte: 1) h1 + riga muta, 2) l'azione principale a destra, 3) il contenuto che serve ogni
giorno in alto, 4) strumenti e configurazioni in fondo o in un pannello.

| Pagina | Com'è | Come diventa (cosa si vede per primo) |
|---|---|---|
| **Pannello** | Selettore del periodo a destra; tre schede numeriche alte 180 px; sei schede di altezze diverse; bolla dell'Assistente sopra i numeri | Riga 1: h1 «Pannello», «Oggi, 10 novembre» in muto, selettore del periodo segmentato. Riga 2: **tre riquadri numerici compatti** (etichetta, numero 32 che scorre, variazione con freccia e colore) alti 96 px. Riga 3: «Da fare oggi» (elenco con orario in mono e azione) e «Attività in corso» (le attività di background con barra) affiancate. Riga 4: «Andamento» (grafico con date italiane, tre serie: primario, AI, muto; tooltip) e «Imbuto» (barre con conteggi a destra). Riga 5: «Migliori annunci nuovi» (tre righe con punteggio, titolo, azienda, azione) e «Mansioni». Chiavi API e stato del sistema spariscono dal Pannello: vanno in Impostazioni; un solo avviso inline se manca la chiave AI |
| **Annunci** | Stato ricerca + modulo «Aggiungi» sopra; schede da 170 px; filtri sulla riga del titolo «Annunci proposti» | Riga 1: h1, riga muta con «Ultima ricerca: oggi 08:10 · 12 nuovi», azioni «Avvia ricerca» (primario) e «Aggiungi annuncio» (secondario, apre una finestra). Riga 2: filtri segmentati a sinistra (Tutti 10 · Sopra soglia 3 · Nuovi · Salvati · Scartati 2), ricerca testuale e ordinamento a destra; «Esporta» in un menu. Corpo: **elenco denso** (riga 56 px: punteggio in mono in un quadrato 36 px con bordo del colore della soglia, titolo 15/600, azienda · comune in muto, badge di stato, netto reale in mono, «Salva» icona) + **pannello di dettaglio a destra** con titolo, azienda, requisiti con spunte e mancanze, netto e tragitto, pulsanti «Candidatura veloce» (primario), «Scarta», «Apri l'annuncio». Durante la ricerca: scheda «Ricerca in corso» in cima con conteggi che crescono. Fonti: linguetta «Fonti» con elenco (nome, stato, ultimo giro, interruttore) |
| **Risultati** | Elenco | Come Candidature, con linguette sottolineate sotto l'h1 «Candidature» (Elenco · Bacheca · Risultati · Offerte): un'unica pagina con quattro viste |
| **Candidature** | Linguette sopra l'h1; avviso rosso; tabella con date spezzate e badge grigi | h1 «Candidature», riga muta «6 inviate · 4 risposte · 3 colloqui», linguette sottolineate, azione «Vedi l'offerta» solo se esiste. Avvisi «Serve il tuo intervento» come riquadro inline attenzione (non errore) con l'azione. Tabella: Annuncio (titolo 500 + azienda muta), Inviata il (mono «06 nov, 14:48»), Canale (icona + testo), Stato (badge colorato per stato), «⋯». Dettaglio in pannello laterale. Bacheca: colonne per stato con contatori |
| **Offerte** | Elenco | Vista «Offerte» delle Candidature: schede confronto (RAL, netto reale, tragitto, scadenza risposta) due per riga |
| **Aziende** | Linguette, tre campi, textarea, tabella senza bordi | h1 «Aziende», riga muta col limite giornaliero; linguette segmentate (Trova · Da inviare 3 · Da contattare a mano 2); modulo di ricerca compatto in una scheda (settore, comune, raggio su una riga; «incolla un elenco» in un pannello a scomparsa); tabella con riga 44 px, checkbox 20 px, stato in badge, «Prepara selezionate» primario con conteggio («Prepara 2 selezionate») e motivo quando è disabilitato |
| **Contatti** | Elenco + scheda | Elenco a sinistra (nome, azienda, ruolo, ultimo contatto in mono), scheda a destra con sezioni (dati, note, cronologia); «Nuovo contatto» primario |
| **Obblighi** | Elenco scadenze | Riquadro «Prossima scadenza» in alto (data grande in mono, giorni mancanti), poi elenco a timeline (puntino di stato, data, titolo, azione); registro delle attività sotto |
| **Profilo** | h1 lungo; azioni CV e avviso prima dei documenti; «Competenze» e «Storie» prima della scheda; scheda con voci non separate; archivio a destra | h1 = nome del profilo (il ruolo in riga muta), azioni «Modifica» (secondario) e «Carica documenti» (primario). Riga 1: **completezza** (barra + «Mancano: foto, patente» con link) e avviso «CV non aggiornato» inline con «Rigenera». Corpo a due colonne: **scheda personale** a sinistra (sezioni «Dati personali», «Esperienze», «Istruzione», «Competenze», «Lingue», «Patenti», «Attestati», «Disponibilità»; ogni sezione ha h3 + «Modifica» e «+ Aggiungi» a destra; ogni voce è una riga 48 px con titolo 500, meta in muto, badge «da te»/«AI» e menu «⋯»); a destra **Archivio documenti** (zona di trascinamento sobria con bordo sottile, elenco con icona del tipo, nome con `title`, stato «da verificare» in badge, menu «⋯»). In fondo, in linguette: «Storie per i colloqui», «Banca risposte», «Lettera», «Competenze richieste» |
| **Crea CV** | Scorrimento orizzontale; anteprima a 60 px; «Salvato» come pulsante | h1 «Crea CV», **indicatore di salvataggio** accanto («Salvato alle 14:32»), modello in combobox, «Genera PDF e DOCX» primario. Tre colonne con larghezze minime che vanno a capo sotto `xl`: editor (360 px), **anteprima** (flessibile, foglio A4 in scala con bordo), pannello ATS (320 px, a scomparsa sotto `xl`). Fasi di generazione sotto il pulsante |
| **Preferenze** | Schede larghe con campi di larghezza casuale | `max-width` 760; sezioni con h2 e campi su griglia a 2/3 colonne di larghezza fissa; chip di scelta per contratto e orario (un solo tipo di checkbox); indicatore di salvataggio nell'intestazione; «Azzera tutto» fantasma, «Annulla modifiche» secondario al posto di «Salva» (salvataggio automatico, decisione 4 di §11) |
| **Collegamenti** | Elenco | Griglia di schede 2 per riga (servizio, stato con puntino, ultimo controllo in mono, «Collega»/«Scollega») |
| **Connettori** | Libreria | Griglia di schede con nome, descrizione, interruttore, «Configura»; filtro segmentato (Tutti · Attivi · Da configurare) |
| **Impostazioni** | Ricerca; menu a sinistra senza voce attiva; schede con vuoti | Menu a sinistra con voce attiva (primario tenue + barra 2 px), ricerca sopra; sezione a destra `max-width` 760 con gruppi (h2, riga muta, campi); «Aspetto» sparisce; «Chiavi API» e «Stato del sistema» (dal Pannello) qui; controlli nativi sostituiti («Scegli file» come pulsante secondario con nome del file accanto) |
| **Utenti** (admin) | Tabella | Tabella 44 px con avatar, email, ruolo in badge, stato con puntino, «⋯»; «Aggiungi utente» primario |
| **Errori** | Elenco | Elenco con filtro segmentato (Aperti · Risolti), riga con icona, titolo, quando (mono), azioni «Indaga»/«Ignora» |
| **Login / Registrati / Recupero** | Due metà, logo da 16 px, pulsante del tema | Una colonna centrata da 400 px su fondo di pagina: marchio 32 px, h1 «Accesso a SearchJob» e riga «Inserisci le credenziali per aprire la tua ricerca», campi, «Accedi» primario con stato in attesa («Accedo…»), link secondari; a sinistra (solo da `lg`) una fascia in superficie 1 con tre righe di stato dell'app («Tutto resta su questo computer», «Nessun dato va all'AI senza pseudonimi», versione) — niente illustrazioni |
| **404** | Testo | Icona, «Pagina non trovata», link «Torna al Pannello» |

## 7. Regole contro l'«effetto AI» (da rispettare e verificare)

| Regola | Al suo posto | Verifica |
|---|---|---|
| Niente gradienti viola-blu generici (nessun `linear-gradient` di colore nell'interfaccia) | Superfici piatte in tre livelli | `grep -rn "gradient" frontend/src` = 0 risultati fuori dallo skeleton |
| Niente bagliori al neon (`box-shadow` colorati, `blur`) | Bordo di 1 px del colore, anello di focus 2 px | `grep -rn "shadow-\[.*oklch\|blur-" frontend/src` |
| Niente schede tutte uguali con icona in un quadratino colorato | Riquadri numerici con etichetta + numero + variazione; icone solo dove hanno un significato (tipo di file, canale) | revisione visiva del Pannello e delle Impostazioni |
| Niente emoji come icone | `lucide-react` 16/18/20 px, tratto 1,5 | `grep -rnP "[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]" frontend/src` = 0 (i ✓ ⚠ testuali di Annunci spariscono) |
| Niente testi segnaposto vaghi («Lorem», «Inserisci qui», «Nessun dato») | Testi concreti con il passo successivo («Nessun annuncio ancora. Avvia la prima ricerca») | `grep -rn "Nessun dato\|Inserisci qui" frontend/src` |
| Niente ombre gonfie | Solo i livelli sovrapposti hanno ombra (§2.4) | `grep -rn "shadow-xl\|shadow-2xl" frontend/src` = 0 |
| Niente angoli tutti ugualmente arrotondati | Raggi per ruolo: 4 / 6 / 10 px (§2.4) | `--radius-*` in `index.css` con tre valori distinti |
| In più: niente «Benvenuto nella tua dashboard», niente icone in cerchi pastello, niente «✨» accanto all'AI | Badge «AI» con icona scintilla di lucide, colore AI; titoli che dicono la cosa («Da fare oggi») | revisione dei testi nel mockup e nelle PR |

Dettagli artigianali che fanno la differenza: cifre tabulari ovunque ci sono numeri; separatori sottili a
trasparenza; anello di focus con offset; orari e importi in mono; etichette di tabella in maiuscolo spaziato;
numeri che scorrono; «Salvato alle 14:32» invece di una spunta muta; densità da strumento usato ogni giorno.

## 8. Accessibilità
- Focus visibile su ogni controllo: anello 2 px primario con offset 2 px (`focus-visible`), anche sulle righe
  cliccabili e sulle linguette.
- Contrasto: testo ≥ 4,5:1, testo grande/icone/bordi dei campi ≥ 3:1 (tabelle in §2.1); i colori di stato
  hanno sempre icona o testo.
- Tastiera: Tab segue l'ordine visivo; Esc chiude finestre, pannelli e cassetto; frecce nelle linguette e nei menu;
  Invio invia i moduli; scorciatoie documentate nel menu utente («?»).
- `prefers-reduced-motion`: regola globale (§5) più `motion-reduce:` sui componenti animati.
- 390 px: nessuno scorrimento orizzontale (verifica con `inspect.mjs`: `overflow = no` su tutte le route); tabelle
  → elenchi; nessun testo tagliato senza `title` o possibilità di leggerlo intero (i nomi vanno a capo, regola 187).
- `aria-live="polite"` per gli indicatori di salvataggio, la barra globale e le fasi delle attività; `role="status"`
  sulla barra di stato in basso.
- Aree tattili ≥ 40 px (regola 190, test unitario che scansiona i sorgenti).
- Nomi accessibili per ogni pulsante icona (`aria-label` in italiano) e per i campi (`label` o `aria-labelledby`).

## 9. Impatto sul codice

### 9.1 File e componenti da toccare
- `frontend/src/index.css`: token (§2.1), `@theme inline` con `--radius-chip/-control/-card`, caratteri,
  regola `prefers-reduced-motion`, `@keyframes` del catalogo (§5). `frontend/src/main.tsx`: import dei caratteri.
- `frontend/package.json`: `+ @fontsource-variable/ibm-plex-sans`, `+ @fontsource/ibm-plex-mono`, `− next-themes`
  (se presente come dipendenza del provider).
- `components/ui/*` (34 file): `button.tsx` (varianti, `pending`), `input.tsx`, `select.tsx`, `badge.tsx`,
  `card.tsx`, `table.tsx`, `tabs.tsx`, `dialog.tsx`, `sheet.tsx`, `progress.tsx`, `skeleton.tsx`, `alert.tsx`,
  `empty.tsx`, `sidebar.tsx`, `sonner.tsx` (senza `useTheme`), `loading-button.tsx`.
- Nuovi in `components/Common/`: `GlobalProgress.tsx`, `SaveIndicator.tsx`, `StatusBar.tsx`,
  `OfflineBanner.tsx`, `Phases.tsx` (elenco di fasi), `CountUp.tsx`, `PageHeader.tsx`.
- `components/Tasks/ActivityButton.tsx` e `TaskProgress.tsx`: anello, fasi, tempo stimato.
- `routes/_layout.tsx` (intestazione, barra di stato, `GlobalProgress`), `components/Sidebar/*`,
  `components/Common/AuthLayout.tsx`, `Footer.tsx` (sostituito dalla barra di stato), `VaultGate.tsx` (schermo di
  blocco), `ErrorComponent.tsx`, `NotFound.tsx`, `EmptyState.tsx`, `PageState.tsx`.
- Pagine: tutte le route in `routes/_layout/` e `login/signup/recover/reset` (§6), con i componenti di area
  (`Dashboard/*`, `Jobs/*`, `Applications/*`, `Profile/*`, `CvStudio/*`, `Settings/*`, …).
- `docs/design/guida-stile.md`: riscritta per la direzione A il 10/11/2026 (colori, caratteri, raggi, componenti,
  catalogo delle animazioni, sistema di stato); si aggiorna solo se una PR cambia un token o una regola.

### 9.2 Rimozione del tema chiaro
- Si eliminano `components/theme-provider.tsx`, `components/Common/Appearance.tsx` (voce «Aspetto»), la scelta
  del tema in `components/Settings/GeneralSection.tsx` (`ThemeChoice`, `THEMES`), l'import in `main.tsx`, la
  dipendenza `next-themes` se non usata altrove, `@custom-variant dark` e il blocco `.dark {}` in `index.css`
  (i token scuri diventano quelli di `:root`), `dark:` nelle classi (`grep -rn "dark:" frontend/src`).
- `<html>` resta senza classe; `<meta name="color-scheme" content="dark">` in `index.html` per i controlli
  nativi.
- Test da aggiornare: `tests/user-settings.spec.ts` (`chooseTheme`, verifica della classe `dark`: si toglie),
  `tests/unit/interfaccia-telefono.test.tsx` (voce «Aspetto» nel menu: si sostituisce con un'altra voce).

### 9.3 E2E e test unitari che cercano testi o classi
- Testi che cambiano: «Crea CV» resta; «Salvato» (pulsante) → indicatore «Salvato alle …» (`tests/cv*.spec.ts`
  se cercano `getByRole("button", { name: "Salvato" })`); «Avvia ricerca» e «Candidatura veloce» restano;
  «Serve il tuo intervento:» resta come titolo dell'avviso; footer «SearchJob - 2026» → barra di stato
  (`grep -rn "SearchJob - 2026" frontend/tests`).
- Test ID da conservare: `email-input`, `password-input`, `stato-sistema` (si sposta in Impostazioni: il test del
  Pannello va aggiornato), `scheda-completa`, `theme-button` (sparisce), `not-found`, `error-component`.
- Componenti condivisi: ogni PR di componente base esegue `scripts/check.sh` completo prima dell'unione
  (regole 195–196).

### 9.4 Rischio di conflitto con la sessione cloud
La sessione cloud lavora su `ccr-c386e9c0-gq46gy` (oggi niente fuori da `main`). Per non scontrarsi:
1. **Fondamenta per prime** (token, caratteri, rimozione del tema) in una PR piccola e unita subito: cambia
   `index.css`, `main.tsx`, tre file del tema e un test.
2. Poi i **componenti base** (`ui/*`): una PR, unita subito; da lì le pagine ereditano il nuovo aspetto senza
   toccarle.
3. Le PR di pagina toccano un gruppo di route alla volta e durano al massimo un giorno; prima di aprirle si fa
   `git merge main` (regola della sessione cloud parallela).
4. I componenti nuovi (`GlobalProgress`, `SaveIndicator`, …) sono file nuovi: nessun conflitto possibile.

## 10. Milestone (una PR ciascuna; il dettaglio, con test e verifiche, è nel piano)

| # | PR | Contenuto | Pagine coperte |
|---|---|---|---|
| M1 | Fondamenta e token | `index.css` con la direzione A, caratteri Plex nel bundle, raggi per ruolo, catalogo delle animazioni e `prefers-reduced-motion`, rimozione del tema chiaro, `color-scheme`, strumenti di verifica in `scripts/design/` | tutte (solo colori e caratteri) |
| M2 | Componenti base | `ui/*` rivisti (§3) con gli stessi nomi di variante, `PageHeader`, `CountUp`, `Phases`, `StatusBadge`, tavola `/componenti` (solo con dettagli tecnici accesi) | tutte (ereditano) |
| M3 | Sistema di stato e guscio | `GlobalProgress`, `SaveIndicator`, `StatusBar` (al posto del footer), `OfflineBanner`, Centro attività con fasi, schermo della cassaforte, errori di pagina con «Riprova», Assistente nel pannello laterale | layout, Attività, Assistente, 404, errori |
| M4 | Pagine, gruppo A | Barra laterale (icone tra `md` e `lg`, cassetto sul telefono), intestazione, accesso, Pannello (chiavi e stato del sistema in Impostazioni) | Login, Registrati, Recupero, Reimposta, Pannello |
| M5 | Pagine, gruppo B | Elenco denso + dettaglio, ricerca in corso con conteggi, linguetta «Fonti»; Candidature con quattro viste | Annunci, Candidature, Bacheca, Risultati, Offerte |
| M6 | Pagine, gruppo C | Scheda a due colonne con completezza, Crea CV senza scorrimento orizzontale e con indicatore di salvataggio, Preferenze con salvataggio automatico | Profilo, Crea CV, Preferenze |
| M7 | Pagine restanti e verifica finale | Pagine di servizio, screenshot prima/dopo in `docs/design/verifica-rifacimento.md`, controllo delle regole di §7 e §8 | Aziende, Contatti, Obblighi, Impostazioni, Collegamenti, Connettori, Utenti, Errori |

## 11. Decisioni del proprietario (10/11/2026)

Tutte le opzioni consigliate sono state approvate. Da qui in poi sono vincoli, non domande.

| # | Tema | Decisione |
|---|---|---|
| 1 | Direzione di colore | **A «Grafite e ambra»** (§2.1); B e C scartate |
| 2 | Barra laterale tra 768 e 1024 px | Ridotta a icone (56 px) con tooltip; cassetto solo sotto 768 px |
| 3 | Pulsante dell'Assistente | Icona nell'intestazione che apre un pannello laterale (come Appunti e Attività); la bolla fluttuante sparisce |
| 4 | Salvataggio delle Preferenze e dei moduli lunghi | Automatico con «Salvato alle …»; «Annulla modifiche» al posto di «Salva» |
| 5 | Carattere | IBM Plex Sans (variabile) + IBM Plex Mono, nel bundle |
| 6 | Annunci | Righe dense (56 px) + pannello di dettaglio a destra (tutto schermo sotto `lg`) |
| 7 | Barra di stato in basso (desktop) | Sì: sostituisce il footer «SearchJob - 2026»; sul telefono resta solo l'anello nell'intestazione |
| 8 | Chiavi API e stato del sistema | In Impostazioni; nel Pannello solo un avviso inline se manca la chiave AI |
| 9 | Toast | In basso a destra sul desktop, in alto al centro sul telefono (sonner) |

Piano di esecuzione: `docs/superpowers/plans/2026-11-10-rifacimento-grafica.md`.
