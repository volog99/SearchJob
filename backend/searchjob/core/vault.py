"""Cassaforte locale: chiave derivata dalla master password (Argon2id), cifratura AES-256-GCM."""

import os
from typing import Any

from argon2.low_level import Type, hash_secret_raw
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import delete
from sqlmodel import Field, Session, SQLModel, select

_VERIFIER_PLAINTEXT = b"searchjob"


class VaultLocked(Exception):
    """La cassaforte è bloccata: serve la master password."""


class VaultMeta(SQLModel, table=True):
    __tablename__ = "vault_meta"
    id: int = Field(default=1, primary_key=True)
    salt: bytes
    verifier: bytes


class Secret(SQLModel, table=True):
    __tablename__ = "secret"
    name: str = Field(primary_key=True, max_length=255)
    blob: bytes


def derive_key(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(
        password.encode(), salt, time_cost=3, memory_cost=65536, parallelism=2,
        hash_len=32, type=Type.ID,
    )


def encrypt(key: bytes, data: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, data, None)


def decrypt(key: bytes, blob: bytes) -> bytes:
    return AESGCM(key).decrypt(blob[:12], blob[12:], None)


class Vault:
    def __init__(self, engine: Any = None) -> None:
        self._engine = engine
        self._key: bytes | None = None

    @property
    def engine(self) -> Any:
        if self._engine is None:
            from searchjob.core.db import engine

            self._engine = engine
        return self._engine

    @property
    def is_unlocked(self) -> bool:
        return self._key is not None

    def is_initialized(self) -> bool:
        with Session(self.engine) as s:
            return s.get(VaultMeta, 1) is not None

    def setup(self, password: str) -> None:
        salt = os.urandom(16)
        key = derive_key(password, salt)
        with Session(self.engine) as s:
            s.merge(VaultMeta(id=1, salt=salt, verifier=encrypt(key, _VERIFIER_PLAINTEXT)))
            s.commit()
        self._key = key

    def unlock(self, password: str) -> bool:
        with Session(self.engine) as s:
            meta = s.get(VaultMeta, 1)
        if meta is None:
            return False
        key = derive_key(password, meta.salt)
        try:
            ok = decrypt(key, meta.verifier) == _VERIFIER_PLAINTEXT
        except Exception:
            ok = False
        if ok:
            self._key = key
        return ok

    def unlock_with_key(self, key: bytes) -> bool:
        """Apertura senza password (spec 2026-11-12): la chiave salvata protetta deve aprire il verificatore."""
        with Session(self.engine) as s:
            meta = s.get(VaultMeta, 1)
        if meta is None:
            return False
        try:
            ok = decrypt(key, meta.verifier) == _VERIFIER_PLAINTEXT
        except Exception:
            ok = False
        if ok:
            self._key = key
        return ok

    def setup_with_key(self, key: bytes) -> bytes:
        """Installazione nuova senza password: la chiave è casuale e la custodisce `keyguard`."""
        with Session(self.engine) as s:
            s.merge(VaultMeta(id=1, salt=os.urandom(16), verifier=encrypt(key, _VERIFIER_PLAINTEXT)))
            s.commit()
        self._key = key
        return key

    def lock(self) -> None:
        self._key = None

    def key(self) -> bytes:
        if self._key is None:
            raise VaultLocked
        return self._key

    def put_secret(self, name: str, value: str) -> None:
        blob = encrypt(self.key(), value.encode())
        with Session(self.engine) as s:
            s.merge(Secret(name=name, blob=blob))
            s.commit()

    def get_secret(self, name: str) -> str | None:
        key = self.key()
        with Session(self.engine) as s:
            row = s.get(Secret, name)
        return decrypt(key, row.blob).decode() if row else None

    def has_secret(self, name: str) -> bool:
        with Session(self.engine) as s:
            return s.get(Secret, name) is not None

    def delete_secret(self, name: str) -> None:
        with Session(self.engine) as s:
            s.exec(delete(Secret).where(Secret.name == name))  # type: ignore[call-overload,arg-type]
            s.commit()

    def reset(self) -> None:
        """Solo per test e ripristino: cancella cassaforte e segreti."""
        with Session(self.engine) as s:
            for row in s.exec(select(Secret)).all():
                s.delete(row)
            meta = s.get(VaultMeta, 1)
            if meta:
                s.delete(meta)
            s.commit()
        self._key = None


vault = Vault()
