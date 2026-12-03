# Classificazione delle fonti dell'elenco (2026-12-03)

Generato da `scripts/classifica_fonti.py` (spec `2026-12-03-estrazione-locale-design.md` §3), senza AI.
Esiti di `jobs.classify.Kind`; «—» = sito non letto (il motivo dice perché). «Annunci» = offerte JSON-LD
lette nella prova, solo per `jsonld_ats`. Nessun sito è stato attivato: si sceglie nella pagina Fonti.

Totale 114: layout 56, non letto 30, api_ufficiale 8, solo_email 7, vietato 6, endpoint_pubblico 4, jsonld_ats 3.

| Sito | Indirizzo | Esito | Motivo | Adattatore | Annunci |
|---|---|---|---|---|---|
| Indeed | indeed.com | solo_email | Il portale vieta la lettura automatica nei termini d'uso | jobspy | — |
| LinkedIn Jobs | linkedin.com | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | — | — |
| InfoJobs | infojobs.it | solo_email | Il portale vieta la lettura automatica nei termini d'uso | — | — |
| Monster | monster.it | solo_email | Il portale vieta la lettura automatica nei termini d'uso | — | — |
| Jooble | jooble.org | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | jooble | — |
| Glassdoor | glassdoor.it | solo_email | Il portale vieta la lettura automatica nei termini d'uso | — | — |
| Subito.it Lavoro | subito.it | — | risponde HTTP 403 | — | — |
| Bakeca.it Lavoro | bakeca.it | — | risponde HTTP 403 | — | — |
| Trovolavoro | trovolavoro.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /it/careers/latest_jobs) | — | — |
| Repubblica Lavoro | repubblica.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Adzuna | adzuna.it | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | adzuna | — |
| Careerjet | careerjet.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Talent.com | talent.com | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | — | — |
| Jora | jora.com | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | — | — |
| KitLavoro | kitlavoro.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Lavoro.org | lavoro.org | — | irraggiungibile (ConnectError) | — | — |
| Helplavoro | helplavoro.it | vietato | Sito che SearchJob non legge (rete privata, portale vietato o aggregatore) | — | — |
| Cercolavoro | cercolavoro.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /offerte-di-lavoro) | — | — |
| Biancolavoro | biancolavoro.it | endpoint_pubblico | Dati degli annunci caricati dalla pagina in JSON | — | — |
| AlmaLaurea | almalaurea.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /servizi-per-le-imprese/pubblica-offerte-di-lavoro) | — | — |
| Joinrs | joinrs.com | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| JobTeaser | jobteaser.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /en/corporate/career-services) | — | — |
| Repubblica degli Stagisti | repubblicadeglistagisti.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /beststage/) | — | — |
| Stage4eu | stage4eu.it | api_ufficiale | Il sito offre un'API per sviluppatori | — | — |
| Career service delle università | — | — | indirizzo mancante | — | — |
| Politiche Giovanili | politichegiovanili.gov.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /comunicazione/avvisi-e-bandi/) | — | — |
| Scelgo il Servizio Civile | scelgoilserviziocivile.gov.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Vita.it | vita.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /sezioni/welfare-lavoro/) | — | — |
| Lavoro nel Sociale | lavoronelsociale.it | — | irraggiungibile (ConnectError) | — | — |
| CSVnet | csvnet.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Idee in Rete | ideeinrete.coop | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| HappyAngel | happyangel.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /marketing-jobs/) | — | — |
| Workaway | workaway.info | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /en/info/careers) | — | — |
| WWOOF Italia | wwoof.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Worldpackers | worldpackers.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /blog/collections/travel-jobs) | — | — |
| Corpo Europeo di Solidarietà | europa.eu | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Volabo | volabo.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /servizi/bandi-e-concorsi) | — | — |
| InfoCooperazione | infocooperazione.it | — | irraggiungibile (ConnectError) | — | — |
| Scambieuropei | scambieuropei.info | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /lavoro-malta-italiani/) | — | — |
| Portale dei Giovani | portaledeigiovani.it | — | risponde HTTP 400 | — | — |
| Informagiovani | — | — | indirizzo mancante | — | — |
| Adecco | adecco.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /find-a-job) | agency | — |
| Randstad | randstad.it | api_ufficiale | Il sito offre un'API per sviluppatori | agency | — |
| Gi Group | mygigroup.com | — | irraggiungibile (ConnectError) | — | — |
| Manpower | manpower.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /it/trova-lavoro) | agency | — |
| Umana | umana.it | api_ufficiale | Il sito offre un'API per sviluppatori | agency | — |
| Synergie | synergie-italia.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /candidato/offerte-di-lavoro) | agency | — |
| Openjobmetis | openjobmetis.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Maw | maw.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /offerte-di-lavoro) | — | — |
| Lavoropiù | lavoropiu.it | endpoint_pubblico | Dati degli annunci caricati dalla pagina in JSON | — | — |
| Etjca | etjca.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /jobs.php) | — | — |
| Orienta | orienta.net | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /it/orienta-job/offerte-di-lavoro.html) | — | — |
| Kelly Services | kellyservices.it | jsonld_ats | Collegamento a una piattaforma di selezione nota | — | 0 |
| Page Personnel | pagepersonnel.it | — | reindirizza a Michael Page (michaelpage.it) | — | — |
| Michael Page | michaelpage.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /job-search) | — | — |
| Hays | hays.it | solo_email | robots.txt vieta la lettura automatica: si usano gli avvisi email (letta la sezione lavoro /it-IT/ricerca-offerte) | — | — |
| Humangest | humangest.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /servizi/somministrazione-di-lavoro/) | — | — |
| Tempor | tempor.it | api_ufficiale | Il sito offre un'API per sviluppatori | — | — |
| Ali Lavoro | alilavoro.it | endpoint_pubblico | API pubblica di workable | — | — |
| During | during.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Quanta | quanta.com | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Articolo1 | articolo1.it | — | irraggiungibile (ConnectError) | — | — |
| e-work | e-workspa.it | jsonld_ats | Collegamento a una piattaforma di selezione nota | — | 0 |
| In Job | injob.com | endpoint_pubblico | Dati degli annunci caricati dalla pagina in JSON | — | — |
| inPA | inpa.gov.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /) | inpa | — |
| Cliclavoro | cliclavoro.gov.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /focus-on/sicurezza-sul-lavoro) | — | — |
| EURES | europa.eu | layout | Nessun dato strutturato: serve imparare il layout della pagina | eures | — |
| Gazzetta Ufficiale | gazzettaufficiale.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /30giorni/concorsi) | gu_concorsi | — |
| Concorsi.it | concorsi.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /risultati/tirocini) | — | — |
| Concorsando | concorsando.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /blog/concorsi-pubblici/) | — | — |
| Portali regionali CPI (Lavoro per Te, Sintesi, Porta Futuro…) | — | — | indirizzo mancante | — | — |
| Welcome to the Jungle | welcometothejungle.com | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Wellfound | wellfound.com | solo_email | robots.txt vieta la lettura automatica: si usano gli avvisi email (letta la sezione lavoro /jobs/signup) | — | — |
| Techcompenso | techcompenso.com | — | risponde HTTP 429 | — | — |
| Remote.co | remote.co | — | risponde HTTP 403 | — | — |
| We Work Remotely | weworkremotely.com | jsonld_ats | Collegamento a una piattaforma di selezione nota | weworkremotely | 0 |
| Remotive | remotive.com | api_ufficiale | Il sito offre un'API per sviluppatori | remotive | — |
| Working Nomads | workingnomads.com | api_ufficiale | Il sito offre un'API per sviluppatori | — | — |
| Otta | otta.com | — | reindirizza a Welcome to the Jungle (welcometothejungle.com) | — | — |
| IProgrammatori | iprogrammatori.it | api_ufficiale | Il sito offre un'API per sviluppatori | — | — |
| Italian Tech Alliance | italiantechalliance.com | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Full Remote | fullremote.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Remote Work Italia | remoteworkitalia.com | — | irraggiungibile (ConnectError) | — | — |
| Developers Italia | developers.italia.it | api_ufficiale | Il sito offre un'API per sviluppatori | — | — |
| Talent Garden | talentgarden.org | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /en/careers) | — | — |
| Xing | xing.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /recruiting/jobs/create) | — | — |
| Product Management Italia | — | — | indirizzo mancante | — | — |
| Marketers | — | — | indirizzo mancante | — | — |
| Growth Hacking Italia | — | — | indirizzo mancante | — | — |
| Reddit r/ItaliaCareerAdvice e r/ItalyInformatica | — | — | indirizzo mancante | — | — |
| Hosco | hosco.com | — | risponde HTTP 403 | — | — |
| Turismolavoro | turismolavoro.it | — | irraggiungibile (ReadTimeout) | — | — |
| Job in Tourism | jobintourism.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /offerte/) | — | — |
| FashionJobs | fashionjobs.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /contrat/Stage,5.html) | — | — |
| Nurse24 | nurse24.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /infermiere/concorsi-infermieri/notizie-concorsi-infermieri.html) | — | — |
| Edilportale | edilportale.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /news/sicurezza_sul_lavoro) | — | — |
| AgriLavoro | agrilavoro.it | — | irraggiungibile (ConnectError) | — | — |
| Gambero Rosso | gamberorosso.it | — | risponde HTTP 403 | — | — |
| Artribune | artribune.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /category/jobs/) | — | — |
| Exibart | exibart.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /categoria/bandi-e-concorsi/) | — | — |
| Trasporti-Italia / Lavoro Autisti | — | — | indirizzo mancante | — | — |
| Animazione turistica (Obiettivo Tropici, Samarcanda, Peter Pan, Art & Show) | — | — | indirizzo mancante | — | — |
| Romagna Creative District | — | — | indirizzo mancante | — | — |
| Freelancer.com | freelancer.com | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| Malt | malt.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| AddLance | addlance.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /lavoro-freelance) | — | — |
| StarOfService | starofservice.it | layout | Nessun dato strutturato: serve imparare il layout della pagina | — | — |
| ProntoPro | prontopro.it | solo_email | robots.txt vieta la lettura automatica: si usano gli avvisi email (letta la sezione lavoro /positions) | — | — |
| Cronoshare | cronoshare.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /offerte-lavoro/lavoro) | — | — |
| Sitly | sitly.it | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /lavoro-come-baby-sitter) | — | — |
| Superprof | superprof.it | — | risponde HTTP 403 | — | — |
| Cambiare Vita / Mollo Tutto | — | — | indirizzo mancante | — | — |
| Expat.com | expat.com | layout | Nessun dato strutturato: serve imparare il layout della pagina (letta la sezione lavoro /en/jobs/) | — | — |
| Italiani.it | — | — | indirizzo mancante | — | — |
