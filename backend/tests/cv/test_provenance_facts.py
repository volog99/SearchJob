"""Provenienza (spec 2026-12-07 §6.5): è un fatto solo la frase con un appiglio (numero, nome, ruolo, competenza,
titolo di studio), e tutti i suoi appigli di lavoro o di studio stanno nella stessa voce della scheda."""

import pytest

from searchjob.cv import fidelity
from searchjob.profiles import Sheet

MASTER = Sheet.model_validate({
    "basics": {"name": "Mario Bianchi", "location": {"city": "Lecco"}},
    "work": [{"name": "Ditta Finta Srl", "position": "Magazziniere", "startDate": "01/2018", "endDate": "01/2024",
              "highlights": ["Carico e scarico merci", "Coordinati 4 colleghi"]},
             {"name": "Bar Inventato", "position": "Cameriere", "startDate": "01/2016", "endDate": "01/2017"}],
    "education": [{"institution": "Istituto Immaginario", "studyType": "Diploma", "area": "elettrotecnica"}],
    "skills": [{"name": "Carrello elevatore"}],
    "languages": [{"language": "Inglese", "fluency": "B1"}],
    "patenti": [{"categorie": ["B"]}],
})

# Lettera tipica e vera per MASTER: deve passare intera (nessuna frase bloccata).
LETTER = """Lecco, 7 dicembre 2026

Spett.le Logistica Esempio Srl
Alla cortese attenzione del Dott. Rossi

Oggetto: candidatura per la posizione di magazziniere – rif. 4521

Egregio Dott. Rossi,
con la presente desidero propormi per la posizione di magazziniere pubblicata sul vostro sito.
Ho letto con interesse il vostro annuncio su Indeed. Dal 2018 al 2024 ho lavorato come magazziniere presso Ditta
Finta Srl, dove mi occupavo di carico e scarico merci e ho coordinato una squadra di 4 colleghi.
In sei anni presso Ditta Finta ho imparato a lavorare con precisione anche sotto pressione.
So usare il carrello elevatore e ho la patente B. Ho un diploma in elettrotecnica e parlo inglese.
Sono una persona precisa, affidabile e abituata a lavorare in squadra.
Abito a Lecco e sono disponibile da subito, anche su turni.
Resto a disposizione per un colloquio e allego il mio curriculum.
Ringraziando per l'attenzione, porgo cordiali saluti.

Mario Bianchi"""


def _one(text: str, master: Sheet = MASTER) -> fidelity.Provenance:
    (item,) = fidelity.provenance(master, text)
    return item


def test_a_true_typical_letter_passes_whole() -> None:
    found = fidelity.provenance(MASTER, LETTER)
    assert fidelity.unsupported(found) == []
    assert len(found) == 16
    facts = {p.sentence[:20]: p.ref for p in found if p.kind == "fatto"}
    assert facts["Dal 2018 al 2024 ho "] == "work[0]"
    assert facts["Ho un diploma in ele"] == "education[0]"
    assert facts["Mario Bianchi"] == "basics.name"


def test_with_an_empty_profile_the_letter_blocks_only_its_facts() -> None:
    blocked = [p.sentence[:12] for p in fidelity.unsupported(fidelity.provenance(Sheet(), LETTER))]
    assert blocked == ["Dal 2018 al ", "In sei anni ", "So usare il ", "Ho un diplom", "Abito a Lecc", "Mario Bianch"]


@pytest.mark.parametrize("text", [
    "Lecco, 7 dicembre 2026",
    "Milano, 07/12/2026",
    "Gentile responsabile,",
    "Egregio Dott. Rossi,",
    "Gentile Sig.ra Verdi, la ringrazio.",
    "Spett.le Azienda Esempio,",
    "Oggetto: candidatura per la posizione di saldatore",
    "Con la presente invio la mia candidatura.",
    "Vorrei candidarmi per la posizione di saldatore.",
    "Mi candido per il ruolo di magazziniere presso la vostra azienda.",
    "Ho visto il vostro annuncio su InfoJobs.",
    "Sono una persona precisa e puntuale.",
    "Sono molto interessato alla vostra proposta.",
    "Mi sono occupato di carico e scarico merci.",
    "Resto a disposizione per un colloquio.",
    "Grazie per l'attenzione.",
    "Cordiali saluti",
    "Allego il mio curriculum.",
    "Nel corso del tempo ho imparato a lavorare in squadra.",
    "Ritengo di avere le competenze adatte per il ruolo.",
    "In attesa di un Suo riscontro, porgo distinti saluti.",
])
def test_sentences_without_hooks_are_free(text: str) -> None:
    for master in (MASTER, Sheet()):
        assert _one(text, master).kind == "libera"


@pytest.mark.parametrize(("text", "ref"), [
    ("Ho lavorato come magazziniere presso Ditta Finta.", "work[0]"),
    ("Ho coordinato quattro colleghi.", "work[0]"),
    ("Ho lavorato sei anni presso Ditta Finta.", "work[0]"),
    ("Dal 2016 al 2017 ho fatto il cameriere al Bar Inventato.", "work[1]"),
    ("Prima ho lavorato come cameriere al Bar Inventato, dal 2016 al 2017.", "work[1]"),
    ("Negli ultimi sei anni ho lavorato in Ditta Finta come magazziniere.", "work[0]"),
    ("Ho una buona conoscenza dell'inglese.", "languages[0]"),
    ("Mi sono diplomato in elettrotecnica all'Istituto Immaginario.", "education[0]"),
    ("So usare il carrello elevatore.", "skills[0]"),
    ("Ho guidato il carrello elevatore come magazziniere.", "work[0]"),
    ("Ho la patente B.", "patenti[0]"),
    ("Ho 6 anni di esperienza.", "work"),
    ("Mario Bianchi", "basics.name"),
])
def test_supported_facts_cite_one_entry(text: str, ref: str) -> None:
    item = _one(text)
    assert (item.kind, item.ref) == ("fatto", ref)


@pytest.mark.parametrize("text", [
    # (a) la cortesia in apertura non nasconde il fatto; i numeri in lettere contano
    "Sono entusiasta di candidarmi dopo dieci anni come saldatore in Fincantieri.",
    "Gentile responsabile, ho dieci anni di esperienza come saldatore.",
    "Vorrei mettere a frutto la mia esperienza di saldatore.",
    "Mi candido, essendo saldatore.",
    "Resto a disposizione, so saldare.",
    "Mi candido come saldatore con 12 anni di esperienza.",
    # (b) appigli presi da voci diverse della scheda
    "Ho lavorato come cameriere presso Ditta Finta.",
    "Dal 2016 al 2017 ho lavorato come magazziniere.",
    "Dal 2018 al 2024 ho fatto il cameriere.",
    "Ho coordinato 4 colleghi al Bar Inventato.",
    "Ho un diploma in elettrotecnica presso Ditta Finta.",
    # appigli che la scheda non ha
    "Ho lavorato come saldatore.",
    "Ho lavorato presso Acciaierie Altrove.",
    "Fincantieri mi ha formato.",
    "Ho lavorato presso Ditta Finta dal 2012.",
    "Ho una laurea in ingegneria.",
    "Conosco il tornio.",
    "Ho coordinato dodici colleghi.",
    "Ho 20 anni di esperienza.",
    "Ho la patente C.",
    "Parlo tedesco.",
    "Sono saldatore.",
    "Saldatore qualificato.",
])
def test_invented_facts_block(text: str) -> None:
    assert fidelity.unsupported(fidelity.provenance(MASTER, text))


def test_a_role_or_number_is_not_cited_from_skills_alone() -> None:
    master = Sheet.model_validate({"skills": [{"name": "Saldatore a filo"}, {"name": "Saldatura 3 metodi"}]})
    for text in ("Ho lavorato come saldatore.", "Ho lavorato 3 anni.",
                 "Conosco la saldatura e ho lavorato come saldatore."):
        assert fidelity.unsupported(fidelity.provenance(master, text))
    assert _one("Conosco la saldatura.", master).ref == "skills[1]"


def test_two_jobs_in_one_sentence_block_even_if_true() -> None:
    # Limite voluto della regola: due voci nella stessa frase non si distinguono da un fatto mescolato; la lettera
    # le scrive in due frasi.
    text = "Ho lavorato sia come magazziniere presso Ditta Finta sia come cameriere al Bar Inventato."
    assert fidelity.unsupported(fidelity.provenance(MASTER, text))


def test_a_wrapped_line_stays_one_sentence() -> None:
    found = fidelity.provenance(MASTER, "Ho lavorato come cameriere\npresso Ditta Finta.")
    assert [p.ref for p in found] == [None]


def test_a_letter_is_split_in_sentences() -> None:
    letter = "Gentile responsabile,\nho la patente B. Conosco il tornio.\nCordiali saluti\nMario Bianchi"
    found = fidelity.provenance(MASTER, letter)
    assert [p.sentence for p in fidelity.unsupported(found)] == ["Conosco il tornio."]
    assert len(found) == 5
