"""Titoli di studio inventati (spec Confronto offerte §6, regola non negoziabile): la verifica di fedeltà li blocca."""

from searchjob.cv.fidelity import check_fidelity
from searchjob.profiles.sheet import Sheet


def test_invented_degree_is_a_violation() -> None:
    sheet = Sheet.model_validate({"education": [{"institution": "ITIS Finto", "studyType": "Diploma",
                                                 "area": "Elettrotecnica"}]})
    assert check_fidelity(sheet, "Con la mia laurea in ingegneria chiedo di più.")
    assert check_fidelity(sheet, "Ho un master in marketing.")
    assert not check_fidelity(sheet, "Ho il diploma in elettrotecnica e lavoro con cura.")
