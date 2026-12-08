"""`before_submit(filled) -> Block | None` (spec dell'invio §4.4, §6.1): il modulo riceve i campi compilati con la
provenienza e non clicca «Invia» se il cancello dice di no. Pagina finta in memoria: nessun browser."""

from typing import Any

import pytest

from searchjob.applications.forms import agent
from searchjob.applications.forms.fields import FillPlan, FormField
from searchjob.applications.forms.snapshot import Snapshot
from searchjob.applications.forms.widgets import WidgetResult
from searchjob.applications.gate import Filled
from searchjob.applications.stops import Block


class _El:
    def __init__(self, page: _Page, ref: str) -> None:
        self.page, self.ref = page, ref

    def click(self) -> None:
        self.page.clicks.append(self.ref)


def _widget(target: _El, kind: str, value: str, **_k: Any) -> WidgetResult:  # `forms/widgets.fill_widget` finto
    target.page.written[target.ref] = value
    return WidgetResult(ok=True, readback=value)


class _Body:
    def __init__(self, page: _Page) -> None:
        self.page = page

    def inner_text(self, timeout: float | None = None) -> str:
        return "Grazie, candidatura inviata" if self.page.clicks else "Candidati"

    def count(self) -> int:
        return 0


class _Page:
    url = "https://lavora.ditta-finta.example/candidati"

    def __init__(self) -> None:
        self.written: dict[str, str] = {}
        self.clicks: list[str] = []

    def evaluate(self, _script: str) -> dict[str, Any]:  # `captcha.detect`: nessuna sfida
        return {"type": None, "frames": []}

    def on(self, _event: str, _handler: Any) -> None: ...  # `outcome.RequestWatch`

    def remove_listener(self, _event: str, _handler: Any) -> None: ...

    def get_by_ref(self, ref: str) -> _El:
        return _El(self, ref)

    def locator(self, selector: str) -> _Body:
        return _Body(self)

    def screenshot(self, full_page: bool = False) -> bytes:
        return b"\x89PNG"

    def wait_for_timeout(self, ms: int) -> None: ...

    def wait_for_load_state(self) -> None: ...


FIELDS = [FormField(ref="e1", role="textbox", label="Telefono", required=True),
          FormField(ref="e2", role="textbox", label="Perché vuoi lavorare con noi?", kind="textarea"),
          FormField(ref="e3", role="textbox", label="Risposta inventata"),
          FormField(ref="e4", role="button", label="Curriculum", kind="file")]


@pytest.fixture(autouse=True)
def _snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(agent, "read_fields", lambda page: Snapshot(fields=FIELDS, buttons={"Invia candidatura": "b1"}))
    monkeypatch.setattr(agent, "widget_kind", lambda target, kind: "file" if kind == "file" else "text")
    monkeypatch.setattr(agent, "fill_widget", _widget)


def _plan(fields: list[FormField]) -> FillPlan:
    plan = FillPlan(values={"e1": "333 123 4567", "e2": "Mi piace il lavoro di squadra.", "e3": "Boh"},
                    files={"e4": "cv"})
    plan.origins = {"e1": ("telefono", "profilo", "profilo.telefono"), "e2": ("aperta", "banca", "risposta-1")}
    return plan  # «e3» senza provenienza: deve arrivare come somiglianza, senza prova


def test_before_submit_receives_every_filled_field_with_its_source(tmp_path: Any) -> None:
    seen: list[list[Filled]] = []

    def before_submit(filled: list[Filled]) -> Block | None:
        seen.append(list(filled))
        return None

    page = _Page()
    result = agent.fill_form(page, _plan, files={"cv": str(tmp_path / "CV.pdf")}, submit=True,
                             before_submit=before_submit)
    assert result.status == "inviata" and page.clicks == ["b1"]
    assert seen == [[Filled("telefono", "333 123 4567", "profilo", "profilo.telefono", label="Telefono"),
                     Filled("aperta", "Mi piace il lavoro di squadra.", "banca", "risposta-1",
                            label="Perché vuoi lavorare con noi?"),
                     Filled("sconosciuta", "Boh", "somiglianza", "", label="Risposta inventata"),
                     Filled("cv", "cv", "profilo", "cv", file=True, label="Curriculum")]]


def test_submit_without_before_submit_is_refused_before_touching_the_page(tmp_path: Any) -> None:
    """Un invio senza il cancello prima del clic non si può nemmeno chiedere (revisione #253)."""
    page = _Page()
    with pytest.raises(ValueError):
        agent.fill_form(page, _plan, files={"cv": str(tmp_path / "CV.pdf")}, submit=True)
    assert page.clicks == [] and page.written == {}


def test_a_block_means_no_click_and_the_code_is_kept(tmp_path: Any) -> None:
    page = _Page()
    result = agent.fill_form(page, _plan, files={"cv": str(tmp_path / "CV.pdf")}, submit=True,
                             before_submit=lambda filled: Block("selezionatore", "Il Selezionatore ferma l'invio"))
    assert page.clicks == []  # nessun clic su «Invia»
    assert (result.status, result.code, result.reason) == ("serve_intervento", "selezionatore",
                                                           "Il Selezionatore ferma l'invio")


def test_the_gate_is_asked_before_every_next_and_a_no_means_no_click(tmp_path: Any,
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """Senza ricetta ogni «Avanti» può registrare la candidatura (§4.3): prima il cancello sui campi scritti."""
    monkeypatch.setattr(agent, "read_fields", lambda page: Snapshot(fields=FIELDS, buttons={"Avanti": "n1"}))
    seen: list[list[Filled]] = []

    def before_advance(filled: list[Filled]) -> Block | None:
        seen.append(list(filled))
        return Block("selezionatore", "Il Selezionatore ferma l'invio")

    page = _Page()
    result = agent.fill_form(page, _plan, files={"cv": str(tmp_path / "CV.pdf")}, submit=True,
                             before_submit=lambda filled: None, before_advance=before_advance)
    assert page.clicks == [] and (result.code, result.reason) == ("selezionatore", "Il Selezionatore ferma l'invio")
    assert [f.label for f in seen[0]] == ["Telefono", "Perché vuoi lavorare con noi?", "Risposta inventata",
                                          "Curriculum"]


def test_a_yes_before_next_clicks_next(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(agent, "read_fields", lambda page: Snapshot(fields=FIELDS, buttons={"Avanti": "n1"}))
    page = _Page()
    agent.fill_form(page, _plan, files={"cv": str(tmp_path / "CV.pdf")}, submit=True, max_actions=1,
                    before_submit=lambda filled: None, before_advance=lambda filled: None)
    assert page.clicks == ["n1"]


def test_a_preview_never_clicks_next(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Senza ricetta un «Avanti» può già registrare la candidatura e la conferma ricompila da capo: l'anteprima si
    ferma prima, o la conferma lo cliccherebbe una seconda volta (§1, mai due invii)."""
    monkeypatch.setattr(agent, "read_fields", lambda page: Snapshot(fields=FIELDS, buttons={"Avanti": "n1"}))
    page, asked = _Page(), []
    result = agent.fill_form(page, _plan, files={"cv": str(tmp_path / "CV.pdf")}, submit=False,
                             before_advance=lambda filled: asked.append(True))  # type: ignore[func-returns-value]
    assert result.status == "pronta" and page.clicks == [] and asked == []
    assert "Avanti" in (result.reason or "")


CITY = [FormField(ref="c1", role="combobox", label="Città", kind="select", required=True)]


def _city(monkeypatch: pytest.MonkeyPatch, wanted: str, shown: str) -> tuple[_Page, agent.FormResult, list[Filled]]:
    """Menu a tendina che sulla pagina mostra `shown` per il valore del piano `wanted`."""
    monkeypatch.setattr(agent, "read_fields", lambda page: Snapshot(fields=CITY, buttons={"Invia candidatura": "b1"}))
    monkeypatch.setattr(agent, "widget_kind", lambda target, kind: "combobox")
    monkeypatch.setattr(agent, "fill_widget", lambda target, kind, value, **_k: WidgetResult(ok=True, readback=shown))
    seen: list[Filled] = []

    def before_submit(filled: list[Filled]) -> Block | None:
        seen.extend(filled)
        return None

    def plan(fields: list[FormField]) -> FillPlan:
        p = FillPlan(values={"c1": wanted})
        p.origins = {"c1": ("citta", "profilo", "profilo.citta")}
        return p

    page = _Page()
    return page, agent.fill_form(page, plan, files={}, submit=True, before_submit=before_submit), seen


def test_an_option_other_than_the_plan_stops_before_the_click(monkeypatch: pytest.MonkeyPatch) -> None:
    """Il cancello controlla il valore sulla pagina: «Milano Marittima» scelta per «Milano» non è la città del
    profilo, il modulo si ferma su quel campo e «Invia» non si clicca."""
    page, result, seen = _city(monkeypatch, "Milano", "Milano Marittima")
    assert page.clicks == [] and seen == [] and result.status == "serve_intervento"
    assert "Città" in (result.reason or "") and "Milano" not in result.filled.values()


def test_the_option_read_back_is_what_the_gate_sees(monkeypatch: pytest.MonkeyPatch) -> None:
    """Falso positivo: «Torino» per «Torino, Piemonte» è la stessa città; si registra ciò che la pagina mostra."""
    page, result, seen = _city(monkeypatch, "Torino, Piemonte", "Torino")
    assert page.clicks == ["b1"] and result.filled == {"Città": "Torino"}
    assert [f.text for f in seen] == ["Torino"]


def test_without_submit_before_submit_is_never_called(tmp_path: Any) -> None:
    called: list[bool] = []
    result = agent.fill_form(_Page(), _plan, files={"cv": str(tmp_path / "CV.pdf")}, submit=False,
                             before_submit=lambda filled: called.append(True))  # type: ignore[func-returns-value]
    assert result.status == "pronta" and called == []


def test_plan_fill_says_where_each_value_comes_from(db: Any) -> None:
    """Profilo, banca con la domanda esatta, banca per sola somiglianza (mai buona da sola), consenso obbligatorio."""
    import uuid

    from sqlmodel import select

    from searchjob.applications.forms.fields import plan_fill
    from searchjob.models import User
    from searchjob.profiles.answers import upsert_answer
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Origini {uuid.uuid4().hex[:12]}", sheet={"basics": {"phone": "333 123 4567"}})
    db.add(p)
    db.commit()
    exact = upsert_answer(db, p.id, "Disponibilità a lavorare su turni", "Sì, anche di notte")
    similar = upsert_answer(db, p.id, "Perché vuoi lavorare con noi?", "Mi piace il lavoro di squadra.")
    fields = [FormField(ref="t", role="textbox", label="Telefono"),
              FormField(ref="d", role="textbox", label="Disponibilità a lavorare su turni"),
              FormField(ref="a", role="textbox", label="Perché vuoi lavorare proprio con noi?", kind="textarea"),
              FormField(ref="c", role="checkbox", label="Accetto l'informativa privacy", required=True, kind="checkbox")]
    plan = plan_fill(db, p, fields)
    assert plan.origins == {"t": ("telefono", "profilo", "profilo.telefono"),
                            "d": ("disponibilita", "banca", f"answer:{exact.id}"),  # il `ref` di `resolve`
                            "a": ("aperta", "somiglianza", f"answer:{similar.id}"),  # da dove viene; mai buona da sola
                            "c": ("privacy_consenso", "profilo", "consenso")}


def test_empty_profile_has_no_origins(db: Any) -> None:
    import uuid

    from sqlmodel import select

    from searchjob.applications.forms.fields import plan_fill
    from searchjob.models import User
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    plan = plan_fill(db, p, [FormField(ref="t", role="textbox", label="Telefono", required=True)])
    assert plan.origins == {} and plan.human == ["Telefono"]
