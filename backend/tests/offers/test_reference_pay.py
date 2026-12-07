"""Stipendio di riferimento Eurostat (`earn_ses22_48`): risposte JSON-stat finte, cache fresca e scaduta, rete giù."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.core import extcache
from searchjob.core.config import settings
from searchjob.jobs import esco, net_monthly
from searchjob.jobs.models import Job
from searchjob.offers import reference_pay

API = settings.API_V1_STR
CODES = ("TOTAL", "OC1", "OC2", "OC6", "OC9")  # OC0 assente, come nella tabella vera


def _stat(values: Any = None, *, updated: str = "2026-02-09T23:00:00+0100",
          sex: tuple[str, ...] = ("T",)) -> dict[str, Any]:
    cats = {"freq": ("A",), "sex": sex, "isco08": CODES, "geo": ("IT",), "time": ("2022",)}
    return {"updated": updated, "id": list(cats), "size": [len(c) for c in cats.values()],
            "dimension": {k: {"category": {"index": {c: n for n, c in enumerate(v)}}} for k, v in cats.items()},
            "value": {"0": 2583, "1": 7661, "2": 3172, "4": 1850} if values is None else values}


def _serve(monkeypatch: pytest.MonkeyPatch, answer: Any) -> list[httpx.Request]:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if isinstance(answer, int):
            return httpx.Response(answer)
        if isinstance(answer, str):
            return httpx.Response(200, text=answer)
        return httpx.Response(200, json=answer)

    monkeypatch.setattr(reference_pay, "_transport", httpx.MockTransport(handle))
    return seen


def test_a_group_gets_the_official_gross_and_no_isco_code_leaves(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _serve(monkeypatch, _stat())
    out = reference_pay.reference("2411")
    assert out and (out.group, out.gross_month, out.year) == ("OC2", 3172, 2022)
    assert out.label == "professioni intellettuali e scientifiche"
    assert out.updated == "2026-02-09" and "earn_ses22_48" in out.source_url
    url = seen[0].url
    assert url.params["geo"] == "IT" and url.params["sizeclas"] == "GE10" and url.params["nace_r2"] == "B-S_X_O"
    assert "isco08" not in url.params and "2411" not in str(url)


@pytest.mark.parametrize("isco", [None, "", "abc", "OC2"])
def test_without_a_code_nothing_is_asked_or_shown(monkeypatch: pytest.MonkeyPatch, isco: str | None) -> None:
    seen = _serve(monkeypatch, _stat())
    assert reference_pay.reference(isco) is None and not seen


@pytest.mark.parametrize("values", [{"0": 2583}, {"2": None}, [None, None, None, None, None], {"2": -1}, {"2": "n.d."}])
def test_null_or_missing_values_show_nothing(monkeypatch: pytest.MonkeyPatch, values: Any) -> None:
    _serve(monkeypatch, _stat(values))
    assert reference_pay.reference("2411") is None


def test_a_group_absent_from_the_table_shows_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat())
    assert reference_pay.reference("0110") is None  # forze armate: OC0 non c'è


def test_values_as_a_list_with_nulls(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat([2583, None, 3172, None, 1850]))
    out = reference_pay.reference("9112")
    assert out and out.gross_month == 1850


@pytest.mark.parametrize("answer", [500, "<html>manutenzione</html>", {"error": [{"status": 400}]}, [],
                                    _stat(sex=("T", "M")), _stat(updated="")])
def test_a_wrong_answer_is_not_cached_and_shows_nothing(monkeypatch: pytest.MonkeyPatch, answer: Any) -> None:
    _serve(monkeypatch, answer)
    assert reference_pay.reference("2411") is None
    assert extcache.read("eurostat", reference_pay.TABLE, max_age=timedelta(days=1)) is None


def test_an_oversized_answer_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat() | {"padding": "x" * reference_pay.MAX_BYTES})
    assert reference_pay.reference("2411") is None


def test_a_fresh_cache_does_not_use_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _serve(monkeypatch, _stat())
    assert reference_pay.reference("2411") and reference_pay.reference("1120")
    assert len(seen) == 1


def _age(days: int) -> None:
    entry = extcache.read("eurostat", reference_pay.TABLE, max_age=timedelta(days=1))
    assert entry
    extcache.write("eurostat", reference_pay.TABLE, entry.value, now=datetime.now(UTC) - timedelta(days=days))


def test_an_expired_cache_is_refreshed(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat())
    reference_pay.reference("2411")
    _age(366)
    seen = _serve(monkeypatch, _stat({"2": 3300}, updated="2027-02-01T23:00:00+0100"))
    out = reference_pay.reference("2411")
    assert len(seen) == 1 and out and (out.gross_month, out.updated) == (3300, "2027-02-01")


def test_network_down_uses_the_expired_cache_and_waits_before_retrying(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat())
    reference_pay.reference("2411")
    _age(366)
    seen = _serve(monkeypatch, 503)
    for _ in range(2):
        out = reference_pay.reference("2411")
        assert out and out.gross_month == 3172
    assert len(seen) == 1


def test_network_down_without_cache_shows_nothing() -> None:
    assert reference_pay.reference("2411") is None


def test_a_damaged_cache_value_is_downloaded_again(monkeypatch: pytest.MonkeyPatch) -> None:
    extcache.write("eurostat", reference_pay.TABLE, {"strano": 1})
    _serve(monkeypatch, _stat())
    out = reference_pay.reference("2411")
    assert out and out.gross_month == 3172


def test_the_net_is_the_monthly_gross_times_twelve_over_twelve_months(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat())
    out = reference_pay.reference("2411", comune="Bologna")
    expected = net_monthly(3172 * 12, comune="Bologna", months=12)
    assert out and out.net_month == round(expected.value)


def _offer(client: Any, h: dict[str, str], db: Session, title: str | None) -> Application:
    pid = uuid.UUID(client.post(f"{API}/profiles/", json={"name": f"Rif {uuid.uuid4().hex[:12]}"},
                                headers=h).json()["id"])
    job = Job(profile_id=pid, source="adzuna", data={"title": title} if title else {})
    db.add(job)
    db.commit()
    app = Application(profile_id=pid, job_id=job.id, status="offerta")
    db.add(app)
    db.commit()
    return app


def test_the_market_answer_carries_the_reference_from_the_title(client: Any, superuser_token_headers: dict[str, str],
                                                                db: Session, monkeypatch: pytest.MonkeyPatch,
                                                                tmp_path: Any) -> None:
    (tmp_path / "occupations_it.csv").write_text(
        "conceptUri,preferredLabel,altLabels,iscoGroup\nurn:finto:1,analista finanziario,,2413\n", encoding="utf-8")
    monkeypatch.setattr(esco, "ESCO_DIR", tmp_path)
    esco.load_index.cache_clear()
    try:
        _serve(monkeypatch, _stat())
        h = superuser_token_headers
        app = _offer(client, h, db, "Analista finanziario (m/f) - Bologna")
        out = client.get(f"{API}/applications/{app.id}/offer/market", headers=h).json()
        assert out["reference"]["group"] == "OC2" and out["reference"]["gross_month"] == 3172
        assert out["enough"] is False  # la media ufficiale risponde anche senza annunci
        for title in (None, "Mestiere che non esiste"):
            other = _offer(client, h, db, title)
            r = client.get(f"{API}/applications/{other.id}/offer/market", headers=h)
            assert r.status_code == 200 and r.json()["reference"] is None
    finally:
        esco.load_index.cache_clear()
