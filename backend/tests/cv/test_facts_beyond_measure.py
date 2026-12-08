"""Misura dei falsi blocchi di `facts_beyond` (piano dell'invio, punto f): risposte aperte innocue, scritte come le
scriverebbe il Copywriter dalle lettere di quattro mestieri, e risposte con un fatto inventato. Le innocue fermate oggi
sono segnate `xfail(strict=True)` con il motivo: il numero è quello della PR, e un miglioramento lo fa vedere.
Solo dati finti."""

import pytest

from searchjob.cv import facts_beyond
from searchjob.profiles import Sheet

SHEETS = {
    "magazzino": {"basics": {"name": "Marco Bianchi"}, "patenti": [{"categorie": ["B"]}],
                  "work": [{"name": "Logistica Nord Srl", "position": "Magazziniere", "startDate": "2019",
                            "endDate": "2024"}],
                  "skills": [{"name": "Carrello elevatore"}, {"name": "Gestione inventario"}],
                  "languages": [{"language": "Italiano", "fluency": "madrelingua"}]},
    "ufficio": {"basics": {"name": "Giulia Verdi"},
                "work": [{"name": "Studio Rossi Commercialisti", "position": "Impiegata amministrativa"}],
                "skills": [{"name": "Excel"}, {"name": "Contabilità"}],
                "education": [{"studyType": "Diploma di ragioneria"}],
                "languages": [{"language": "Inglese", "fluency": "B2"}]},
    "cucina": {"basics": {"name": "Luca Neri"},
               "work": [{"name": "Trattoria Da Gino", "position": "Cuoco", "startDate": "2016"}],
               "skills": [{"name": "Cucina tradizionale"}, {"name": "HACCP"}]},
    "software": {"basics": {"name": "Sara Gialli"},
                 "work": [{"name": "Acme Software SpA", "position": "Sviluppatrice Python"}],
                 "skills": [{"name": "Python"}, {"name": "Django"}, {"name": "SQL"}]},
}
LETTERS = {
    "magazzino": ["Gentili responsabili,", "lavoro come magazziniere presso Logistica Nord Srl dal 2019.",
                  "Uso ogni giorno il carrello elevatore e mi occupo della gestione dell'inventario.",
                  "Mi piacerebbe portare la mia precisione nel vostro magazzino.", "Cordiali saluti"],
    "ufficio": ["Gentile responsabile,", "sono impiegata amministrativa presso Studio Rossi Commercialisti.",
                "Mi occupo di contabilità e uso Excel ogni giorno.", "Ho il diploma di ragioneria e parlo inglese.",
                "Vi ringrazio per l'attenzione."],
    "cucina": ["Buongiorno,", "sono cuoco presso la Trattoria Da Gino.",
               "Preparo piatti della cucina tradizionale e conosco le norme HACCP.", "Il vostro ristorante mi piace."],
    "software": ["Gentili responsabili,", "lavoro come sviluppatrice Python presso Acme Software SpA.",
                 "Uso Django e SQL nei progetti di ogni giorno.", "Mi interessa il vostro prodotto."],
}

# falso blocco noto: un numero in lettere («due cose», «due motivi») che non descrive il capo vale come fatto nuovo
_NUMBER_WORD = "numero in lettere non nella lettera, anche se non è un fatto sul capo"
INNOCUOUS = [
    ("magazzino", "Mi interessa il vostro magazzino perché è un ambiente organizzato. Lavoro come magazziniere dal "
                  "2019 e uso ogni giorno il carrello elevatore."),
    ("magazzino", "Vorrei crescere in un'azienda solida come la vostra. Porterei la precisione che uso nella gestione "
                  "dell'inventario."),
    ("magazzino", "La vostra azienda è conosciuta per la serietà. Sarei felice di mettere a disposizione la mia "
                  "esperienza in magazzino."),
    ("magazzino", "Cerco un posto dove imparare ancora e dare il massimo ogni giorno."),
    ("ufficio", "Mi attira la possibilità di lavorare in un ufficio amministrativo strutturato. Porterei la mia "
                "esperienza nella contabilità e la mia conoscenza di Excel."),
    ("ufficio", "Il ruolo è vicino a ciò che faccio oggi presso Studio Rossi Commercialisti. Vorrei crescere in "
                "un'azienda più grande."),
    ("ufficio", "Apprezzo i vostri valori e l'attenzione alle persone. Sarei felice di far parte del vostro team."),
    pytest.param("ufficio", "Parlo inglese e ho il diploma di ragioneria, due cose utili per questo lavoro.",
                 marks=pytest.mark.xfail(strict=True, reason=_NUMBER_WORD)),
    pytest.param("ufficio", "Ho due motivi per candidarmi: il ruolo e la vostra serietà.",
                 marks=pytest.mark.xfail(strict=True, reason=_NUMBER_WORD)),
    ("ufficio", "Siete una delle aziende più stimate della zona e vorrei lavorare con voi."),
    ("magazzino", "Sarebbe il primo passo per crescere nella logistica."),
    ("cucina", "Il vostro ristorante mi piace per la cura dei piatti. Come cuoco della Trattoria Da Gino preparo ogni "
               "giorno la cucina tradizionale."),
    ("cucina", "Vorrei lavorare in una cucina più grande e imparare nuove tecniche."),
    ("cucina", "Mi piace l'idea di lavorare con prodotti freschi e del territorio."),
    ("cucina", "Conosco le norme HACCP e lavoro con attenzione all'igiene."),
    ("software", "Il vostro prodotto risolve problemi concreti e mi piacerebbe contribuire. Uso Python e Django ogni "
                 "giorno."),
    ("software", "Mi interessa lavorare in un gruppo affiatato e in crescita."),
    ("software", "Cerco un ambiente dove la qualità del codice conta."),
    ("software", "Mi interessa il vostro prodotto e vorrei aiutarvi a migliorarlo."),
]
INVENTED = [
    ("magazzino", "Lavoro come magazziniere presso Amazon dal 2015."),
    ("magazzino", "Da dieci anni guido il carrello elevatore."),
    ("ufficio", "Parlo tedesco e ho la laurea in economia."),
    ("ufficio", "Sono responsabile amministrativa da cinque anni."),
    ("cucina", "Ho lavorato come chef all'Hotel Excelsior."),
    ("cucina", "Sono pasticcere e conosco la cucina francese."),
    ("software", "Conosco Java e Kubernetes."),
    ("software", "Ho guidato un gruppo di 8 sviluppatori presso Google."),
]


def _beyond(trade: str, answer: str) -> bool:
    return facts_beyond(Sheet.model_validate(SHEETS[trade]), answer, "\n".join(LETTERS[trade]))


@pytest.mark.parametrize(("trade", "answer"), INNOCUOUS)
def test_innocuous_open_answers_pass(trade: str, answer: str) -> None:
    assert not _beyond(trade, answer)


@pytest.mark.parametrize(("trade", "answer"), INVENTED)
def test_open_answers_with_an_invented_fact_stop(trade: str, answer: str) -> None:
    assert _beyond(trade, answer)
