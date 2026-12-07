"""T9 (spec funzioni prima del collaudo §2.8, §5bis): cittadinanza e albi sono campi veri della scheda e non vanno
mai al cloud. Il filtro unico `CLOUD_EXCLUDED_BASICS` è di I0; qui la seconda difesa (`known_values` per numero e
nome dell'albo con la provincia) e i percorsi che mandano la scheda, con i campi nuovi salvati come li salva l'app."""

import contextlib
from typing import Any

import pytest
from sqlmodel import Session

from searchjob.ai import runner
from searchjob.privacy import PiiMap, pseudonymize
from searchjob.profiles import Sheet
from tests.privacy.test_cloud_paths import PATHS, SHEET
from tests.privacy.test_cloud_paths import env as env  # noqa: PLC0414 - fixture riusata

ALBO = {"nome": "Collegio dei Restauratori Finti", "provincia": "Montefinto", "numero": "CR-9031"}
T9_SHEET = Sheet.model_validate({**SHEET, "basics": {**SHEET["basics"], "citizenship": "Utopiana"},
                                 "albi": [ALBO]}).model_dump(mode="json", exclude_none=True)


@pytest.fixture()
def env_t9(env: dict[str, Any]) -> dict[str, Any]:
    db: Session = env["db"]
    env["profile"].sheet = T9_SHEET
    db.add(env["profile"])
    db.commit()
    return env


def test_known_values_have_albo_number_and_name_with_province(env_t9: dict[str, Any]) -> None:
    known = runner.known_values(env_t9["db"], env_t9["profile"].id)
    values = set(known.values())
    assert "CR-9031" in values
    assert "Collegio dei Restauratori Finti di Montefinto" in values
    assert "Collegio dei Restauratori Finti" not in values  # il nome da solo è anche il testo dei bandi
    assert "Utopiana" not in values  # la cittadinanza è protetta solo dall'esclusione («lingua italiana» resta)


def test_albo_masked_in_free_text_but_not_the_bare_name(env_t9: dict[str, Any]) -> None:
    known = runner.known_values(env_t9["db"], env_t9["profile"].id)
    text = "Iscritta al Collegio dei Restauratori Finti di Montefinto, posizione CR-9031."
    masked = pseudonymize(text, PiiMap(), known)
    assert "CR-9031" not in masked and "Montefinto" not in masked
    assert "ALBO" in masked and "NOME" not in masked  # il segnaposto dice che cosa è, non «nome»
    bando = "Requisito: iscrizione al Collegio dei Restauratori Finti. Cittadinanza italiana."  # falso positivo
    assert pseudonymize(bando, PiiMap(), known) == bando


def test_empty_albo_entry_adds_nothing(env_t9: dict[str, Any]) -> None:
    db: Session = env_t9["db"]
    env_t9["profile"].sheet = {"albi": [{"nome": None, "provincia": None, "numero": None}, {"nome": "Solo Nome"}]}
    db.add(env_t9["profile"])
    db.commit()
    known = runner.known_values(db, env_t9["profile"].id)
    assert not [k for k in known if k.startswith("albo")]


@pytest.mark.parametrize("path", PATHS, ids=list(PATHS))
def test_citizenship_and_albo_never_reach_the_cloud(env_t9: dict[str, Any], path: str) -> None:
    """Anche `draft_email` e `referral_draft` (spec §2.8, «Test»): la scheda vera con i campi nuovi."""
    with contextlib.suppress(Exception):  # risposta finta non valida: conta solo che cosa è partito
        PATHS[path](env_t9)
    fake = env_t9["fake"]
    assert fake.calls, "il percorso non ha chiamato il provider"
    sent = fake.sent_text()
    for value in ("Utopiana", "CR-9031", "Montefinto", "Restauratori Finti"):
        assert value not in sent, value


def test_short_albo_number_only_with_its_mark(env_t9: dict[str, Any]) -> None:
    """«412» da solo è una cifra qualunque di un bando: si toglie solo scritto come numero d'iscrizione."""
    db: Session = env_t9["db"]
    env_t9["profile"].sheet = {"albi": [{"nome": "Ordine Finto", "numero": "412"}]}
    db.add(env_t9["profile"])
    db.commit()
    known = runner.known_values(db, env_t9["profile"].id)
    # senza «albo» o «iscritta» vicino (lì basta il riconoscitore): conta solo il valore noto
    for text in ("Sono al n. 412.", "Sono al n.412.", "Sono al n° 412.", "Sono al n°412.", "Sono al nº 412.",
                 "Sono il nr. 412.", "Sono il nr.412.", "Sono il numero 412.", "Sono il Numero 412."):
        assert "412" not in pseudonymize(text, PiiMap(), known), text
    ordinary = "Graduatoria di 412 candidati, delibera 412/2026, n. 4120, numero 4120, n° 41."
    assert pseudonymize(ordinary, PiiMap(), known) == ordinary


@pytest.mark.parametrize("numero", ["9031", "A12"])
def test_long_or_lettered_albo_number_alone(env_t9: dict[str, Any], numero: str) -> None:
    db: Session = env_t9["db"]
    env_t9["profile"].sheet = {"albi": [{"numero": numero}]}
    db.add(env_t9["profile"])
    db.commit()
    assert numero in runner.known_values(db, env_t9["profile"].id).values()
