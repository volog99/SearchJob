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
from searchjob.profiles import Sheet
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

# La scheda come la salva l'app (`Sheet`): cittadinanza, albi e profili social non sono campi, stanno nel testo
SHEET = Sheet.model_validate({"basics": {
    "name": "Giulia Ferrandi", "phone": "+39 347 555 0199", "url": "https://www.linkedin.com/in/giulia-finta-77/",
    "birthDate": "1987-04-03",
    "summary": "Cittadinanza: Utopiana. GitHub: https://github.com/giuliafinta77. Iscritta all'Albo dei Periti Finti "
               "n. PF-4471.",
    "location": {"address": "Via dei Tigli 14", "postalCode": "20199", "city": "Borgoliveto", "region": "Valdinera"}},
}).model_dump(mode="json", exclude_none=True)
BIRTH_FORMS = ("1987-04-03", "03/04/1987", "03-04-1987", "03.04.1987")
BIRTH_MORE = ("3/4/1987", "3 aprile 1987", "03 aprile 1987", "03/04/87", "03.04.87", "03-04-87", "3/4/87")


def _known(db: Session, sheet: dict | None) -> dict[str, str]:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Prova I0", sheet=sheet)  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    known = runner.known_values(db, profile.id)
    db.delete(profile)  # il database è condiviso: una scheda non valida romperebbe chi legge tutti i profili
    db.commit()
    return known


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


@pytest.mark.parametrize("text", ["Iscritta all'Albo dei Periti Finti n. PF-4471", "Ordine degli Ingegneri di Roma "
                                  "n° PF-4471", "numero di iscrizione all'albo: PF-4471", "iscrizione albo nr. PF-4471"])
def test_labelled_register_number_is_masked(text: str) -> None:
    out = pseudonymize(f"{text}.", PiiMap(), {})
    assert "4471" not in out and "<ALBO_1>" in out


def test_order_number_and_course_enrolment_are_not_a_register() -> None:
    """Falso positivo: un ordine d'acquisto, l'«ordine del giorno» e l'iscrizione a un corso senza numero."""
    text = "Ordine di acquisto n. 4500123 del fornitore; ordine del giorno n. 12; iscritta al corso di inglese."
    assert pseudonymize(text, PiiMap(), {}) == text


@pytest.mark.parametrize("url", ["https://www.linkedin.com/in/giulia-finta-77/", "linkedin.com/in/giulia-finta-77",
                                 "it.linkedin.com/pub/giulia-finta/1/2/3", "https://github.com/giuliafinta77",
                                 "gitlab.com/giuliafinta77", "https://www.instagram.com/giulia.finta"])
def test_profile_urls_are_masked_by_shape(url: str) -> None:
    out = pseudonymize(f"Profilo: {url} (aggiornato)", PiiMap(), {})
    assert "finta" not in out and "<URL_1>" in out and out.endswith(" (aggiornato)")


def test_company_and_job_pages_are_not_profile_urls() -> None:
    """Falso positivo: la pagina dell'azienda e l'annuncio su LinkedIn sono pubblici."""
    text = "Vedi linkedin.com/company/acme-finta e https://www.linkedin.com/jobs/view/3912345678/ per i dettagli"
    assert "acme-finta" in pseudonymize(text, PiiMap(), {}) and "linkedin.com/jobs/view" in pseudonymize(text, PiiMap(), {})


@pytest.mark.parametrize("text", ["Cittadinanza: Utopiana", "nazionalità: utopiana", "Nazionalita : Utopiana del Nord"])
def test_labelled_citizenship_is_masked(text: str) -> None:
    out = pseudonymize(f"{text}. Patente B.", PiiMap(), {})
    assert "topiana" not in out and "Patente B." in out


def test_citizenship_word_without_a_label_is_not_masked() -> None:
    """Falso positivo: «cittadinanza» e «nazionalità» senza i due punti."""
    text = "Corso di cittadinanza attiva; squadra di nazionalità mista."
    assert pseudonymize(text, PiiMap(), {}) == text


@pytest.mark.parametrize(("text", "kept"), [
    ("Cittadinanza: italiana e residenza a Borgo", "e residenza a Borgo"),
    ("Nazionalità: utopiana con permesso di lavoro", "con permesso di lavoro"),
    ("Cittadinanza: Utopiana disponibile da subito", "disponibile da subito")])
def test_citizenship_value_does_not_eat_the_words_after(text: str, kept: str) -> None:
    """I0 rifiniture: il valore dopo «Cittadinanza:» è la nazionalità, non le parole che seguono nella frase."""
    out = pseudonymize(text, PiiMap(), {})
    assert out.endswith(kept) and "<CITTADINANZA_" in out and "taliana" not in out and "topiana" not in out


@pytest.mark.parametrize("text", ["Cittadinanza: italiana e utopiana", "Cittadinanza: italiana/utopiana",
                                  "Nazionalità: italiana, utopiana", "Cittadinanza: Regno Unito",
                                  "Cittadinanza: extra UE", "Nazionalità: Costa d'Avorio",
                                  "Cittadinanza: italiana/serba", "Cittadinanza: italiana e moldava",
                                  "Cittadinanza: italiana e araba", "Nazionalità: italiana ed etiope",
                                  "Cittadinanza: italiana e somala", "Cittadinanza: italiana, saudita",
                                  "Cittadinanza: italiana e vietnamita", "Cittadinanza: italiana e kazaka",
                                  "Cittadinanza: italiana e salvadoregna", "Cittadinanza: stati uniti",
                                  "Nazionalità: corea del sud", "Cittadinanza: regno unito"])
def test_double_or_multiword_citizenship_stays_masked(text: str) -> None:
    """Nel dubbio si maschera: doppia cittadinanza e nomi di paese in più parole restano interi nel segnaposto."""
    out = pseudonymize(f"{text}. Patente B.", PiiMap(), {})
    assert out.endswith(": <CITTADINANZA_1>. Patente B."), out


# --- valori noti --------------------------------------------------------------------------------------------------

def test_known_values_cover_birth_date_urls_places_codes(db: Session) -> None:
    known = _known(db, SHEET)
    text = (f"Nata {BIRTH_FORMS[1]} (anche {', '.join(BIRTH_FORMS[::2])}, {BIRTH_FORMS[3]}, {', '.join(BIRTH_MORE)}). "
            "Profilo linkedin.com/in/giulia-finta-77. Abito a Borgoliveto (Valdinera), CAP 20199, Via dei Tigli 14, "
            "tel. 347 5550199.")
    out = pseudonymize(text, PiiMap(), known)
    for gone in (*BIRTH_FORMS, *BIRTH_MORE, "giulia-finta-77", "Borgoliveto", "Valdinera", "20199", "Tigli",
                 "5550199"):
        assert gone not in out, gone


def test_known_values_empty_profile_does_not_break(db: Session) -> None:
    names = set(_known(db, None))  # restano solo i nomi (profilo e utente)
    assert all(k.startswith(("nome", "cognome")) for k in names)
    known = _known(db, {"basics": {"birthDate": "non so", "url": "", "location": None}})
    assert {k: v for k, v in known.items() if not k.startswith(("nome", "cognome"))} == {"nascita": "non so"}


@pytest.mark.parametrize(("place", "text", "kept"), [
    ("Grado", "Lavoro di grado elevato.", "grado"), ("Arco", "Nell'arco di un anno.", "arco"),
    ("Fondi", "Gestione dei fondi europei.", "fondi"), ("Massa", "Riduzione della massa salariale.", "massa"),
    ("Marche", "Le marche di moda più note.", "marche")])
def test_place_masked_only_capitalised(db: Session, place: str, text: str, kept: str) -> None:
    """Falso positivo: un comune o una regione che è anche una parola comune resta nella frase in minuscolo; con
    l'iniziale maiuscola o tutto in maiuscolo è il luogo."""
    known = _known(db, {"basics": {"location": {"city": place, "region": place}}})
    out = pseudonymize(f"{text} Vivo a {place}. RESIDENZA: {place.upper()}", PiiMap(), known)
    assert kept in out and place not in out and place.upper() not in out


@pytest.mark.parametrize("text", ["vivo a borgoliveto da anni", "sede di borgoliveto (valdinera)",
                                  "trasferimento verso borgoliveto"])
def test_place_written_lowercase_is_masked(text: str) -> None:
    """I0 rifiniture: un comune o una provincia scritti in minuscolo sono comunque il luogo, se non sono anche una
    parola comune."""
    out = pseudonymize(text, PiiMap(), {"citta": "Borgoliveto", "provincia": "Valdinera"})
    assert "borgoliveto" not in out and "valdinera" not in out and "<LUOGO_" in out


@pytest.mark.parametrize("place", ["Grado", "Fondi", "Prato", "Fermo"])
def test_lowercase_common_word_place_masked_after_a_place_marker(place: str) -> None:
    """Un luogo che è anche una parola, in minuscolo dopo «a», «ad», «presso», «provincia di», «comune di», è il
    luogo; nella frase comune resta (falso positivo in `test_place_masked_only_capitalised`)."""
    low = place.lower()
    out = pseudonymize(f"Lavoro in ufficio a {low}, presso {low} e in provincia di {low}.", PiiMap(), {"citta": place})
    assert low not in out and out.count("<LUOGO_1>") == 3, out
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
    profile = Profile(owner_id=owner.id, name=f"I0 mcp {uuid.uuid4().hex[:12]}", sheet=SHEET)  # type: ignore[union-attr]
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
    profile = Profile(owner_id=owner.id, name=f"I0 {uuid.uuid4().hex[:12]}", sheet=SHEET)  # type: ignore[union-attr]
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
