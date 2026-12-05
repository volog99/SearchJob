"""Gettone di conferma monouso in memoria (spec provider AI liberi §5.1): mai su disco, mai nel `Task.payload`.
La chiave è (utente, documento): la conferma di un utente non vale per un altro."""

import uuid
from collections.abc import Iterator

import pytest

from searchjob.privacy import consent_tokens
from searchjob.privacy.destination import Consent

USER, OTHER = uuid.uuid4(), uuid.uuid4()


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    consent_tokens.clear()
    yield
    consent_tokens.clear()


def test_token_is_read_once() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(USER, doc, ["identita", "immagine"])
    assert consent_tokens.take(USER, doc) == (Consent("identita", doc), Consent("immagine", doc))
    assert consent_tokens.take(USER, doc) == ()  # riavvio, «Riprova» o nuovo tentativo: nessuna conferma


def test_token_of_another_document_is_not_given() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(USER, doc, ["identita"])
    assert consent_tokens.take(USER, uuid.uuid4()) == ()
    assert consent_tokens.take(USER, doc) == (Consent("identita", doc),)


def test_another_user_neither_takes_nor_replaces_the_consent() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(USER, doc, ["identita", "immagine"])
    assert consent_tokens.take(OTHER, doc) == ()
    consent_tokens.give(OTHER, doc, [])
    assert consent_tokens.take(USER, doc) == (Consent("identita", doc), Consent("immagine", doc))
    assert consent_tokens.take(OTHER, doc) == ()


def test_token_expires_after_ten_minutes(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(consent_tokens, "_now", lambda: now[0])
    doc = uuid.uuid4()
    consent_tokens.give(USER, doc, ["identita"])
    now[0] += consent_tokens.TTL_SECONDS + 1
    assert consent_tokens.take(USER, doc) == ()


def test_empty_or_repeated_kinds() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(USER, doc, [])
    assert consent_tokens.take(USER, doc) == ()
    consent_tokens.give(USER, doc, ["immagine", "immagine"])
    assert consent_tokens.take(USER, doc) == (Consent("immagine", doc),)


def test_unknown_kind_is_refused() -> None:
    with pytest.raises(ValueError):
        consent_tokens.give(USER, uuid.uuid4(), ["sempre"])


def test_a_new_token_replaces_the_old_one() -> None:
    doc = uuid.uuid4()
    consent_tokens.give(USER, doc, ["identita", "immagine"])
    consent_tokens.give(USER, doc, ["identita"])
    assert consent_tokens.take(USER, doc) == (Consent("identita", doc),)
