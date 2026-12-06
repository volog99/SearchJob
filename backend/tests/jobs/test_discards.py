"""F58: motivi di scarto delle fonti da remoto. Fixture registrate, nessuna rete."""

import json
from datetime import date
from pathlib import Path

import httpx
from sqlmodel import Session, select

from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, fetch_source
from searchjob.jobs.sources import discards as d
from searchjob.models import User
from searchjob.profiles.models import Profile

FIX = Path(__file__).parents[1] / "fixtures" / "sources"
DAY = date(2026, 12, 6)


def _client(url: str, name: str, edit=None) -> httpx.Client:  # type: ignore[no-untyped-def]
    payload = json.loads((FIX / name).read_text(encoding="utf-8"))
    if edit:
        edit(payload)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload) if str(request.url).startswith(url) else httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


def _source(db: Session, kind: str) -> Source:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Scarti")
    db.add(profile)
    db.commit()
    source = Source(profile_id=profile.id, kind=kind, config={})
    db.add(source)
    db.commit()
    return source


def test_screen_counts_each_reason_once() -> None:
    items = [{"t": "Cuoco", "l": "Milano", "d": "We cook"}, {"t": "Data analyst", "l": "USA", "d": "x"},
             {"t": "Data analyst", "l": "Milano", "d": "x"},
             {"t": "Data analyst", "l": "Milano", "d": "Wir suchen für unser Team die Kollegen und du bist mit dir"}]
    query = SearchQuery(roles=["data analyst"])
    with d.counting() as tally:
        kept = d.screen(items, query, title=lambda i: i["t"], location=lambda i: i["l"], description=lambda i: i["d"])
    assert [i["l"] for i in kept] == ["Milano"] and kept[0]["t"] == "Data analyst"
    assert (tally.read, tally.fit) == (4, 1)
    assert dict(tally.reasons) == {"role": 1, "zone": 1, "language": 1}


def test_screen_without_counting_just_filters() -> None:
    kept = d.screen([{"t": "A", "l": "Milano"}], SearchQuery(), title=lambda i: i["t"], location=lambda i: i["l"],
                    description=lambda _i: None)
    assert len(kept) == 1


def test_timezone_only_when_the_source_gives_one() -> None:
    assert d.too_far([-8, -7]) and d.too_far([9]) and not d.too_far([1]) and not d.too_far([-8, 1])
    assert not d.too_far(None) and not d.too_far([]) and not d.too_far(["x", True])


def test_himalayas_counts_far_timezone_and_nothing_else_does(db: Session) -> None:
    def edit(payload: dict) -> None:  # type: ignore[type-arg]
        payload["jobs"][0]["timezoneRestrictions"] = [-8, -7]

    source = _source(db, "himalayas")
    client = _client("https://himalayas.app/", "himalayas.json", edit)
    assert [j.title for j in fetch_source(db, source, SearchQuery(), client)] == ["Support agent"]
    today = d.summary(source.config)
    assert today and today["timezone"] == 1 and today["fit"] == 1 and today["read"] == 2


def test_fetch_source_saves_the_count_at_the_end(db: Session) -> None:
    source = _source(db, "remotive")
    client = _client("https://remotive.com/api/remote-jobs", "remotive.json")
    jobs = fetch_source(db, source, SearchQuery(), client)
    db.refresh(source)
    total = d.summary(source.config)
    assert total and total["fit"] == len(jobs) == 1
    assert total["read"] == total["fit"] + sum(total[r] for r in d.REASONS)


def test_nothing_read_changes_nothing() -> None:
    config = {"x": 1}
    assert d.save(config, d.Tally(), DAY) is config
    assert d.summary({}) is None and d.summary({"discards": {}}) is None


def test_save_adds_up_and_keeps_seven_days() -> None:
    config: dict = {"discards": {"2026-11-20": {"read": 9, "fit": 9}, "2026-11-29": {"read": 5, "fit": 1}}}  # type: ignore[type-arg]
    tally = d.Tally(read=4, fit=1)
    tally.reasons.update({"role": 3})
    tally.categories.update({"lavori al computer": 2, "cucina": 1})
    config = d.save(config, tally, DAY)
    config = d.save(config, tally, DAY)
    assert sorted(config["discards"]) == ["2026-12-06"]
    sums = d.summary(config, DAY)
    assert sums == {"read": 8, "fit": 2, "role": 6, "zone": 0, "language": 0, "timezone": 0,
                    "categories": ["lavori al computer", "cucina"]}
    assert d.summary(config, date(2026, 12, 20)) is None  # troppo vecchio: niente frase dei motivi
