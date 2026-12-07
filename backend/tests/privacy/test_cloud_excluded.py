"""Tappa I0: filtro unico `CLOUD_EXCLUDED_BASICS`, valori noti estesi e riconoscitori nuovi (codice fiscale per
forma, matricola con etichetta), ciascuno con il suo falso positivo."""

import json
import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.models import User
from searchjob.privacy import CLOUD_EXCLUDED_BASICS, drop_excluded
from searchjob.privacy.pseudonymize import PiiMap, pseudonymize
from searchjob.privacy.recognizers import find_pii
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {
    "name": "Giulia Ferrandi", "phone": "+39 347 555 0199", "url": "https://www.linkedin.com/in/giulia-finta-77/",
    "birthDate": "1987-04-03", "citizenship": "Utopiana",
    "profiles": [{"network": "GitHub", "url": "https://github.com/giuliafinta77"}],
    "location": {"address": "Via dei Tigli 14", "postalCode": "20199", "city": "Borgoliveto", "region": "Valdinera"}},
    "albi": [{"nome": "Albo dei Periti Finti", "numero": "PF-4471"}]}
BIRTH_FORMS = ("1987-04-03", "03/04/1987", "03-04-1987", "03.04.1987")


def _known(db: Session, sheet: dict | None) -> dict[str, str]:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Prova I0", sheet=sheet)  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    return runner.known_values(db, profile.id)


# --- filtro unico -------------------------------------------------------------------------------------------------

def test_excluded_list_is_typed_and_covers_the_spec() -> None:
    assert {"birthdate", "citizenship", "cittadinanza", "albi", "address", "indirizzo"} <= set(CLOUD_EXCLUDED_BASICS)


def test_drop_excluded_at_any_depth_keeps_the_rest() -> None:
    payload = {"profilo": {"basics": {"name": "X", "birthDate": "1987-04-03", "Cittadinanza": "Utopiana",
                                      "location": {"address": "Via dei Tigli 14", "city": "Borgoliveto"}}},
               "risultati": [{"risultato": {"basics": {"data_di_nascita": "03/04/1987", "nazionalità": "Utopiana"},
                                            "albi": [{"numero": "PF-4471"}]}}],
               "testo": "address"}
    out = json.dumps(drop_excluded(payload), ensure_ascii=False)
    for gone in ("1987", "Utopiana", "Tigli", "PF-4471"):
        assert gone not in out
    assert '"city": "Borgoliveto"' in out and '"testo": "address"' in out and '"name": "X"' in out


def test_drop_excluded_leaves_similar_keys() -> None:
    """Falso positivo: chiavi che contengono una parola esclusa ma sono altro restano."""
    payload = {"email_address_hint": "a", "capitale": "b", "indirizzo_email": "c", "capacita": "d"}
    assert drop_excluded(payload) == payload


# --- riconoscitori ----------------------------------------------------------------------------------------------

def test_cf_with_wrong_check_digit_is_masked() -> None:
    out = pseudonymize("Codice: RSSMRA80A01H501X, valido RSSMRA80A01H501U", PiiMap(), {})
    assert "RSSMRA" not in out and out.count("<CF_") == 2


def test_cf_shape_without_digits_and_wrong_check_is_not_masked() -> None:
    """Falso positivo: 16 lettere nella forma (omocodia completa) senza cifra giusta: un codice prodotto, non un CF."""
    assert find_pii("Articolo ABCDEFLMALMXMNPZ in magazzino", {}) == []


def test_cf_inside_a_longer_code_is_not_masked() -> None:
    assert find_pii("Lotto XRSSMRA80A01H501XY spedito", {}) == []


@pytest.mark.parametrize("text", ["matricola: AB12345", "Matricola AB12345", "n. matricola AB12345",
                                  "numero di matricola: AB12345", "N° matricola AB-12345"])
def test_labelled_matricola_is_masked(text: str) -> None:
    out = pseudonymize(f"Risposta: {text}.", PiiMap(), {})
    assert "12345" not in out and "<MATRICOLA_1>" in out


def test_matricola_word_without_a_code_is_not_masked() -> None:
    """Falso positivo: «matricola» seguita da una parola senza cifre."""
    text = "La matricola aziendale sarà comunicata in sede; numero di matricola: da assegnare"
    assert pseudonymize(text, PiiMap(), {}) == text


# --- valori noti --------------------------------------------------------------------------------------------------

def test_known_values_cover_birth_date_urls_places_codes(db: Session) -> None:
    known = _known(db, SHEET)
    text = (f"Nata {BIRTH_FORMS[1]} (anche {BIRTH_FORMS[0]}, {BIRTH_FORMS[2]}, {BIRTH_FORMS[3]}, 3/4/1987). "
            "Profilo linkedin.com/in/giulia-finta-77 e https://github.com/giuliafinta77. Abito a Borgoliveto (Valdinera),"
            " CAP 20199, Via dei Tigli 14, tel. 347 5550199. Iscritta all'Albo dei Periti Finti n. PF-4471.")
    out = pseudonymize(text, PiiMap(), known)
    for gone in (*BIRTH_FORMS, "3/4/1987", "giulia-finta-77", "giuliafinta77", "Borgoliveto", "Valdinera", "20199",
                 "Tigli", "5550199", "Periti Finti", "PF-4471"):
        assert gone not in out, gone
    assert "Utopiana" not in known.values()  # la cittadinanza sta solo nel filtro


def test_known_values_empty_profile_does_not_break(db: Session) -> None:
    names = set(_known(db, None))  # restano solo i nomi (profilo e utente)
    assert all(k.startswith(("nome", "cognome")) for k in names)
    known = _known(db, {"basics": {"birthDate": "non so", "url": "", "location": None, "profiles": None}, "albi": None})
    assert {k: v for k, v in known.items() if not k.startswith(("nome", "cognome"))} == {"nascita": "non so"}


def test_short_province_code_masks_only_the_code(db: Session) -> None:
    """Falso positivo: la sigla «MI» del profilo non toglie il «mi» delle frasi."""
    known = _known(db, {"basics": {"location": {"region": "MI", "city": "Ne"}}})
    out = pseudonymize("Mi chiamo così e mi piace Milano (MI); ne parlo a Ne. RESIDENZA: NE", PiiMap(), known)
    assert out.startswith("Mi chiamo così e mi piace Milano (") and "ne parlo a <LUOGO_" in out and "(MI)" not in out
    assert "RESIDENZA: <LUOGO_" in out


# --- uscite del server MCP (il client è un'AI cloud) ------------------------------------------------------------

def test_mcp_outputs_drop_excluded_keys_and_mask_known_values(db: Session) -> None:
    from searchjob.api.mcp_server.context import masked

    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"I0 mcp {uuid.uuid4().hex[:8]}", sheet=SHEET)  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    out = masked(db, profile.id, {"link": "https://lavoro.example/annuncio/1", "scheda": SHEET,
                                  "righe": ({"basics": {"cittadinanza": "Utopiana"}}, "Vivo a Borgoliveto")},
                 public=("link",))
    sent = json.dumps(out, ensure_ascii=False)
    for gone in ("Utopiana", "Tigli", "20199", "PF-4471", "1987", "Borgoliveto", "giulia-finta-77"):
        assert gone not in sent, gone
    assert '"birthDate"' not in sent and '"albi"' not in sent and out["link"] == "https://lavoro.example/annuncio/1"


# --- nel runner ---------------------------------------------------------------------------------------------------

ROLE_YAML = """
name: prova
description: ruolo di test
requirements: {category: estrazione}
output_schema: {type: object, required: [risposta], properties: {risposta: {type: string}}}
"""


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db: Session):  # type: ignore[no-untyped-def]
    (tmp_path / "prova").mkdir()
    (tmp_path / "prova" / "role.yaml").write_text(ROLE_YAML)
    (tmp_path / "prova" / "system.md").write_text("Sei un assistente di test.")
    monkeypatch.setattr(runner, "ROLES_DIR", tmp_path)
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"I0 {uuid.uuid4().hex[:8]}", sheet=SHEET)  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    fakes: dict[str, FakeProvider] = {}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    return {"profile": profile, "fakes": fakes, "db": db}


def _connect(env, label: str, provider: str, is_local: bool) -> FakeProvider:  # type: ignore[no-untyped-def]
    env["db"].add(ProviderConnection(kind="api", provider=provider, label=label))
    env["db"].commit()
    env["fakes"][label] = FakeProvider(['{"risposta": "ok"}'], is_local=is_local)
    return env["fakes"][label]


def test_run_role_drops_excluded_keys_before_the_cloud(env) -> None:  # type: ignore[no-untyped-def]
    fake = _connect(env, "cloud", "anthropic", False)
    runner.run_role("prova", {"scheda": SHEET, "risultati": [{"basics": {"cittadinanza": "Utopiana"}}]},
                    profile_id=env["profile"].id, session=env["db"])
    sent = json.dumps(fake.calls, ensure_ascii=False)
    for gone in ("Utopiana", "Tigli", "20199", "PF-4471", "1987", "Borgoliveto", "giulia-finta-77"):
        assert gone not in sent, gone
    assert '"birthDate"' not in sent and '"albi"' not in sent


def test_run_role_keeps_everything_for_a_local_model(env) -> None:  # type: ignore[no-untyped-def]
    fake = _connect(env, "locale", "ollama", True)
    runner.run_role("prova", {"scheda": SHEET}, profile_id=env["profile"].id, session=env["db"])
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "Utopiana" in sent and "1987-04-03" in sent and "PF-4471" in sent
