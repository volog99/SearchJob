"""JSON incorporato nella pagina senza browser (spec js-formati §4): `__NEXT_DATA__`, `ng-state`, flight data di
Next.js (App Router) e `__NUXT_DATA__` di Nuxt 3. Solo dati finti."""

import json

import pytest

from searchjob.jobs import embedded_json

JOBS = [{"title": "Magazziniere", "url": "/lavoro/1"}, {"title": "Cuoco", "url": "/lavoro/2"}]


def _page(body: str) -> str:
    return f'<html><head><meta charset="utf-8"></head><body><div id="root"></div>{body}</body></html>'


def test_next_data() -> None:
    data = {"props": {"pageProps": {"offerte": JOBS}}}
    html = _page(f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>')
    assert embedded_json.postings(html) == JOBS


def test_ng_state_plain_and_old_escaping() -> None:
    plain = _page(f'<script id="ng-state" type="application/json">{json.dumps({"k": {"jobs": JOBS}})}</script>')
    assert embedded_json.postings(plain) == JOBS
    old = json.dumps({"k": {"jobs": [{"title": "Tecnico R&D <junior>", "jobId": 7}]}}).replace('"', "&q;").replace(
        "&q;Tecnico R&D", "&q;Tecnico R&a;D").replace("<", "&l;").replace(">", "&g;")
    html = _page(f'<script id="serverApp-state" type="application/json">{old}</script>')
    assert embedded_json.postings(html) == [{"title": "Tecnico R&D <junior>", "jobId": 7}]


def _flight(rows: str) -> str:
    """Pagina con `self.__next_f`: inizio (segmento 0) e righe del flusso RSC (segmento 1)."""
    push = json.dumps([1, rows])
    return _page('<script>(self.__next_f=self.__next_f||[]).push([0])</script>'
                 f"<script>self.__next_f.push({push})</script>")


def test_flight_data_rows() -> None:
    rows = ('1:I["123",["static/chunks/1.js"],"Lista"]\n'
            '2:T1a,testo lungo con: due punti\n'
            f'3:["$","div",null,{{"children":["$","$L1",null,{{"offerte":{json.dumps(JOBS)}}}]}}]\n')
    html = _flight(rows)
    assert embedded_json.postings(html) == JOBS
    values = embedded_json.flight_values(html)
    assert "testo lungo con: due punti" in values


def test_flight_data_binary_segment_and_broken_rows() -> None:
    import base64

    good = f'4:{json.dumps({"jobs": JOBS})}\n'
    html = _page('<script>(self.__next_f=self.__next_f||[]).push([0])</script>'
                 '<script>self.__next_f.push([1,"zz:{rotto\\n"])</script>'
                 f'<script>self.__next_f.push([3,"{base64.b64encode(good.encode()).decode()}"])</script>')
    assert embedded_json.postings(html) == JOBS  # una riga rotta non ferma le altre


def test_nuxt_data_unflatten() -> None:
    # devalue: array piatto a indici; Nuxt avvolge i dati in «ShallowReactive»/«Reactive»
    flat = [["ShallowReactive", 1], {"data": 2}, ["Reactive", 3], {"lista": 4},
            {"offerte": 5}, [6, 9], {"title": 7, "url": 8}, "Magazziniere", "/lavoro/1",
            {"title": 10, "url": 11}, "Cuoco", "/lavoro/2"]
    html = _page(f'<script type="application/json" id="__NUXT_DATA__" data-ssr="true">{json.dumps(flat)}</script>')
    assert embedded_json.postings(html) == JOBS


def test_unflatten_special_values_and_cycles() -> None:
    flat = [{"a": -1, "b": 1, "c": 2, "d": 3, "self": 0}, ["Date", "2026-12-01T00:00:00.000Z"], [-2, 4], ["Set", 4],
            "x"]
    out = embedded_json.unflatten(flat)
    assert out["a"] is None and out["b"] == "2026-12-01T00:00:00.000Z" and out["c"] == [None, "x"]
    assert out["d"] == ["x"] and out["self"] is out


@pytest.mark.parametrize("bad", [[], [{"a": 99}], [["Set", 99]], [{"__proto__": 0}], "testo", 5])
def test_unflatten_rejects_bad_input(bad: object) -> None:
    with pytest.raises(ValueError):
        embedded_json.unflatten(bad)


def test_nothing_or_broken_never_raises() -> None:
    assert embedded_json.postings("") == []
    assert embedded_json.postings(_page("<p>Nessun dato</p>")) == []
    broken = _page('<script id="__NEXT_DATA__" type="application/json">{rotto</script>'
                   '<script id="__NUXT_DATA__" type="application/json">[{"a": 99}]</script>')
    assert embedded_json.postings(broken) == []


def test_huge_script_is_skipped() -> None:
    big = json.dumps({"jobs": JOBS, "pad": "x" * (embedded_json.MAX_SCRIPT + 1)})
    assert embedded_json.postings(_page(f'<script id="__NEXT_DATA__" type="application/json">{big}</script>')) == []


def test_deep_and_cyclic_data_never_raise() -> None:
    deep = "[" * 100_000 + "]" * 100_000
    assert embedded_json.postings(_page(f'<script id="__NEXT_DATA__" type="application/json">{deep}</script>')) == []
    assert embedded_json.postings(_flight(f"1:{deep}\n")) == []
    deep_obj: list = []
    node = deep_obj
    for _ in range(100_000):
        node.append([])
        node = node[0]
    assert embedded_json.unique_postings([{"jobs": [{"title": "Cuoco", "jobId": 1, "extra": deep_obj}]}]) == [
        {"title": "Cuoco", "jobId": 1, "extra": deep_obj}]
    cyclic = [{"offerte": 1}, [2], {"title": 3, "io": 2, "jobId": 4}, "Cuoco", 9]  # l'annuncio rimanda a sé stesso
    html = _page(f'<script type="application/json" id="__NUXT_DATA__">{json.dumps(cyclic)}</script>')
    found = embedded_json.postings(html)
    assert len(found) == 1 and found[0]["title"] == "Cuoco" and found[0]["io"] is found[0]
