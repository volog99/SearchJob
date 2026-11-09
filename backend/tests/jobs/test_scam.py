import pytest

from searchjob.jobs.models import JobPosting
from searchjob.jobs.scam import scam_signals
from searchjob.jobs.score import scam_signals as alias

OK = JobPosting(title="Magazziniere", company="Logistica Finta Srl", salary_min=1300, salary_max=1500,
                salary_unit="netto_mese", url="https://www.logisticafinta.it/lavora/1",
                apply_email="hr@logisticafinta.it")
LEGIT = ("Cerchiamo un magazziniere con patentino del muletto. Contratto a tempo determinato CCNL Logistica, "
         "colloquio in sede a Bergamo. Inviare il CV a hr@logisticafinta.it")


def _flags(text: str, posting: JobPosting = OK) -> list[str]:
    return scam_signals(posting, text)


def test_legit_posting_no_signals() -> None:
    assert _flags(LEGIT) == [] and alias is scam_signals


@pytest.mark.parametrize(("text", "label"), [
    ("Guadagna mettendo mi piace ai video e scrivendo recensioni su Google, pagati per ogni task", "mi piace"),
    ("Entra nel nostro gruppo Telegram per ricevere i compiti giornalieri", "gruppo"),
    ("Per iniziare è richiesto un deposito di attivazione di 50 euro", "deposito"),
    ("Acquista il kit di formazione obbligatorio a 99 € prima di iniziare", "a pagamento"),
    ("Riceverai bonifici sul tuo conto e dovrai girarli ai nostri fornitori trattenendo il 10%", "bonifici"),
    ("Assunzione immediata senza colloquio, nessun contratto necessario, inizi domani", "senza colloquio"),
])
def test_each_signal(text: str, label: str) -> None:
    flags = _flags(f"{LEGIT} {text}")
    assert any(label in f.lower() for f in flags), flags


def test_free_email_for_company_with_website() -> None:
    posting = OK.model_copy(update={"apply_email": "logisticafinta.selezione@gmail.com"})
    assert any("email" in f.lower() for f in _flags(LEGIT, posting))
    small = OK.model_copy(update={"apply_email": "pizzeria.mario@gmail.com", "url": None})
    assert not any("email" in f.lower() for f in _flags(LEGIT, small))  # senza sito proprio è normale


def test_salary_far_above_reference() -> None:
    high = OK.model_copy(update={"salary_min": 4000, "salary_max": 5000})
    assert any("stipendio" in f.lower() for f in _flags(LEGIT, high))
    unknown_role = OK.model_copy(update={"title": "Astronauta", "salary_max": 9000})
    assert not any("stipendio" in f.lower() for f in _flags(LEGIT, unknown_role))
    ral = OK.model_copy(update={"salary_min": 26000, "salary_max": 30000, "salary_unit": "ral"})
    assert not any("stipendio" in f.lower() for f in _flags(LEGIT, ral))


def test_empty_posting_no_crash() -> None:
    flags = scam_signals(JobPosting(), "")
    assert flags == ["Annuncio anonimo: azienda non indicata (vietato dall'art. 9 d.lgs. 276/2003)"]
