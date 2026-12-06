"""Caratterizzazione di build_context: fissa il contesto prodotto prima della riscrittura (dati finti)."""
from typing import Any

from searchjob.cv.render import build_context
from searchjob.cv.settings import CvSettings
from searchjob.profiles.contacts import Contacts
from searchjob.profiles.sheet import Sheet

FULL = Sheet.model_validate({
    "basics": {"name": "Marco Bianchi", "summary": "Carrellista esperto"},
    "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"},
             {"name": "Orobica", "position": "Magazziniere", "startDate": "2019-05", "endDate": "2021-08"},
             {"name": "Senza data", "position": "Aiuto", "endDate": "2018"}],
    "education": [{"institution": "ITIS", "startDate": "2010", "endDate": "2015"},
                  {"institution": "Corso", "endDate": "2016-06"}],
    "skills": [{"name": "WMS"}, {"name": ""}],
    "patenti": [{"categorie": ["B", "C"], "cqc": True, "scadenza": "2030-01"}, {"categorie": []}],
    "attestati": [{"nome": "Carrelli", "ente": "BG", "data": "2021-11"}, {"nome": ""}],
    "certificates": [{"name": "ECDL", "issuer": "AICA", "date": "2020"}, {"name": ""}],
    "languages": [{"language": "Inglese", "fluency": "A2"}, {"language": "Francese"}, {"language": ""}]})


def _view(ctx: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in ctx.items() if k not in ("basics", "contacts", "t")}


def test_full_context_it() -> None:
    ctx = build_context(FULL, Contacts(), settings=CvSettings())  # type: ignore[arg-type]
    v = _view(ctx)
    assert v["lang"] == "it" and v["photo"] is None and v["privacy"] is None and v["compact"] is False
    assert v["order"][:6] == ["summary", "skills", "work", "education", "certs", "languages"]
    assert v["summary"] == "Carrellista esperto" and v["competencies"] == ["WMS"]
    assert [w["period"] for w in v["work"]] == ["03/2022 - oggi", "05/2019 - 08/2021", "2018"]
    assert [e["period"] for e in v["education"]] == ["2010 - 2015", "06/2016"]
    assert v["certs"] == [{"title": "Patente B, C + CQC", "org": "", "year": "scad. 01/2030"},
                          {"title": "Carrelli", "org": "BG", "year": "11/2021"},
                          {"title": "ECDL", "org": "AICA", "year": "2020"}]
    assert v["languages"] == ["Inglese (A2)", "Francese"] and v["extras"] == [] and v["extra_map"] == {}
    assert ctx["t"]["now"] == "oggi" and ctx["basics"].name == "Marco Bianchi"


def test_hidden_highlight_extra_privacy_en() -> None:
    s = CvSettings(hidden=["summary", "work", "projects"], highlight=["Guida"], pages=1,
                   extra={"projects": [{"title": "P"}], "interests": [{"title": "Corsa"}]})  # type: ignore[arg-type]
    ctx = build_context(FULL, Contacts(), lang="en", privacy=True, settings=s, photo="data:x")  # type: ignore[arg-type]
    assert ctx["summary"] is None and ctx["work"] == [] and ctx["competencies"] == ["Guida"]
    assert ctx["education"] and ctx["compact"] is True and ctx["photo"] == "data:x"
    assert ctx["privacy"] and ctx["t"]["now"] == "present"
    assert "projects" not in ctx["order"] and [e["key"] for e in ctx["extras"]] == ["interests"]
    assert list(ctx["extra_map"]) == ["interests"] and ctx["extras"][0]["title"] == "Interests"


def test_hidden_skills_wins_over_highlight() -> None:
    ctx = build_context(FULL, Contacts(), settings=CvSettings(highlight=["Guida"], hidden=["skills"]))  # type: ignore[arg-type]
    assert ctx["competencies"] == []


def test_empty_sheet() -> None:
    ctx = build_context(Sheet(), Contacts())  # type: ignore[arg-type]
    assert ctx["certs"] == ctx["work"] == ctx["education"] == ctx["languages"] == [] and ctx["privacy"] is None

