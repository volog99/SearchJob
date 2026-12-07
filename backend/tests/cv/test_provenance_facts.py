"""Provenienza (spec 2026-12-07 §6.5): ogni affermazione fattuale cita la scheda, cortesia e motivazione sono libere."""

import pytest

from searchjob.cv import fidelity
from searchjob.profiles import Sheet

MASTER = Sheet.model_validate({
    "basics": {"name": "Mario Finti"},
    "work": [{"name": "Ditta Finta Srl", "position": "Magazziniere", "startDate": "01/2018", "endDate": "01/2024",
              "highlights": ["Carico e scarico merci", "Coordinati 4 colleghi"]},
             {"name": "Bar Inventato", "position": "Cameriere", "startDate": "01/2016", "endDate": "01/2017"}],
    "education": [{"institution": "Istituto Immaginario", "studyType": "Diploma", "area": "elettrotecnica"}],
    "skills": [{"name": "Carrello elevatore"}],
    "patenti": [{"categorie": ["B"]}],
})


def _one(text: str, master: Sheet = MASTER) -> fidelity.Provenance:
    (item,) = fidelity.provenance(master, text)
    return item


@pytest.mark.parametrize("text", [
    "Gentile responsabile,",
    "Spett.le Azienda Esempio,",
    "Vorrei candidarmi per la posizione di saldatore.",
    "Mi candido per il ruolo di magazziniere presso la vostra azienda.",
    "Sono molto interessato alla vostra proposta.",
    "Resto a disposizione per un colloquio.",
    "Grazie per l'attenzione.",
    "Cordiali saluti",
    "Allego il mio curriculum.",
])
def test_courtesy_and_motivation_are_free(text: str) -> None:
    for master in (MASTER, Sheet()):
        assert _one(text, master).kind == "libera"


@pytest.mark.parametrize(("text", "ref"), [
    ("Ho lavorato come magazziniere presso Ditta Finta.", "work[0]"),
    ("Mi sono occupato di carico e scarico merci.", "work[0]"),
    ("Ho coordinato 4 colleghi.", "work[0]"),
    ("Ho un diploma in elettrotecnica.", "education[0]"),
    ("So usare il carrello elevatore.", "skills[0]"),
    ("Ho la patente B.", "patenti[0]"),
    ("Ho 6 anni di esperienza.", "work"),
    ("Mario Finti", "basics.name"),
])
def test_supported_facts_cite_the_sheet(text: str, ref: str) -> None:
    item = _one(text)
    assert (item.kind, item.ref) == ("fatto", ref)


@pytest.mark.parametrize("text", [
    "Ho lavorato come saldatore.",  # ruolo
    "Ho lavorato presso Acciaierie Altrove.",  # datore
    "Ho lavorato come cameriere presso Ditta Finta.",  # ruolo di un altro datore
    "Ho lavorato presso Ditta Finta dal 2012.",  # data
    "Ho una laurea in ingegneria.",  # titolo di studio
    "Conosco il tornio.",  # competenza
    "Ho coordinato 12 colleghi.",  # numero
    "Ho 20 anni di esperienza.",
    "Ho la patente C.",
    "Sono saldatore.",
    "Saldatore qualificato.",
    "Vorrei mettere a frutto la mia esperienza di saldatore.",  # fatto dentro la motivazione
    "Mi candido, essendo saldatore.",
    "Resto a disposizione, so saldare.",
])
def test_unsupported_facts_block(text: str) -> None:
    assert fidelity.unsupported(fidelity.provenance(MASTER, text))


def test_a_letter_is_split_in_sentences() -> None:
    letter = "Gentile responsabile,\nho la patente B. Conosco il tornio.\nCordiali saluti\nMario Finti"
    found = fidelity.provenance(MASTER, letter)
    assert [p.sentence for p in fidelity.unsupported(found)] == ["Conosco il tornio."]
    assert len(found) == 5
