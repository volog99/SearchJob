"""Eval dei ruoli AI: casi attesi su dati finti, con il provider finto (nessun token).

Ogni `tests/evals/<ruolo>/cases.yaml` elenca casi con:
- `payload`: i dati che il codice manda al ruolo; `skills` facoltative;
- `risposta`: ciò che risponde il modello finto (oggetto o testo);
- `atteso.valido`: la risposta passa lo schema del ruolo (false = scartata dopo un nuovo tentativo);
- `atteso.campi`: valori attesi nell'output; `atteso.prompt_contiene`: frasi obbligatorie del prompt di sistema;
- `atteso.non_inviato`: dati personali che non devono mai arrivare al provider (pseudonimizzazione);
- `atteso.fedele`: il testo dell'output supera (true) o no (false) la verifica di fedeltà alla scheda.
"""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlmodel import Session, delete, select

from searchjob.agent_errors.models import AgentError
from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.cv.fidelity import check_fidelity
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet
from tests.fakes.fake_provider import FakeProvider

EVALS = Path(__file__).parent
SHEET = {"basics": {"name": "Marco Bianchi", "email": "marco.bianchi@esempio.it", "phone": "333 123 4567",
                    "label": "Carrellista"},
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2021-03",
                   "highlights": ["Carico e scarico merci con carrello elevatore"]}],
         "skills": [{"name": "Carrello elevatore"}, {"name": "Gestione magazzino"}],
         "patenti": [{"categorie": ["B"]}]}


def _cases() -> list[Any]:
    out = []
    for path in sorted(EVALS.glob("*/cases.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        out += [pytest.param(data["ruolo"], case, id=f"{data['ruolo']}-{case['nome']}") for case in data["casi"]]
    return out


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


@pytest.fixture()
def profile(db: Session) -> Any:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Eval", sheet=SHEET)  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    yield p
    db.exec(delete(AgentError))  # type: ignore[call-overload]
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.delete(p)
    db.commit()


def test_every_eval_role_exists() -> None:
    roles = set(runner.roles_mod.list_roles(runner.ROLES_DIR))
    found = {p.parent.name for p in EVALS.glob("*/cases.yaml")}
    assert found and found <= roles


@pytest.mark.parametrize(("role", "case"), _cases())
def test_eval_case(role: str, case: dict, db: Session, profile: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    answer = case["risposta"] if isinstance(case["risposta"], str) else json.dumps(case["risposta"], ensure_ascii=False)
    fake = FakeProvider([answer, answer])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    expected = case.get("atteso") or {}
    if expected.get("valido", True):
        out = runner.run_role(role, case.get("payload") or {}, profile_id=profile.id, session=db,
                              skills=case.get("skills"))
        for key, value in (expected.get("campi") or {}).items():
            assert out.get(key) == value, key
        if "fedele" in expected:
            text = "\n".join(_strings(out))
            assert (not check_fidelity(Sheet.model_validate(SHEET), text)) is expected["fedele"]
    else:
        with pytest.raises(runner.AllModelsFailed):
            runner.run_role(role, case.get("payload") or {}, profile_id=profile.id, session=db,
                            skills=case.get("skills"))
    system = " ".join((fake.calls[0]["system"] or "").split())
    for phrase in expected.get("prompt_contiene") or []:
        assert phrase in system, phrase
    sent = json.dumps(fake.calls[0]["messages"], ensure_ascii=False)
    for secret in expected.get("non_inviato") or []:
        assert secret not in sent, secret
