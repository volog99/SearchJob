# Classificazione delle fonti dell'elenco (2026-12-04)

Generato da `scripts/classifica_fonti.py` (spec `2026-12-03-estrazione-locale-design.md` §3 e
`2026-12-04-js-formati-design.md` §3), senza AI. Esiti di `jobs.classify.Kind` più `adattatore` (lo legge
già un adattatore dedicato); «—» = sito non letto (il motivo dice perché). «JS» = pagina statica vuota che
si riempie solo con JavaScript (`serve_js`); «sito protetto» = pagina di verifica anti-bot, non si legge.
«Annunci» = offerte JSON-LD lette nella prova, solo per `jsonld_ats`. Nessun sito è stato attivato: si
sceglie nella pagina Fonti.

Totale 114: layout 51, non letto 23, solo_email 13, api_ufficiale 8, vietato 6, adattatore 6, endpoint_pubblico 4, jsonld_ats 3. Segnali: serve_js 1, protetti 9.

| Sito | Indirizzo | Esito | Motivo | Adattatore | JS | Annunci |
|---|---|---|---|---|---|---|
| Indeed | indeed.com | solo_email | Il portale vieta la lettura automatica nei termini d'uso | jobspy | — | — |
| LinkedIn Jobs | linkedin.com | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | — | — | — |
| InfoJobs | infojobs.it | solo_email | Il portale vieta la lettura automatica nei termini d'uso | — | — | — |
| Monster | monster.it | solo_email | Il portale vieta la lettura automatica nei termini d'uso | — | — | — |
| Jooble | jooble.org | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | jooble | — | — |
| Glassdoor | glassdoor.it | solo_email | Il portale vieta la lettura automatica nei termini d'uso | — | — | — |
| Subito.it Lavoro | subito.it | solo_email | sito protetto: avvisi email o a mano (accesso negato) | — | — | — |
| Bakeca.it Lavoro | bakeca.it | solo_email | sito protetto: avvisi email o a mano (Cloudflare (pagina di verifica)) (letta la sezione lavoro /annunci/altre-offerte-di-lavoro/) | — | — | — |
| Trovolavoro | trovolavoro.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /it/careers/latest_jobs) | — | — | — |
| Repubblica Lavoro | repubblica.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Adzuna | adzuna.it | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | adzuna | — | — |
| Careerjet | careerjet.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Talent.com | talent.com | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | — | — | — |
| Jora | jora.com | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | — | — | — |
| KitLavoro | kitlavoro.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (indizio: Cloudflare) | — | — | — |
| Lavoro.org | lavoro.org | — | irraggiungibile (connessione non riuscita) | — | — | — |
| Helplavoro | helplavoro.it | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | — | — | — |
| Cercolavoro | cercolavoro.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /offerte-di-lavoro) | — | — | — |
| Biancolavoro | biancolavoro.it | endpoint_pubblico | Dati degli annunci caricati dalla pagina in JSON | — | — | — |
| AlmaLaurea | almalaurea.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /servizi-per-le-imprese/pubblica-offerte-di-lavoro) | — | — | — |
| Joinrs | joinrs.com | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| JobTeaser | jobteaser.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /en/corporate/career-services) (indizio: Cloudflare) | — | — | — |
| Repubblica degli Stagisti | repubblicadeglistagisti.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /beststage/) | — | — | — |
| Stage4eu | stage4eu.it | api_ufficiale | Il sito offre un'API per sviluppatori | — | — | — |
| Career service delle università | — | — | indirizzo mancante | — | — | — |
| Politiche Giovanili | politichegiovanili.gov.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /comunicazione/avvisi-e-bandi/) | — | — | — |
| Scelgo il Servizio Civile | scelgoilserviziocivile.gov.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Vita.it | vita.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /sezioni/welfare-lavoro/) (indizio: Cloudflare) | — | — | — |
| Lavoro nel Sociale | lavoronelsociale.it | — | irraggiungibile (connessione non riuscita) | — | — | — |
| CSVnet | csvnet.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Idee in Rete | ideeinrete.coop | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| HappyAngel | happyangel.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /marketing-jobs/) | — | — | — |
| Workaway | workaway.info | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /en/info/careers) (indizio: Cloudflare) | — | — | — |
| WWOOF Italia | wwoof.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Worldpackers | worldpackers.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /blog/collections/travel-jobs) (indizio: Cloudflare) | — | — | — |
| Corpo Europeo di Solidarietà | europa.eu | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Volabo | volabo.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /servizi/bandi-e-concorsi) | — | — | — |
| InfoCooperazione | infocooperazione.it | — | irraggiungibile (connessione non riuscita) | — | — | — |
| Scambieuropei | scambieuropei.info | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /lavoro-malta-italiani/) (indizio: Cloudflare) | — | — | — |
| Portale dei Giovani | portaledeigiovani.it | — | risponde HTTP 400 | — | — | — |
| Informagiovani | — | — | indirizzo mancante | — | — | — |
| Adecco | adecco.com | adattatore | letto dall'adattatore dedicato «agency»; la pagina: Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /find-a-job) | agency | — | — |
| Randstad | randstad.it | api_ufficiale | Il sito offre un'API per sviluppatori | agency | — | — |
| Gi Group | mygigroup.com | — | irraggiungibile (connessione non riuscita) | — | — | — |
| Manpower | manpower.it | adattatore | letto dall'adattatore dedicato «agency»; la pagina: Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /it/trova-lavoro) (indizio: Cloudflare) | agency | — | — |
| Umana | umana.it | api_ufficiale | Il sito offre un'API per sviluppatori | agency | — | — |
| Synergie | synergie-italia.it | adattatore | letto dall'adattatore dedicato «agency»; la pagina: Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /candidato/offerte-di-lavoro) | agency | — | — |
| Openjobmetis | openjobmetis.it | solo_email | sito protetto: avvisi email o a mano (Imperva/Incapsula (blocco)) | — | — | — |
| Maw | maw.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /offerte-di-lavoro) (indizio: Cloudflare) | — | — | — |
| Lavoropiù | lavoropiu.it | endpoint_pubblico | Dati degli annunci caricati dalla pagina in JSON | — | — | — |
| Etjca | etjca.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /jobs.php); serve JavaScript (script oltre metà della pagina) | — | sì | — |
| Orienta | orienta.net | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /it/orienta-job/offerte-di-lavoro.html) (indizio: Cloudflare) | — | — | — |
| Kelly Services | kellyservices.it | jsonld_ats | Collegamento a una piattaforma di selezione nota | — | — | 0 |
| Page Personnel | pagepersonnel.it | — | reindirizza a Michael Page (michaelpage.it) | — | — | — |
| Michael Page | michaelpage.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /job-search) (indizio: Cloudflare) | — | — | — |
| Hays | hays.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (indizio: Cloudflare) | — | — | — |
| Humangest | humangest.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /servizi/somministrazione-di-lavoro/) | — | — | — |
| Tempor | tempor.it | api_ufficiale | Il sito offre un'API per sviluppatori | — | — | — |
| Ali Lavoro | alilavoro.it | endpoint_pubblico | API pubblica di workable | — | — | — |
| During | during.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Quanta | quanta.com | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Articolo1 | articolo1.it | — | irraggiungibile (connessione non riuscita) | — | — | — |
| e-work | e-workspa.it | jsonld_ats | Collegamento a una piattaforma di selezione nota | — | — | 0 |
| In Job | injob.com | endpoint_pubblico | Dati degli annunci caricati dalla pagina in JSON | — | — | — |
| inPA | inpa.gov.it | adattatore | letto dall'adattatore dedicato «inpa»; la pagina: Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /) | inpa | — | — |
| Cliclavoro | cliclavoro.gov.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /focus-on/sicurezza-sul-lavoro) (indizio: Cloudflare) | — | — | — |
| EURES | europa.eu | adattatore | letto dall'adattatore dedicato «eures»; la pagina: Nessun dato strutturato: serve imparare il layout della pagina | eures | — | — |
| Gazzetta Ufficiale | gazzettaufficiale.it | adattatore | letto dall'adattatore dedicato «gu_concorsi»; la pagina: Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /30giorni/concorsi) | gu_concorsi | — | — |
| Concorsi.it | concorsi.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /risultati/tirocini) | — | — | — |
| Concorsando | concorsando.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /blog/concorsi-pubblici/) (indizio: Cloudflare) | — | — | — |
| Portali regionali CPI (Lavoro per Te, Sintesi, Porta Futuro…) | — | — | indirizzo mancante | — | — | — |
| Welcome to the Jungle | welcometothejungle.com | solo_email | sito protetto: avvisi email o a mano (risponde HTTP 403 con una pagina) (letta la sezione lavoro /en/get-started/job-title) | — | — | — |
| Wellfound | wellfound.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (indizio: Cloudflare) | — | — | — |
| Techcompenso | techcompenso.com | solo_email | sito protetto: avvisi email o a mano (risponde HTTP 429 con una pagina) | — | — | — |
| Remote.co | remote.co | solo_email | sito protetto: avvisi email o a mano (accesso negato) | — | — | — |
| We Work Remotely | weworkremotely.com | jsonld_ats | Collegamento a una piattaforma di selezione nota | weworkremotely | — | 0 |
| Remotive | remotive.com | api_ufficiale | Il sito offre un'API per sviluppatori | remotive | — | — |
| Working Nomads | workingnomads.com | api_ufficiale | Il sito offre un'API per sviluppatori | — | — | — |
| Otta | otta.com | — | reindirizza a Welcome to the Jungle (welcometothejungle.com) | — | — | — |
| IProgrammatori | iprogrammatori.it | api_ufficiale | Il sito offre un'API per sviluppatori | — | — | — |
| Italian Tech Alliance | italiantechalliance.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (indizio: Cloudflare) | — | — | — |
| Full Remote | fullremote.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Remote Work Italia | remoteworkitalia.com | — | irraggiungibile (connessione non riuscita) | — | — | — |
| Developers Italia | developers.italia.it | api_ufficiale | Il sito offre un'API per sviluppatori | — | — | — |
| Talent Garden | talentgarden.org | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /en/careers) (indizio: Cloudflare) | — | — | — |
| Xing | xing.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /recruiting/jobs/create) | — | — | — |
| Product Management Italia | — | — | indirizzo mancante | — | — | — |
| Marketers | — | — | indirizzo mancante | — | — | — |
| Growth Hacking Italia | — | — | indirizzo mancante | — | — | — |
| Reddit r/ItaliaCareerAdvice e r/ItalyInformatica | — | — | indirizzo mancante | — | — | — |
| Hosco | hosco.com | solo_email | sito protetto: avvisi email o a mano (Cloudflare (pagina di verifica)) | — | — | — |
| Turismolavoro | turismolavoro.it | — | irraggiungibile (tempo scaduto) | — | — | — |
| Job in Tourism | jobintourism.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /offerte/) | — | — | — |
| FashionJobs | fashionjobs.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /contrat/Stage,5.html) (indizio: Cloudflare) | — | — | — |
| Nurse24 | nurse24.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /infermiere/concorsi-infermieri/notizie-concorsi-infermieri.html) | — | — | — |
| Edilportale | edilportale.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /news/sicurezza_sul_lavoro) | — | — | — |
| AgriLavoro | agrilavoro.it | — | irraggiungibile (connessione non riuscita) | — | — | — |
| Gambero Rosso | gamberorosso.it | solo_email | sito protetto: avvisi email o a mano (Cloudflare (pagina di verifica)) | — | — | — |
| Artribune | artribune.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /category/jobs/) (indizio: Cloudflare) | — | — | — |
| Exibart | exibart.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /categoria/bandi-e-concorsi/) | — | — | — |
| Trasporti-Italia / Lavoro Autisti | — | — | indirizzo mancante | — | — | — |
| Animazione turistica (Obiettivo Tropici, Samarcanda, Peter Pan, Art & Show) | — | — | indirizzo mancante | — | — | — |
| Romagna Creative District | — | — | indirizzo mancante | — | — | — |
| Freelancer.com | freelancer.com | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Malt | malt.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| AddLance | addlance.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /lavoro-freelance) | — | — | — |
| StarOfService | starofservice.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| ProntoPro | prontopro.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — | — |
| Cronoshare | cronoshare.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /offerte-lavoro/lavoro) | — | — | — |
| Sitly | sitly.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /lavoro-come-baby-sitter) (indizio: Cloudflare) | — | — | — |
| Superprof | superprof.it | solo_email | sito protetto: avvisi email o a mano (DataDome (captcha)) | — | — | — |
| Cambiare Vita / Mollo Tutto | — | — | indirizzo mancante | — | — | — |
| Expat.com | expat.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /en/jobs/) (indizio: Cloudflare) | — | — | — |
| Italiani.it | — | — | indirizzo mancante | — | — | — |
