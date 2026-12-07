"""Pagine finte dei siti di recensioni (dati inventati, struttura ridotta a ciò che i lettori usano: JSON-LD di
schema.org, microdati `itemprop` e i link di ricerca). Il rendimento sulle pagine vere si prova in N4."""

import json

TRUSTPILOT_LD = {"@context": "https://schema.org", "@graph": [
    {"@type": "LocalBusiness", "name": "Acme Finta", "url": "https://acme-finta.it",
     "aggregateRating": {"@type": "AggregateRating", "ratingValue": "3,4", "bestRating": "5", "reviewCount": "120"}},
    {"@type": "Review", "reviewBody": "Consegna in ritardo di due settimane e nessuna risposta.",
     "datePublished": "2026-11-20T10:00:00Z", "reviewRating": {"ratingValue": "1"},
     "author": {"@type": "Person", "name": "Cliente Inventato"}},
    {"@type": "Review", "reviewBody": "Servizio gentile, prodotto come descritto.",
     "datePublished": "2026-10-02", "reviewRating": {"ratingValue": "5"}},
]}
TRUSTPILOT_REVIEWS = (f"<html><head><title>Acme Finta | Recensioni su acme-finta.it</title>"
                      f"<script type='application/ld+json'>{json.dumps(TRUSTPILOT_LD)}</script></head>"
                      "<body><h1>Acme Finta</h1>" + "<p>Testo della pagina.</p>" * 200 + "</body></html>")
TRUSTPILOT_SEARCH = ("<html><body><a href='/review/altra-ditta.it'>Altra Ditta</a>"
                     "<a href='/review/acme-finta.it'>Acme Finta</a>" + "<p>risultati</p>" * 200 + "</body></html>")
TRUSTPILOT_SEARCH_OTHER = ("<html><body><a href='/review/ditta-diversa.com'>Ditta Diversa</a>"
                           "<a href='/review/acme-finta-bis.it'>Acme Finta Bis</a>"
                           + "<p>risultati</p>" * 200 + "</body></html>")

GLASSDOOR_SEARCH = ("<html><body><a href='/Panoramica/Lavorare-presso-Acme-Finta-Bis-EI_IE999.11,25.htm'>Bis</a>"
                    "<a href='/Panoramica/Lavorare-presso-Acme-Finta-EI_IE123456.11,21.htm'>Acme Finta</a>"
                    + "<p>risultati</p>" * 200 + "</body></html>")
GLASSDOOR_LD = {"@context": "https://schema.org", "@type": "EmployerAggregateRating",
                "itemReviewed": {"@type": "Organization", "name": "Acme Finta"},
                "ratingValue": 2.9, "bestRating": 5, "ratingCount": 48}
GLASSDOOR_REVIEWS = (f"<html><head><script type='application/ld+json'>{json.dumps(GLASSDOOR_LD)}</script></head><body>"
                     "<div itemprop='review' itemscope><meta itemprop='datePublished' content='2026-11-03'>"
                     "<span itemprop='ratingValue' content='2'></span>"
                     "<p itemprop='reviewBody'>Stipendi pagati con un mese di ritardo, ambiente teso.</p></div>"
                     + "<p>Testo della pagina.</p>" * 200 + "</body></html>")

INDEED_COMPANIES = ("<html><body><a href='/cmp/Acme-Finta-Bis'>Acme Finta Bis</a>"
                    "<a href='/cmp/Acme-Finta-Srl'>Acme Finta Srl</a>"
                    "<a href='/cmp/Altra-Ditta'>Altra Ditta</a>" + "<p>aziende</p>" * 200 + "</body></html>")
INDEED_REVIEWS = ("<html><body><div itemprop='aggregateRating' itemscope>"
                  "<meta itemprop='ratingValue' content='3.8'><meta itemprop='reviewCount' content='31'></div>"
                  "<div itemprop='review'><meta itemprop='datePublished' content='2026-09-15'>"
                  "<span itemprop='reviewBody'>Turni lunghi ma colleghi disponibili.</span></div>"
                  + "<p>Testo della pagina.</p>" * 200 + "</body></html>")

NOTHING = "<html><body>" + "<p>Pagina senza recensioni.</p>" * 200 + "</body></html>"
