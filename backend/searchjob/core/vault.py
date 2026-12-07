"""Cassaforte locale: chiave derivata dalla master password (Argon2id), cifratura AES-256-GCM."""

import os
from datetime import UTC, datetime
from typing import Any

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import delete
from sqlmodel import Field, Session, SQLModel, select

from searchjob.core import redact

_VERIFIER_PLAINTEXT = b"searchjob"
# Livello delle chiavi (spec R0 §5.0 D): chiavi di fonti e AI cifrate con una chiave a parte (`keys.key`, protetta
# dall'account), che il blocco della cassaforte non chiude. Password dei portali, della posta e documenti restano
# nella cassaforte vera.
KEY_TIER_PREFIXES = ("key:", "api:")
CLOSED_SUFFIXES = (":password", ":_json")  # password dell'account (Reddit) e vecchio JSON che la contiene


def is_key_tier(name: str) -> bool:
    return name.startswith(KEY_TIER_PREFIXES) and not name.endswith(CLOSED_SUFFIXES)


class VaultLocked(Exception):
    """La cassaforte è bloccata: serve la master password."""


class KeysTierUnreadable(VaultLocked):
    """`keys.key` esiste ma non si legge (altro account o altro PC): le chiavi salvate non si aprono.
    Dall'interfaccia si recupera con «Reimposta le chiavi» (`reset_keys_tier`) e riaggiungendole."""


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
        self._unlocked_at: datetime | None = None  # quando si è aperta (solo in memoria: dice «dalle HH:MM»)
        self._open_key: bytes | None = None
        self._keys_key: bytes | None = None  # livello delle chiavi: resta dopo `lock()`

    @property
    def engine(self) -> Any:
        if self._engine is None:
            from searchjob.core.db import engine

            self._engine = engine
        return self._engine

    @property
    def _key(self) -> bytes | None:
        return self._open_key

    @_key.setter
    def _key(self, value: bytes | None) -> None:
        if value is None:
            self._unlocked_at = None
        elif self._open_key is None:  # un'apertura su una già aperta non sposta l'ora
            self._unlocked_at = datetime.now(UTC)
        self._open_key = value

    @property
    def unlocked_at(self) -> datetime | None:
        return self._unlocked_at if self._open_key is not None else None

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

    def tier_key(self) -> bytes:
        """Chiave del livello delle chiavi: si legge (o si crea) da `keys.key`, protetta dall'account."""
        if self._keys_key is None:
            from searchjob.core import keyguard

            try:
                self._keys_key = keyguard.keys_key_or_create()
            except OSError as exc:
                raise KeysTierUnreadable(
                    "Le chiavi salvate non si leggono da questo account: usa «Reimposta le chiavi» in Impostazioni") from exc
        return self._keys_key

    def keys_readable(self) -> bool:
        try:
            self.tier_key()
        except KeysTierUnreadable:
            return False
        return True

    def reset_keys_tier(self) -> int:
        """Recupero da `keys.key` illeggibile: il file si mette da parte, le chiavi che non si aprono più si tolgono
        e se ne crea una nuova. Restituisce quante righe sono state tolte. Password e documenti non si toccano."""
        from searchjob.core import keyguard

        keyguard.set_aside_keys_key()
        removed = 0
        for row in self._tier_rows():
            self.delete_secret(row.name)
            removed += 1
        self._keys_key = None
        self.tier_key()
        return removed

    def put_secret(self, name: str, value: str) -> None:
        tier = is_key_tier(name)
        blob = encrypt(self.tier_key() if tier else self.key(), value.encode())
        if tier:
            redact.remember(value)
        with Session(self.engine) as s:
            s.merge(Secret(name=name, blob=blob))
            s.commit()

    def get_secret(self, name: str) -> str | None:
        tier = is_key_tier(name)
        key = self.tier_key() if tier else self.key()
        with Session(self.engine) as s:
            row = s.get(Secret, name)
        if row is None:
            return None
        if not tier:
            return decrypt(key, row.blob).decode()
        try:
            value = decrypt(key, row.blob).decode()
        except InvalidTag:  # riga del formato precedente: cifrata con la chiave della cassaforte, si sposta
            value = decrypt(self.key(), row.blob).decode()  # cassaforte chiusa → VaultLocked, la riga resta
            with Session(self.engine) as s:
                s.merge(Secret(name=name, blob=encrypt(key, value.encode())))
                s.commit()
        redact.remember(value)
        return value

    def _tier_rows(self) -> list[Secret]:
        with Session(self.engine) as s:
            return [r for r in s.exec(select(Secret)).all() if is_key_tier(r.name)]

    def migrate_keys_tier(self) -> int:
        """Sposta nel livello delle chiavi le righe del formato precedente (cifrate con la chiave della cassaforte).
        Una riga alla volta e solo dopo aver riletto il valore: nessuna perdita. Cassaforte chiusa → 0, si ripete."""
        if not self.is_unlocked:
            return 0
        keys_key, moved = self.tier_key(), 0
        for row in self._tier_rows():
            try:
                decrypt(keys_key, row.blob)
                continue
            except InvalidTag:
                pass
            try:
                value = decrypt(self.key(), row.blob)
            except InvalidTag:
                continue  # illeggibile con entrambe le chiavi: non si tocca
            with Session(self.engine) as s:
                s.merge(Secret(name=row.name, blob=encrypt(keys_key, value)))
                s.commit()
            moved += 1
        return moved

    def downgrade_keys_tier(self) -> int:
        """Ritorno alla versione precedente: le chiavi tornano cifrate con la chiave della cassaforte (aperta)."""
        keys_key, vault_key, moved = self.tier_key(), self.key(), 0
        for row in self._tier_rows():
            try:
                value = decrypt(keys_key, row.blob)
            except InvalidTag:
                continue  # già nel formato precedente
            with Session(self.engine) as s:
                s.merge(Secret(name=row.name, blob=encrypt(vault_key, value)))
                s.commit()
            moved += 1
        return moved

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
