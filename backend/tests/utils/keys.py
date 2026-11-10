"""Chiavi API finte per i test: sostituisce le chiavi del servizio con una sola, «Principale»."""

from sqlmodel import Session, delete

from searchjob.core import keys
from searchjob.core.db import engine
from searchjob.core.keys_models import ServiceKey


def set_test_key(service: str, values: dict[str, str]) -> ServiceKey:
    with Session(engine) as s:
        s.exec(delete(ServiceKey).where(ServiceKey.service == service))  # type: ignore[call-overload,arg-type]
        s.commit()
        key = keys.add_key(s, service, values)
        s.expunge(key)
        return key
