"""Politica «dove può andare questo dato» (spec provider AI liberi §4.2): ogni cella della tabella."""

import uuid

import pytest

from searchjob.privacy.destination import (
    Consent,
    Data,
    Route,
    Verdict,
    route,
    strip_mrz,
)

ID, IMG = "identita", "immagine"
CONSENTS = [frozenset(), frozenset({ID}), frozenset({IMG}), frozenset({ID, IMG})]


@pytest.mark.parametrize("data", [d for d in Data if d is not Data.OBLIGATIONS])
@pytest.mark.parametrize("consents", CONSENTS)
@pytest.mark.parametrize("remembered", [False, True])
def test_local_model_receives_everything_but_obligations(data: Data, consents: frozenset[str],
                                                          remembered: bool) -> None:
    assert route(data, local=True, consents=consents, remembered_image=remembered) == Route(Verdict.SEND, False)


@pytest.mark.parametrize("local", [True, False])
@pytest.mark.parametrize("consents", CONSENTS)
@pytest.mark.parametrize("remembered", [False, True])
def test_obligations_never_leave(local: bool, consents: frozenset[str], remembered: bool) -> None:
    assert route(Data.OBLIGATIONS, local=local, consents=consents,
                 remembered_image=remembered).verdict is Verdict.NEVER


# Cloud: (dato, conferme, ricordo dell'immagine) → (verdetto, cosa chiedere)
CLOUD = [
    (Data.PUBLIC_TEXT, set(), False, Verdict.SEND, None),
    (Data.PUBLIC_TEXT, {ID, IMG}, True, Verdict.SEND, None),
    (Data.PERSONAL_TEXT, set(), False, Verdict.SEND, None),
    (Data.PERSONAL_TEXT, {ID}, False, Verdict.SEND, None),
    (Data.IDENTITY_TEXT, set(), False, Verdict.ASK, ID),
    (Data.IDENTITY_TEXT, {IMG}, True, Verdict.ASK, ID),
    (Data.IDENTITY_TEXT, {ID}, False, Verdict.SEND, None),
    (Data.PUBLIC_IMAGE, set(), False, Verdict.SEND, None),
    (Data.PERSONAL_IMAGE, set(), False, Verdict.SEND_TEXT_ONLY, None),
    (Data.PERSONAL_IMAGE, {ID}, False, Verdict.SEND_TEXT_ONLY, None),
    (Data.PERSONAL_IMAGE, {IMG}, False, Verdict.SEND, None),
    (Data.PERSONAL_IMAGE, set(), True, Verdict.SEND, None),
    (Data.IDENTITY_IMAGE, set(), False, Verdict.ASK, ID),
    (Data.IDENTITY_IMAGE, {IMG}, False, Verdict.ASK, ID),  # «immagine» senza «identita» non basta
    (Data.IDENTITY_IMAGE, set(), True, Verdict.ASK, ID),  # il ricordo non vale mai per l'identità
    (Data.IDENTITY_IMAGE, {IMG}, True, Verdict.ASK, ID),
    (Data.IDENTITY_IMAGE, {ID}, False, Verdict.SEND_TEXT_ONLY, None),
    (Data.IDENTITY_IMAGE, {ID}, True, Verdict.SEND_TEXT_ONLY, None),
    (Data.IDENTITY_IMAGE, {ID, IMG}, False, Verdict.SEND, None),
]


@pytest.mark.parametrize(("data", "consents", "remembered", "verdict", "ask"), CLOUD)
def test_cloud_cells(data: Data, consents: set[str], remembered: bool, verdict: Verdict, ask: str | None) -> None:
    out = route(data, local=False, consents=frozenset(consents), remembered_image=remembered)
    assert (out.verdict, out.ask) == (verdict, ask)
    assert out.pseudonymize is True  # verso il cloud sempre, anche quando chiede o non manda nulla


def test_every_cloud_cell_is_covered() -> None:
    assert {c[0] for c in CLOUD} | {Data.OBLIGATIONS} == set(Data)


def test_defaults_are_the_prudent_ones() -> None:
    assert route(Data.IDENTITY_TEXT, local=False).verdict is Verdict.ASK
    assert route(Data.PERSONAL_IMAGE, local=False).verdict is Verdict.SEND_TEXT_ONLY


def test_consent_is_frozen_and_carries_the_document() -> None:
    doc = uuid.uuid4()
    consent = Consent("identita", doc)
    assert consent.document_id == doc
    with pytest.raises(AttributeError):
        consent.kind = "immagine"  # type: ignore[misc]


def test_strip_mrz_removes_only_the_machine_readable_lines() -> None:
    text = ("CARTA DI IDENTITA\nCOGNOME ROSSI\nC<ITACA00000AA0<<<<<<<<<<<<<<<\n"
            "8001014M3001019ITA<<<<<<<<<<<0\nROSSI<<MARIO<<<<<<<<<<<<<<<<<<\nFIRMA")
    out = strip_mrz(text)
    assert "<<" not in out and "CARTA DI IDENTITA" in out and "FIRMA" in out
    assert strip_mrz("") == "" and strip_mrz("Testo normale\nsenza zone") == "Testo normale\nsenza zone"


def test_strip_mrz_catches_lines_with_ocr_spaces() -> None:
    assert strip_mrz("ROSSI << MARIO <<<<<<<<<<<<<<<<<<<<") == ""


@pytest.mark.parametrize("noisy", [
    "ROSSI««MARIO««««««««««««««««««",  # «<» letto come «««»
    "ROSSI<<MARIO<<<K<<<K<<<<<<<<<<<",  # «<» letto come «K»
    "C<ITACA00000AA0<<<<<<<<<<<<<<<8001014M3001019ITA<<<<<<<<<<<0",  # due righe unite: oltre 44 caratteri
    "ROSSI<<MARIO<<<<<<<<<<<<<<<<<<.",  # carattere estraneo in fondo
    "rossi<<mario<<<<<<<<<<<<<<<<<<<",  # minuscole dell'OCR
])
def test_strip_mrz_catches_noisy_ocr(noisy: str) -> None:
    assert strip_mrz(f"CARTA DI IDENTITA\n{noisy}\nFIRMA") == "CARTA DI IDENTITA\nFIRMA"


@pytest.mark.parametrize("normal", [
    "Il progetto «Lavoro e territorio» è durato KKKKK anni",
    "Codice pratica ABCDE12345FGHIJ67890KLMNO",
    "Nota: <<vedi allegato>> per i dettagli dell'attestato",
    "Freccia << nel testo breve",
    "Vedi <<<<< sotto",  # riempitivo in una riga corta

])
def test_strip_mrz_keeps_normal_text(normal: str) -> None:
    assert strip_mrz(normal) == normal
