"""Provenienza (spec dell'invio §6.5): la patente è un fatto a sé, come una competenza. Una frase vera che unisce un
ruolo e la patente («sono un carrellista con patente B») non blocca; una patente che il profilo non ha sì.
Visto agganciando `provenance` a `gate.pre` (tappa I1b): ogni lettera così si sarebbe fermata in «Da solo»."""

import pytest

from searchjob.cv import fidelity
from searchjob.profiles import Sheet

MASTER = Sheet.model_validate({"basics": {"name": "Marco Bianchi"}, "patenti": [{"categorie": ["B"]}],
                               "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}]})


@pytest.mark.parametrize("text", ["sono un carrellista con patente B.",
                                  "Lavoro come carrellista presso Logistica Nord e ho la patente B."])
def test_role_and_licence_from_different_entries_pass(text: str) -> None:
    assert fidelity.unsupported(fidelity.provenance(MASTER, text)) == []


@pytest.mark.parametrize("text", ["sono un carrellista con patente C.",
                                  "Lavoro come saldatore e ho la patente B."])
def test_a_licence_or_a_role_the_profile_lacks_still_blocks(text: str) -> None:
    assert fidelity.unsupported(fidelity.provenance(MASTER, text)) != []
