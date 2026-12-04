"""Gettone di conferma monouso in memoria (spec provider AI liberi §5.1): mai su disco, mai nel `Task.payload`."""

import uuid
from collections.abc import Iterator

import pytest

from searchjob.privacy import consent_tokens
from searchjob.privacy.destination import Consent


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    consent_tokens.clear()
    yield
    consent_tokens.clear()


def test_token_is_read_once() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(doc, ["identita", "immagine"])
    assert consent_tokens.take(doc) == (Consent("identita", doc), Consent("immagine", doc))
    assert consent_tokens.take(doc) == ()  # riavvio, «Riprova» o nuovo tentativo: nessuna conferma


def test_token_of_another_document_is_not_given() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(doc, ["identita"])
    assert consent_tokens.take(uuid.uuid4()) == ()
    assert consent_tokens.take(doc) == (Consent("identita", doc),)


def test_token_expires_after_ten_minutes(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(consent_tokens, "_now", lambda: now[0])
    doc = uuid.uuid4()
    consent_tokens.give(doc, ["identita"])
    now[0] += consent_tokens.TTL_SECONDS + 1
    assert consent_tokens.take(doc) == ()


def test_empty_or_repeated_kinds() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(doc, [])
    assert consent_tokens.take(doc) == ()
    consent_tokens.give(doc, ["immagine", "immagine"])
    assert consent_tokens.take(doc) == (Consent("immagine", doc),)


def test_unknown_kind_is_refused() -> None:
    with pytest.raises(ValueError):
        consent_tokens.give(uuid.uuid4(), ["sempre"])


def test_a_new_token_replaces_the_old_one() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(doc, ["identita", "immagine"])
    consent_tokens.give(doc, ["identita"])
    assert consent_tokens.take(doc) == (Consent("identita", doc),)
