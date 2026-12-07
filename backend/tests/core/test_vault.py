import pytest
from cryptography.exceptions import InvalidTag
from sqlmodel import Session

from searchjob.core.db import engine
from searchjob.core.vault import Vault, VaultLocked, decrypt, derive_key, encrypt


def test_roundtrip_encrypt_decrypt() -> None:
    key = derive_key("una password", b"0123456789abcdef")
    assert decrypt(key, encrypt(key, b"dati segreti")) == b"dati segreti"


def test_tampered_blob_raises() -> None:
    key = derive_key("pw", b"0123456789abcdef")
    blob = bytearray(encrypt(key, b"abc"))
    blob[-1] ^= 1
    with pytest.raises(InvalidTag):
        decrypt(key, bytes(blob))


def _fresh_vault() -> Vault:
    v = Vault(engine)
    v.reset()
    return v


def test_wrong_password_unlock_false() -> None:
    v = _fresh_vault()
    v.setup("giusta")
    v.lock()
    assert v.unlock("sbagliata") is False
    assert v.is_unlocked is False
    assert v.unlock("giusta") is True


def test_get_secret_when_locked_raises() -> None:
    v = _fresh_vault()
    v.setup("pw")
    v.put_secret("smtp:a@example.com", "sk-123")
    assert v.get_secret("smtp:a@example.com") == "sk-123"
    v.lock()
    with pytest.raises(VaultLocked):
        v.get_secret("smtp:a@example.com")


def test_secret_not_stored_in_clear() -> None:
    v = _fresh_vault()
    v.setup("pw")
    v.put_secret("x", "valore-molto-riconoscibile")
    with Session(engine) as s:
        rows = s.exec(__import__("sqlmodel").text("SELECT blob FROM secret")).all()  # type: ignore[call-overload]
    assert all(b"valore-molto-riconoscibile" not in r[0] for r in rows)


def test_unlocked_at_segna_quando_si_apre_e_si_azzera_chiudendo() -> None:
    v = _fresh_vault()
    assert v.unlocked_at is None
    v.setup("pw")
    opened = v.unlocked_at
    assert opened is not None and opened.tzinfo is not None
    v.lock()
    assert v.unlocked_at is None
    assert v.unlock("sbagliata") is False and v.unlocked_at is None
    assert v.unlock("pw") is True and v.unlocked_at is not None
    again = v.unlocked_at
    v.unlock("pw")
    assert v.unlocked_at == again  # già aperta: l'ora di apertura non si sposta
