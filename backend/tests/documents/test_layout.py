"""Lettura animata (F36): posizioni delle parole, campi trovati, pagina come immagine. Solo sul PC, mai all'AI."""

import io

import pytest
from PIL import Image

from searchjob.documents import layout
from tests.utils.docs import make_pdf, make_pdf_at


def test_pdf_con_testo_da_parole_con_posizioni_tra_0_e_1() -> None:
    data = make_pdf_at([(50, 780, "Attestato di frequenza"), (50, 700, "durata di 4 ore")])
    page = layout.read_page(data, "att.pdf", 0)
    assert page.pages == 1 and page.method == "testo"
    assert [w.t for w in page.words][:3] == ["Attestato", "di", "frequenza"]
    assert all(0 <= w.x <= 1 and 0 <= w.y <= 1 and 0 < w.w <= 1 and 0 < w.h <= 1 for w in page.words)
    top, low = page.words[0], page.words[-1]
    assert top.y < low.y  # la prima riga sta più in alto


def test_pagina_fuori_dal_documento_e_formato_non_letto() -> None:
    data = make_pdf(["Ciao"])
    with pytest.raises(layout.NoSuchPage):
        layout.read_page(data, "a.pdf", 3)
    with pytest.raises(layout.NoLayout):
        layout.read_page(b"testo", "a.txt", 0)


def test_foto_con_ocr_e_senza(monkeypatch: pytest.MonkeyPatch) -> None:
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), "white").save(buf, format="PNG")
    monkeypatch.setattr(layout, "_ocr_words", lambda image: [("Marco", 20, 10, 40, 10), ("Bianchi", 70, 10, 50, 10)])
    page = layout.read_page(buf.getvalue(), "foto.png", 0)
    assert page.method == "ocr" and (page.words[0].x, page.words[0].w) == (0.1, 0.2)
    monkeypatch.setattr(layout, "_ocr_words", lambda image: (_ for _ in ()).throw(layout.NoLayout("senza OCR")))
    page = layout.read_page(buf.getvalue(), "foto.png", 0)  # senza OCR la pagina si vede, senza parole
    assert page.words == [] and page.method == "nessuna"


def test_campi_trovati_per_parole_consecutive_senza_inventare() -> None:
    words = [layout.Word(t=t, x=i / 10, y=0.1, w=0.08, h=0.02) for i, t in enumerate(
        ["della", "durata", "di", "4", "ore,", "concluso", "il", "15/03/2022"])]
    found = layout.find_fields(words, [("Durata", "4 ore"), ("Data", "15/03/2022"), ("Numero", "FSB-9999"),
                                       ("Vuoto", "")])
    assert [(f.label, f.words) for f in found] == [("Durata", [3, 4]), ("Data", [7])]


def test_il_falso_positivo_non_si_illumina() -> None:
    words = [layout.Word(t="4ore", x=0, y=0, w=1, h=1), layout.Word(t="14", x=0, y=0, w=1, h=1)]
    assert layout.find_fields(words, [("Durata", "4")]) == []  # «4» non sta dentro «14» né «4ore»


def test_immagine_della_pagina_jpeg() -> None:
    jpg = layout.page_image(make_pdf(["Ciao"]), "a.pdf", 0)
    assert jpg[:2] == b"\xff\xd8"


def test_data_della_scheda_in_iso_si_trova_scritta_all_italiana() -> None:
    words = [layout.Word(t=t, x=0, y=0, w=0.1, h=0.1) for t in ["concluso", "il", "15/03/2022."]]
    found = layout.find_fields(words, [("Data", "2022-03-15")])
    assert [f.words for f in found] == [[2]]
    words = [layout.Word(t=t, x=0, y=0, w=0.1, h=0.1) for t in ["dal", "03/2021"]]
    assert [f.words for f in layout.find_fields(words, [("Dal", "2021-03")])] == [[1]]


def test_pdf_rovinato_o_protetto_e_pagina_fuori_indice_non_sono_errori_del_server() -> None:
    """R7b (revisione): un PDF che non si apre dà un errore chiaro, non un 500; l'immagine fuori indice è 404."""
    for broken in (b"%PDF-1.4\nnon e' un pdf", b""):
        with pytest.raises(layout.Unreadable):
            layout.read_page(broken, "x.pdf", 0)
        with pytest.raises(layout.Unreadable):
            layout.page_image(broken, "x.pdf", 0)
    with pytest.raises(layout.NoSuchPage):
        layout.page_image(make_pdf(["Ciao"]), "a.pdf", 7)
    with pytest.raises(layout.NoSuchPage):
        layout.page_image(make_pdf(["Ciao"]), "a.pdf", -1)
