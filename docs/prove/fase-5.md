# Fase 5 — Prove su siti reali (2026-11-09)

Prove fatte dall'ambiente di sviluppo con lo script di prova (pagine limitate, limitatore di ritmo
attivo, robots rispettato). Nessun dato salvato nel repository.

## Fonti intelligenti (FI §12)
| Sito | Classificazione | Esito |
|---|---|---|
| `gigroup.it/offerte-lavoro/` | layout da imparare | corretto: l'elenco non ha JSON-LD (le singole offerte sì, lette dall'adattatore agenzie) |
| `jobs.lever.co/spotify` | JSON-LD / ATS | corretto: piattaforma Lever riconosciuta dall'indirizzo |
| `it.indeed.com` | solo avviso email | corretto: portale nella lista dei termini d'uso, nessuna lettura |

Non provato sul vero: l'apprendimento di una ricetta (serve un provider AI collegato e la conferma del
costo). **Procedura per l'utente:** Annunci → Fonti → «Trova fonti», seleziona un sito «Layout da
imparare», «Attiva selezionati», conferma il costo, controlla l'anteprima e attiva la fonte.

## Fonti pubbliche e agenzie (FP §8)
- **inPA:** 2 bandi recenti letti dalla sitemap. Titolo, ente, area geografica e scadenza sono corretti.
  Il titolo di studio resta «? da verificare» perché i PDF stanno su `portale.inpa.gov.it`, che
  robots.txt chiude.
- **Gazzetta Ufficiale 4ª serie:** 61 bandi nel feed del numero corrente. Ente e scadenza sono letti dal
  titolo.
- **Umana:** 2 annunci dal JSON-LD con commenti `//`, con titolo, azienda, sede e data corretti.
- Verifiche precedenti (Task 17): Randstad, Gi Group, Manpower e Adecco hanno JSON-LD sulle pagine di
  dettaglio.

## Candidature spontanee (CS §8)
Non provate sul vero: servono una casella SMTP di prova e indirizzi di test che non esistono in questo
ambiente. Le funzioni restano spente finché l'utente non le attiva (modalità B, approvazione a gruppi).

**Procedura per l'utente**, con 3 aziende di prova su un **dominio tuo** (per esempio un dominio personale
con l'inoltro verso la tua casella):
1. In Impostazioni collega la casella email e apri la cassaforte.
2. Aziende → Trova → incolla un elenco di 3 righe: `Prova Uno, tuodominio.it`, eccetera. In ogni azienda
   aggiungi un'email **generica sul suo dominio** (`info@tuodominio.it`, `lavora@tuodominio.it`,
   `contatti@tuodominio.it`), oppure metti una pagina «Contatti» con quegli indirizzi.
   Indirizzi Gmail, PEC o con nome e cognome (`mario.rossi@…`) vengono scartati di proposito: in quel
   caso l'azienda finisce tra i «contatti a mano».
3. Seleziona le tre aziende → «Prepara selezionate» → in «Da inviare» controlla le lettere →
   «Invia selezionate».
4. Controlla:
   - che gli invii arrivino distanziati nel tempo (uno per giro, anche dopo una pausa);
   - che la candidatura compaia in Candidature con l'etichetta «Spontanea»;
   - rispondendo «non contattatemi più», che l'azienda risulti bloccata dopo la lettura della posta.
     La risposta deve arrivare dall'indirizzo a cui hai scritto, oppure da un'altra casella dello stesso
     dominio dell'azienda: da Gmail vale solo l'indirizzo esatto. La candidatura diventa «rifiutata» e
     non parte nessun sollecito.

## Google Places
Non provato: serve una chiave personale (Impostazioni → Fonti, cassaforte `api:google_places`) con un
tetto di quota impostato nella console Google.
